"""Verify an isolated PostgreSQL restore; publish a local archive only after content checks."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from time import monotonic

from platform_local.production_evidence import TABLES


MAX_RELATIONS = 64
MAX_ROWS = 10_000


class CheckFailed(ValueError):
    pass


class RestoreVerificationFailed(ValueError):
    def __init__(self, report):
        super().__init__('Restore verification failed; inspect the sanitised phase report.')
        self.report = report


def connection(service):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', service):
        raise ValueError('Use a named libpq service from the restricted service file.')
    return 'service=' + service + ' sslmode=verify-full connect_timeout=5'


def command(tool, args, service, *, input_text=None):
    env = {key: value for key, value in os.environ.items() if not key.startswith('PG')}
    env.update(PGSERVICEFILE=os.environ['PGSERVICEFILE'])
    return subprocess.run([tool, '--dbname=' + connection(service), *args], env=env,
        input=input_text.encode('utf-8') if input_text is not None else None,
        check=True, capture_output=True, timeout=900).stdout


def database_identity(service):
    return command('psql', ['-XAtq', '-v', 'ON_ERROR_STOP=1', '-c',
        'SELECT json_build_array(inet_server_addr(),inet_server_port(),current_database())'], service).strip()


def target_object_count(service):
    query = """SELECT
        (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
         WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema') +
        (SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
         WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema') +
        (SELECT count(*) FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
         WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema') +
        (SELECT count(*) FROM pg_namespace WHERE nspname !~ '^pg_'
         AND nspname NOT IN ('public','information_schema'))"""
    return int(command('psql', ['-XAtq', '-v', 'ON_ERROR_STOP=1', '-c', query], service))


def manifest_script(max_rows):
    if type(max_rows) is not int or not 1 <= max_rows <= MAX_ROWS:
        raise ValueError('Require 1 to 10000 rows per table.')
    return rf"""
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '30s';
SET LOCAL timezone = 'UTC';
SET LOCAL bytea_output = 'hex';
SELECT json_build_object('kind','catalog','version',current_setting('server_version_num')::integer,
 'relation_count',(SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
   WHERE n.nspname='public' AND c.relkind IN ('r','p','S')),
 'unsupported',(SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
   WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
   AND c.relkind IN ('r','p','S','f','m') AND (n.nspname <> 'public' OR c.relkind IN ('f','m'))));
SELECT format($query$
 SELECT json_build_object('kind','table','name',%L,
   'rows',COALESCE(json_agg(row_hash ORDER BY row_hash COLLATE "C"),'[]'::json))
 FROM (SELECT encode(sha256(convert_to(row_to_json(r)::text,'UTF8')),'hex') AS row_hash
       FROM ONLY public.%I r LIMIT {max_rows + 1}) AS hashes;
$query$,c.relname,c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='public' AND c.relkind IN ('r','p') ORDER BY c.relname LIMIT {MAX_RELATIONS + 1}
\gexec
SELECT format($query$
 SELECT json_build_object('kind','sequence','name',%L,'state',json_build_array(last_value,is_called)) FROM public.%I;
$query$,c.relname,c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='public' AND c.relkind='S' ORDER BY c.relname LIMIT {MAX_RELATIONS + 1}
\gexec
SELECT json_build_object('kind','release','state',json_build_object(
 'generation',generation,'active',active,'previous',previous)) FROM public.release_state WHERE id=1;
COMMIT;
"""


def parse_manifest(raw, max_rows):
    records = [json.loads(line) for line in raw.splitlines() if line.strip()]
    catalogs = [r for r in records if r['kind'] == 'catalog']
    releases = [r for r in records if r['kind'] == 'release']
    if len(catalogs) != 1 or len(releases) != 1:
        raise CheckFailed('invalid_manifest')
    catalog = catalogs[0]
    if catalog['unsupported'] or not 1 <= catalog['relation_count'] <= MAX_RELATIONS:
        raise CheckFailed('unsupported_database_scope')
    manifest = {'tables': {}, 'sequences': {}, 'release_state': releases[0]['state'],
                'server_version_num': catalog['version']}
    for record in records:
        kind = record['kind']
        if kind in ('catalog', 'release'):
            continue
        if kind not in ('table', 'sequence'):
            raise CheckFailed('invalid_manifest')
        target = manifest['tables' if kind == 'table' else 'sequences']
        name = record['name']
        if name in target:
            raise CheckFailed('duplicate_manifest_relation')
        if kind == 'table':
            rows = record['rows']
            if len(rows) > max_rows:
                raise CheckFailed('row_limit_exceeded')
            if any(not isinstance(row, str) or not re.fullmatch('[a-f0-9]{64}', row) for row in rows):
                raise CheckFailed('invalid_row_digest')
            target[name] = {'rows': len(rows), 'sha256': hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest()}
        else:
            state = record['state']
            if len(state) != 2 or type(state[0]) is not int or type(state[1]) is not bool:
                raise CheckFailed('invalid_sequence_state')
            target[name] = {'sha256': hashlib.sha256(json.dumps(state).encode()).hexdigest()}
    if len(manifest['tables']) + len(manifest['sequences']) != catalog['relation_count']:
        raise CheckFailed('incomplete_manifest')
    if not set(TABLES) <= manifest['tables'].keys() or manifest['tables']['release_state']['rows'] != 1:
        raise CheckFailed('missing_application_state')
    if type(manifest['release_state']['generation']) is not int or manifest['release_state']['generation'] < 0:
        raise CheckFailed('invalid_release_generation')
    return manifest


def content_manifest(service, max_rows=MAX_ROWS):
    script = manifest_script(max_rows)
    raw = command('psql', ['-XAtq', '-v', 'ON_ERROR_STOP=1', '--file=-'], service, input_text=script)
    return parse_manifest(raw, max_rows)


def manifest_digest(manifest):
    content = {key: manifest[key] for key in ('tables', 'sequences', 'release_state')}
    return hashlib.sha256(json.dumps(content, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def verify(source, target, destination, *, max_rows=MAX_ROWS):
    start = monotonic()
    phase = 'preflight'
    report = {'schema_version': 2, 'status': 'failed', 'started_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'bounded public-table content and sequence-state restore; quiescent source required',
        'max_rows_per_table': max_rows, 'max_relations': MAX_RELATIONS,
        'source_change_detection': 'before/after content checkpoints; transient intervening writes are not ruled out',
        'checks': dict.fromkeys(('separate_target','target_initially_empty','restore_completed','source_checkpoints_match',
                                'content_verified','archive_link_created','archive_published'), False),
        'not_demonstrated': ['gateway failover','inference recovery','full service recovery','point-in-time recovery',
                             'roles/grants and complete DDL equivalence','off-host retention or encryption']}
    try:
        manifest_script(max_rows)
        destination = Path(destination)
        if destination.exists() or destination.is_symlink():
            raise CheckFailed('destination_exists')
        if not destination.parent.is_dir():
            raise CheckFailed('destination_parent_missing')
        if database_identity(source) == database_identity(target):
            raise CheckFailed('same_database')
        report['checks']['separate_target'] = True
        if target_object_count(target):
            raise CheckFailed('target_not_empty')
        report['checks']['target_initially_empty'] = True
        phase = 'source_manifest'
        before = content_manifest(source, max_rows)
        report['source_manifest_sha256'] = manifest_digest(before)
        with tempfile.TemporaryDirectory(dir=destination.parent) as path:
            snapshot = Path(path) / 'snapshot.dump'
            phase = 'snapshot'
            tick = monotonic()
            command('pg_dump', ['--format=custom','--no-owner','--no-privileges','--file',str(snapshot)], source)
            report['snapshot_seconds'] = round(monotonic() - tick, 4)
            snapshot.chmod(0o600)
            phase = 'restore'
            tick = monotonic()
            command('pg_restore', ['--no-owner','--no-privileges','--single-transaction','--exit-on-error',str(snapshot)], target)
            report['restore_seconds'] = round(monotonic() - tick, 4)
            report['checks']['restore_completed'] = True
            phase = 'content_verification'
            tick = monotonic()
            restored = content_manifest(target, max_rows)
            after = content_manifest(source, max_rows)
            if manifest_digest(after) != manifest_digest(before):
                raise CheckFailed('source_changed')
            report['checks']['source_checkpoints_match'] = True
            if restored['server_version_num'] // 10000 != before['server_version_num'] // 10000:
                raise CheckFailed('server_major_version_mismatch')
            report['restored_manifest_sha256'] = manifest_digest(restored)
            if report['restored_manifest_sha256'] != report['source_manifest_sha256']:
                raise CheckFailed('content_mismatch')
            report['checks']['content_verified'] = True
            report['verification_seconds'] = round(monotonic() - tick, 4)
            report['table_manifests'] = restored['tables']
            report['sequence_manifests'] = restored['sequences']
            report['release_state'] = restored['release_state']
            report['restored'] = {'generation': restored['release_state']['generation'],
                                **{table: restored['tables'][table]['rows'] for table in TABLES}}
            phase = 'archive_publication'
            with snapshot.open('rb') as content:
                report['archive_sha256'] = hashlib.file_digest(content, 'sha256').hexdigest()
                os.fsync(content.fileno())
            report['archive_bytes'] = snapshot.stat().st_size
            os.link(snapshot, destination)
            report['checks']['archive_link_created'] = True
            descriptor = os.open(destination.parent, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            report['checks']['archive_published'] = True
        report['status'] = 'verified'
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as error:
        report.update(failed_phase=phase, failure_type=type(error).__name__,
                      failure_code=str(error) if isinstance(error, CheckFailed) else 'operation_failed')
        report['elapsed_seconds'] = round(monotonic() - start, 4)
        raise RestoreVerificationFailed(report) from None
    report['elapsed_seconds'] = round(monotonic() - start, 4)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-service', required=True)
    parser.add_argument('--restore-service', required=True)
    parser.add_argument('--destination', required=True, type=Path)
    parser.add_argument('--max-rows', type=int, default=MAX_ROWS, help='Per-table bound, 1..10000; never truncates acceptance.')
    args = parser.parse_args()
    try:
        report = verify(args.source_service, args.restore_service, args.destination, max_rows=args.max_rows)
    except RestoreVerificationFailed as error:
        print(json.dumps(error.report, indent=2))
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
