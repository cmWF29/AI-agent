"""测试夹具：跨平台目录链接。

Windows 普通用户没有 ``SeCreateSymbolicLinkPrivilege``，``os.symlink`` 会报
``WinError 1314``；目录 junction 不需要该特权，且同样会被 ``Path.resolve``
跟随，足以覆盖“链接逃逸数据根”的守卫分支。POSIX 仍走普通符号链接。
"""
import os
import subprocess
from pathlib import Path


def make_dir_link(link, target):
    """在 ``link`` 位置建一个指向 ``target`` 的目录链接。"""
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       check=True, capture_output=True)
        return Path(link)
    os.symlink(str(target), str(link), target_is_directory=True)
    return Path(link)


def remove_dir_link(link):
    """删除目录链接本身，不碰链接目标；缺失时静默返回。"""
    path = Path(link)
    if not path.exists():
        return
    if os.name == "nt":
        os.rmdir(path)
    else:
        path.unlink()
