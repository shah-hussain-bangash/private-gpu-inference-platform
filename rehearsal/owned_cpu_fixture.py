"""Own one fixed CPU timer for local lifecycle tests; no PID/command adoption or model control."""

from pathlib import Path
import subprocess
import sys
import threading

from rehearsal.report_store import checked_output


SOURCE_ROOT = Path(__file__).resolve().parents[1]


def _spawn_timer(log,duration):
    if sys.platform != 'win32':
        raise OSError('The native fixture requires Windows.')
    return subprocess.Popen([sys.executable,'-I','-S','-c',f'import time; time.sleep({duration})'],
        stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)


class OwnedCpuTimer:
    def __init__(self,log_path):
        self.log_path = checked_output(log_path,SOURCE_ROOT)
        self._process = None
        self._log = None
        self._spawn_uncertain = False
        self._lock = threading.Lock()
        self.last_cleanup = None

    @property
    def ownership_clear(self):
        return self._process is None and self._log is None and not self._spawn_uncertain

    def start(self,duration_seconds=30):
        if type(duration_seconds) is not int or not 1 <= duration_seconds <= 60:
            raise ValueError('CPU timer duration must be an integer from 1 to 60 seconds.')
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('A fixture lifecycle operation is already in progress.')
        try:
            if not self.ownership_clear:
                raise RuntimeError('The fixture retains an attempt; cleanup must be confirmed before reuse.')
            self._log = self.log_path.open('xb')
            try:
                self._process = _spawn_timer(self._log,duration_seconds)
            except BaseException:
                # A factory error is not independent proof that no OS child was created.
                self._spawn_uncertain = True
                raise
            if self._process is None:
                self._spawn_uncertain = True
                raise RuntimeError('No owned child handle was returned.')
        finally:
            self._lock.release()

    def stop(self,terminate_timeout=5,kill_timeout=5):
        if (type(terminate_timeout) not in (int,float) or not .1 <= terminate_timeout <= 10
                or type(kill_timeout) not in (int,float) or not .1 <= kill_timeout <= 10):
            raise ValueError('Invalid bounded cleanup waits.')
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('A fixture lifecycle operation is already in progress.')
        result = {'status':'unconfirmed','owned_handle_received':self._process is not None,
            'wait_receipt':False,'terminate_requested':False,'kill_requested':False,
            'spawn_uncertain':self._spawn_uncertain,'failures':{}}
        self.last_cleanup = result
        try:
            child = self._process
            if child is not None:
                try:
                    if child.poll() is None:
                        result['terminate_requested'] = True
                        try:
                            child.terminate()
                        except ProcessLookupError:
                            pass  # Still obtain a wait receipt; absence alone is insufficient.
                    try:
                        child.wait(timeout=terminate_timeout)
                    except subprocess.TimeoutExpired:
                        result['kill_requested'] = True
                        try:
                            child.kill()
                        except ProcessLookupError:
                            pass
                        child.wait(timeout=kill_timeout)
                    result['wait_receipt'] = True
                    result['returncode'] = child.returncode
                    self._process = None
                except Exception as error:
                    result['failures']['owned_child'] = type(error).__name__
                    return result  # Retain child/log; an explicit later stop may retry the same handle.
            if self._log is not None:
                try:
                    self._log.close()
                    self._log = None
                except Exception as error:
                    result['failures']['log_close'] = type(error).__name__
                    return result
            if not self._spawn_uncertain:
                result['status'] = 'confirmed'
            return result
        finally:
            self._lock.release()


def final_status(execution_status,cleanups):
    """Cleanup uncertainty cannot be promoted to successful fixture completion."""
    if execution_status not in ('completed','failed','cancelled'):
        raise ValueError('Unknown fixture execution status.')
    if execution_status != 'completed':
        return execution_status
    if not cleanups or any(item.get('status') != 'confirmed' for item in cleanups.values()):
        return 'failed'
    return 'completed'
