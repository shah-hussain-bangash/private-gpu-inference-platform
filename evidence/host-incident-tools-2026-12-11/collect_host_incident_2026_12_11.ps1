param([Parameter(Mandatory=$true)][string]$PrivateDirectory,
      [Parameter(Mandatory=$true)][string]$PublicReport)
$ErrorActionPreference='Stop'
if((Test-Path -LiteralPath $PrivateDirectory) -or (Test-Path -LiteralPath $PublicReport)) {
    throw 'Fresh diagnostic paths are required.'
}
$null=New-Item -ItemType Directory -Path $PrivateDirectory
$start=[datetimeoffset]::Parse('2026-12-11T12:22:00Z')
$end=[datetimeoffset]::Parse('2026-12-11T12:28:00Z')
$queries=@(
    @{name='system-window';filter=@{LogName='System';StartTime=$start.LocalDateTime;EndTime=$end.LocalDateTime}},
    @{name='application-window';filter=@{LogName='Application';StartTime=$start.LocalDateTime;EndTime=$end.LocalDateTime}},
    @{name='host-reboot-display-markers';filter=@{LogName='System';Id=@(41,1074,6005,6006,6008,4101);StartTime=$start.LocalDateTime;EndTime=$end.LocalDateTime}},
    @{name='wsl-legacy-operational';filter=@{LogName='Microsoft-Windows-Lxss/Operational';StartTime=$start.LocalDateTime;EndTime=$end.LocalDateTime}},
    @{name='hyperv-compute-admin';filter=@{LogName='Microsoft-Windows-Hyper-V-Compute-Admin';StartTime=$start.LocalDateTime;EndTime=$end.LocalDateTime}},
    @{name='hyperv-worker-admin';filter=@{LogName='Microsoft-Windows-Hyper-V-Worker-Admin';StartTime=$start.LocalDateTime;EndTime=$end.LocalDateTime}}
)
$statuses=@();$timeline=@();$exhaustions=@();$rawFiles=@();$serial=0
foreach($query in $queries) {
    try {
        $events=@(Get-WinEvent -FilterHashtable $query.filter -ErrorAction Stop)
        $statuses+=@{query=$query.name;status='read';event_count=$events.Count}
        foreach($event in $events) {
            $serial++
            $rawPath=Join-Path $PrivateDirectory ('event-'+$serial+'.xml')
            [System.IO.File]::WriteAllText($rawPath,$event.ToXml(),[System.Text.UTF8Encoding]::new($false))
            $digest=(Get-FileHash -LiteralPath $rawPath -Algorithm SHA256).Hash.ToLowerInvariant()
            $rawFiles+=@{label='event-'+$serial;sha256=$digest;bytes=(Get-Item -LiteralPath $rawPath).Length}
            $provider=$event.ProviderName
            if(($provider -eq 'Microsoft-Windows-Resource-Exhaustion-Detector' -and $event.Id -eq 2004) -or
               ($provider -eq 'Application Popup' -and $event.Id -eq 26) -or
               ($provider -eq 'Application Error' -and $event.Id -eq 1000) -or
               ($provider -eq 'Dwminit') -or
               ($provider -eq 'Microsoft-Windows-Hyper-V-VmSwitch')) {
                $row=@{at_utc=$event.TimeCreated.ToUniversalTime().ToString('o');provider=$provider;
                    event_id=$event.Id;raw_xml_sha256=$digest}
                if($provider -eq 'Application Popup') {
                    $row['classification']=if($event.Message -match 'pwsh.exe'){ 'pwsh-application-error' }else{'unclassified-popup'}
                }
                if($provider -eq 'Application Error') {
                    $row['classification']=if($event.Message -match 'dwm.exe'){ 'dwm-application-error' }else{'other-application-error'}
                }
                if($provider -eq 'Dwminit') {
                    $row['classification']='desktop-window-manager-exit'
                    if($event.Message -match '0x[0-9a-fA-F]{8}') {$row['exit_code']=$Matches[0]}
                }
                $timeline+=$row
            }
            if($provider -eq 'Microsoft-Windows-Resource-Exhaustion-Detector' -and $event.Id -eq 2004) {
                [xml]$xml=$event.ToXml()
                $info=$xml.SelectSingleNode("//*[local-name()='MemoryExhaustionInfo']")
                $system=@{}
                foreach($field in @('SystemCommitLimit','SystemCommitCharge','ProcessCommitCharge','PhysicalMemorySize','PhysicalMemoryUsage','PagedPoolUsage','NonPagedPoolUsage','Processes')) {
                    $node=$info.SelectSingleNode("./*[local-name()='SystemInfo']/*[local-name()='$field']")
                    if($null -eq $node) {throw 'Required memory field absent.'}
                    $system[$field]=[uint64]::Parse($node.InnerText)
                }
                $processes=@()
                foreach($process in $info.SelectSingleNode("./*[local-name()='ProcessInfo']").ChildNodes) {
                    $name=$process.SelectSingleNode("./*[local-name()='Name']").InnerText
                    if($name -notin @('vmmemWSL','node.exe','svchost.exe','ChatGPT.exe','pythonw.exe','')) {$name='other-process'}
                    $charge=[uint64]::Parse($process.SelectSingleNode("./*[local-name()='CommitCharge']").InnerText)
                    if($name) {$processes+=@{name=$name;commit_charge_bytes=$charge}}
                }
                $exhaustions+=@{event_at_utc=$event.TimeCreated.ToUniversalTime().ToString('o');
                    exhaustion_notification_at_utc=$info.SelectSingleNode("./*[local-name()='ExhaustionEventInfo']/*[local-name()='Time']").InnerText;
                    raw_xml_sha256=$digest;system=$system;listed_processes=$processes}
            }
        }
    } catch {
        $id=$_.FullyQualifiedErrorId.Split(',')[0]
        $state=switch($id){'NoMatchingEventsFound' {'no-matching-events'} 'NoMatchingLogsFound' {'log-unavailable'} default {'query-failed'}}
        $statuses+=@{query=$query.name;status=$state;error_type=$_.Exception.GetType().Name;error_id=$id}
    }
}
$counterStatus='not-run';$samples=@()
try {
    $points=Get-Counter -Counter '\Memory\Committed Bytes','\Memory\Commit Limit','\Memory\Available Bytes' -MaxSamples 3 -SampleInterval 1 -ErrorAction Stop
    foreach($point in $points) {
        $row=@{at_utc=$point.Timestamp.ToUniversalTime().ToString('o')}
        foreach($counter in $point.CounterSamples) {
            if($counter.Status -ne 0) {throw 'Performance counter status is invalid.'}
            $name=($counter.Path -split '\\')[-1]
            $row[$name]=[uint64]$counter.CookedValue
        }
        $samples+=$row
    }
    $counterStatus='read'
} catch {$counterStatus='query-failed'}
$cim=@()
foreach($class in @('Win32_ComputerSystem','Win32_PageFileUsage')) {
    try {
        $items=@(Get-CimInstance $class -ErrorAction Stop)
        if($class -eq 'Win32_ComputerSystem') {
            $cim+=@{class=$class;status='read';automatic_managed_pagefile=$items[0].AutomaticManagedPagefile;
                total_physical_bytes=[uint64]$items[0].TotalPhysicalMemory}
        } else {
            $cim+=@{class=$class;status='read';pagefiles=@($items | ForEach-Object {
                @{allocated_mib=$_.AllocatedBaseSize;current_usage_mib=$_.CurrentUsage;peak_usage_mib=$_.PeakUsage}})}
        }
    } catch {$cim+=@{class=$class;status='unavailable';error_type=$_.Exception.GetType().Name}}
}
$record=@{
    schema_version=1;scope='read-only retrospective host-event collection and three current memory-counter points; no GPU workload';
    collected_at_utc=[datetime]::UtcNow.ToString('o');event_window=@{start_utc=$start.ToString('o');end_utc=$end.ToString('o')};
    collector_sha256=(Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant();
    query_status=$statuses;raw_private_xml=$rawFiles;timeline=@($timeline | Sort-Object at_utc);
    exhaustion_events=$exhaustions;current_counters=@{status=$counterStatus;samples=$samples};
    current_cim=$cim;user_wslconfig_present=(Test-Path -LiteralPath (Join-Path $env:USERPROFILE '.wslconfig'));
    limits=@('Raw event XML remains private; no computer/SID/GUID/PID/paths are published.',
        'No matching records in a bounded query are not proof that an event did not happen.',
        'Current counters/pagefile state are post-incident observations, not historical settings or capacity reservation.',
        'Process commit figures cover whole processes/shared WSL VM, not model-attributable allocation or a leak diagnosis.',
        'These observations cannot prove the WSL restart mechanism or the earlier GPU cache OOM root cause.');
    configuration_changes=$false;restart_commands=$false;new_gpu_workload=$false
}
[System.IO.File]::WriteAllText($PublicReport,($record | ConvertTo-Json -Depth 12)+"`n",[System.Text.UTF8Encoding]::new($false))
@{event_queries=$statuses;exhaustion_events=$exhaustions.Count;private_xml_records=$rawFiles.Count;counter_status=$counterStatus;
    cim_status=$cim | ForEach-Object {@{class=$_.class;status=$_.status}}} | ConvertTo-Json -Depth 5
