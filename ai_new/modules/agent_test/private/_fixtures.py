"""Stage only release-owned module data and the test runner's own checks."""
import os
from pathlib import Path
import shutil

import yaml

from ai_new.modules.agent_common.boot.private import _release

ROOT = Path(__file__).resolve().parents[4]
MODULES = ROOT / "ai_new" / "modules"


def module_dir(group, name):
    """模块目录：组下面一层就是模块；"组即模块"（如 agent_test）也成立。"""
    candidate = MODULES / group / name
    return candidate if candidate.is_dir() else MODULES / group


def module_data(group, name):
    """某个模块自己的数据目录（部署覆盖优先，布局镜像 modules/）。"""
    module = module_dir(group, name)
    external = os.environ.get("AI_NEW_DATA")
    if external:
        return Path(external) / Path(*module.relative_to(MODULES).parts)
    return module / "data"


def stage(dest):
    """Mirror packaged inputs without copying checkout runtime files into tests."""
    dest = Path(dest)
    checked = set()
    checks = _release.checked_path(MODULES / "agent_test/data/checks.yaml")
    target = _release.checked_path(dest / "agent_test/checks.yaml", checked)
    for source, relative in _release.release_files(ROOT):
        path = _release.checked_path(dest / relative, checked)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_release.release_bytes(source, relative))
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(checks, target)
    return dest


def write_config(dest, config):
    path = Path(dest) / "agent_common" / "config" / "config.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False, default_flow_style=False), encoding="utf-8")
    return path
