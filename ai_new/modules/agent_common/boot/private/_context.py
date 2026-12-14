"""Supply shared module context as a private tool of the composition root.

Only the composition root constructs Context. Modules receive it as an
argument without importing it. During setup, modules attach their own
interfaces to the context, including api, ApiError, hooks, tools, react,
llm, http and storage. This avoids cross-module imports. Context also
shares the root path, merged cfg and names of assembled modules.

Context implements no storage, error classes, domain logic or
logging. Modules emit events at their hook points for operations
to subscribe according to its rules. Each assignment ctx.X
= ... in setup identifies the provider of X without a separate
declaration. The composition root scans assignments and
assembles modules according to their dependency graph.
"""
from __future__ import annotations

from pathlib import Path


class Context:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.cfg = {}
        self.api = None      # Set by api
        self.ApiError = None  # Set by api
        self.hooks = None    # Set by hooks
        self.tools = None    # Set by tools
        self.loaded = {}     # module name -> module object
