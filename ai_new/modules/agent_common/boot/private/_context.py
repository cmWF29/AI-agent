"""Hold the runtime components published by setup in dependency order."""
from __future__ import annotations

from pathlib import Path


class Context:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.cfg = {}
        self.api = None      # Set by api
        self.ApiError = None  # Set by api
        self.tools = None    # Set by tools
        self.loaded = {}     # module name -> module object
