"""One private workspace and immutable publication copies per checkpoint branch."""
from contextlib import contextmanager
from contextvars import ContextVar
import base64
import hashlib
import os
from pathlib import Path
import tempfile

active = ContextVar("checkpoint_storage", default=None)


class Workspace:
    def __init__(self, ticket, inventory=None):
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
            yield
        finally:
            active.reset(token)

    def resolve(self, payload):
        if (payload.get("ticket") or "").casefold() != self.ticket.casefold():
            raise ValueError("The workspace must belong to the checkpoint ticket.")
        cwd = (self.root / (payload.get("cwd") or ".")).resolve()
        visible = str(cwd) if os.name == "nt" else (
            (Path("/workspace") / cwd.relative_to(self.root)).as_posix() if cwd.is_relative_to(self.root) else "")
        return dict(ok=True, mode="checkpoint", ticket=self.ticket, dirs={}, capability={},
                    project=payload["project"], root=str(self.root), cwd=str(cwd),
                    cwd_allowed=cwd.is_relative_to(self.root),
                    sandbox=dict(engine="checkpoint", root=str(self.root), cwd=visible))

    def capture(self, path, raw):
        self.publications.append(dict(path=path, size=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                                      content=base64.b64encode(raw).decode()))

    def listing(self, rows):
        if self.inventory is None:
            raise ValueError("The checkpoint has no complete ticket file inventory.")
        items = {i["path"]: i for i in self.inventory}
        items.update((i["path"], i) for i in rows)
        return list(items.values())

    def close(self):
        self.owner.cleanup()
