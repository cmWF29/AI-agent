"""Process-local hints for the single node scheduler. Full checks bypass these hints."""


from hive_policy import policy


class Poll:
    def __init__(self, module, pattern):
        self.module = module
        self.pattern = pattern
        self.revision = ""
        self.versions = {}
        self.pending = set()
        self.deferred = {}
        self.next_due = None

    def ready(self, ctx):
        listing = ctx.api.call("store.glob", dict(module=self.module, pattern=self.pattern,
                                                  if_revision=self.revision), caller=None)
        if not listing.get("unchanged"):
            versions = listing.get("versions", {})
            paths = set(listing["items"])
            changed = {p for p in paths if p not in versions or self.versions.get(p) != versions[p]}
            self.pending = (self.pending & paths) | changed
            self.deferred = {p: at for p, at in self.deferred.items() if p in paths and p not in changed}
            self.next_due = min(self.deferred.values(), default=None)
            self.versions = versions
            self.revision = listing.get("revision") or ""
        if self.next_due is not None:
            now = ctx.api.call("clock.now", {}, caller=None)["ts"]
            if now >= self.next_due:
                for path, at in list(self.deferred.items()):
                    if now >= at:
                        self.pending.add(path)
                        del self.deferred[path]
                self.next_due = min(self.deferred.values(), default=None)
        return bool(self.pending)

    def retry(self, ctx, path):
        now = ctx.api.call("clock.now", {}, caller=None)["ts"]
        self.settle(path, now + policy.nodes.invalid_record_retry_seconds)

    def observe_write(self, ctx, path):
        """Acknowledge only this claimed path, never concurrent changes to other paths."""
        listing = ctx.api.call("store.glob", dict(module=self.module, pattern=self.pattern,
                                                  if_revision=self.revision), caller=None)
        if path in listing.get("versions", {}):
            self.versions[path] = listing["versions"][path]

    def settle(self, path, due=None):
        self.pending.discard(path)
        if due is not None:
            self.deferred[path] = due
            if self.next_due is None or due < self.next_due:
                self.next_due = due
