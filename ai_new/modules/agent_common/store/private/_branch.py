"""One private workspace and immutable publication copies per checkpoint branch."""
from contextlib import contextmanager
from contextvars import ContextVar
import base64
import hashlib
import os
from pathlib import Path
import tempfile

from hive_policy import bind_messages, module_text, policy
from . import _isolate

active = ContextVar("checkpoint_storage", default=None)


class Workspace:
    def __init__(self, ticket, inventory=None, *, storage=None):
        self.storage = storage
        self.ticket = ticket
        self.inventory = inventory
        self.owner = tempfile.TemporaryDirectory(prefix="hive-run-")
        parent = Path(self.owner.name).resolve()
        self.root = parent / parent.name
        self.root.mkdir()
        self.data = parent / "data"
        self.vector_cache = {}
        self.publications = []

    @contextmanager
    def activate(self):
        token = active.set(self)
        try:
            with bind_messages(self.storage):
                yield
        finally:
            active.reset(token)

    def resolve(self, payload):
        if (payload.get("ticket") or "").casefold() != self.ticket.casefold():
            raise ValueError(module_text("agent_common/store", "workspace_ticket"))
        cwd = _isolate.workspace_cwd(self.root, payload.get("cwd"), virtual=os.name != "nt")
        visible = str(cwd) if os.name == "nt" else (
            (Path("/workspace") / cwd.relative_to(self.root)).as_posix() if cwd.is_relative_to(self.root) else "")
        return dict(ok=True, mode="checkpoint", ticket=self.ticket, dirs={}, capability={},
                    project=payload["project"], root=str(self.root), cwd=str(cwd),
                    cwd_default=cwd == self.root, cwd_allowed=cwd.is_relative_to(self.root),
                    sandbox=dict(engine="checkpoint", root=str(self.root), cwd=visible))

    def check_capture(self, raw):
        if (len(self.publications) >= policy.storage.capture_files
                or sum(row["size"] for row in self.publications) + len(raw) > policy.storage.whole_file_bytes):
            raise ValueError(module_text("agent_common/store", "capture_limit"))

    def capture(self, path, raw):
        self.check_capture(raw)
        self.publications.append(dict(path=path, size=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                                      content=base64.b64encode(raw).decode()))

    def listing(self, rows):
        if self.inventory is None:
            raise ValueError(module_text("agent_common/store", "missing_inventory"))
        items = {i["path"]: i for i in self.inventory}
        items.update((i["path"], i) for i in rows)
        return list(items.values())

    def close(self):
        self.owner.cleanup()
