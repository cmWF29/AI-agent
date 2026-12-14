"""Create cross-platform directory links for tests.

Ordinary Windows users lack SeCreateSymbolicLinkPrivilege, so os.symlink raises WinError
1314. Directory junctions require no such privilege and Path.resolve follows them, making
them suitable for testing links that escape a data root. POSIX uses regular symlinks.
"""
import os
import subprocess
from pathlib import Path


def make_dir_link(link, target):
    """Create a directory link at link pointing to target."""
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       check=True, capture_output=True)
        return Path(link)
    os.symlink(str(target), str(link), target_is_directory=True)
    return Path(link)


def remove_dir_link(link):
    """Remove only the directory link. Leave the target untouched and silently ignore missing links."""
    path = Path(link)
    if not path.exists():
        return
    if os.name == "nt":
        os.rmdir(path)
    else:
        path.unlink()
