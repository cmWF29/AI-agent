"""Expose portable shutdown, file locking and child process control."""
from .private import _lock, _proc, _winjob

ExclusiveLock = _lock.ExclusiveLock
LockError = _lock.LockError
lock_file = _lock.lock_file
lock_held = _lock.lock_held
lock_capability = _lock.lock_capability
Job = _winjob.Job
JobError = _winjob.JobError
job_ready = _winjob.ready
probe_job = _winjob.probe


def setup(ctx):
    ctx.install_stop_handler = _proc.install_stop_handler
