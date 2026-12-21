"""Coordinate terminal mutations with GUI sessions sharing the same stores."""
import fcntl
import hashlib
import os
from contextlib import contextmanager

from .cli_control import _private_directory


@contextmanager
def runtime_guard(*profiles, shared=False):
    """GUI sessions hold shared locks; CLI mutation requires exclusive access.

    Lock files stay in the private runtime directory, not in component stores.
    They must not be unlinked while another process could hold the same inode.
    """
    directory = _private_directory(create=True)
    if directory is None:
        raise RuntimeError("No private user runtime directory available for CLI coordination.")
    targets = {str(path.resolve()) for p in profiles
               for path in (p.config_file, p.active_manual_applet_store,
                            p.active_manual_module_store)}
    handles = []
    try:
        for target in sorted(targets):
            digest = hashlib.sha256(target.encode()).hexdigest()
            fd = os.open(directory / f"linspectacles-state-{digest}.lock",
                         os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            handles.append(fd)
            try:
                fcntl.flock(fd, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("LinSpectacles state is in use. Close the Hub or finish the other CLI operation first.") from exc
        yield
    finally:
        for fd in reversed(handles):
            os.close(fd)
