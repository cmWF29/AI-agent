"""Keep the running ticket separate from the saved practices it can inspect."""

from hive_policy import policy
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from copy import deepcopy

from . import _contract as contract


_current = ContextVar("ticket_writer", default=None)
_ownership = ContextVar("ticket_ownership", default=None)
_recall_events = ContextVar("recall_events", default=None)


@contextmanager
def record_recall(turn):
    """Bind concurrent selectors and explicit searches to their issuing practice."""
    token = _recall_events.set(turn.get("recall_events"))
    try:
        yield
    finally:
        _recall_events.reset(token)


def recall_event(source, state="failed"):
    """A raised or invalid response leaves the dispatch marked as failed."""
    event = dict(source=source, state=state)
    # A private step can finish a slot issued by an earlier decision.
    events = getattr(_current.get(), "recall_events", _recall_events.get())
    if events is not None:
        events.append(event)
    return event


def reported_usage(result):
    usage = result.get("usage") if isinstance(result, dict) else None
    if not isinstance(usage, dict):
        return {}
    return {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens",
                                  "cache_hit_tokens", "cache_miss_tokens")
            if type(usage.get(k)) is int and usage[k] >= 0}


@contextmanager
def private_archive(texts, *, archive_id=None, vectors=None, recall_events=None):
    class Buffer:
        def submit(self, write, ctx, path, value):
            if not isinstance(value, str):
                raise ValueError(contract.text("journal_errors", "fork"))

    writer = Buffer()
    writer.archive_id = archive_id
    writer.private = True
    writer.texts = texts
    writer.vectors = vectors if vectors is not None else {}
    if recall_events is not None:
        writer.recall_events = recall_events
    reset = _current.set(writer)
    try:
        yield
    finally:
        _current.reset(reset)


class WriteError(RuntimeError):
    pass


@contextmanager
def ownership(cluster, owner, lease, claim):
    token = _ownership.set((cluster, owner, lease, claim))
    try:
        require_owner()
        yield
    finally:
        _ownership.reset(token)


def require_owner():
    active = _ownership.get()
    if active is None:
        return
    cluster, owner, lease, claim = active
    try:
        if hasattr(claim, "check"):
            claim.check()
        lost = lease and hasattr(cluster, "owns") and not cluster.owns(owner, lease["token"])
    except Exception as exc:
        raise WriteError(contract.text("journal_errors", "owner")) from exc
    if lost:
        raise WriteError(contract.text("journal_errors", "lease"))


def archive(write, ctx, path, value):
    writer = _current.get()
    if writer is None:
        write(ctx, path, value)
        return
    if isinstance(value, str):
        if writer.texts.get(path) == value:
            return
        writer.texts[path] = value
    writer.submit(write, ctx, path, value)


def is_private():
    return getattr(_current.get(), "private", False)


def private_vectors():
    return getattr(_current.get(), "vectors", None)


def archive_id():
    return getattr(_current.get(), "archive_id", None)


def pending_text(path):
    writer = _current.get()
    return writer.texts.get(path) if writer else None


class Writer:
    """One ordered stream per running ticket. A barrier observes all earlier failures."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=policy.storage.journal_workers, thread_name_prefix="ticket-write")
        self.texts = {}
        self.jobs = []
        self.background = None

    async def __aenter__(self):
        self.token = _current.set(self)
        return self

    async def __aexit__(self, *exc):
        _current.reset(self.token)
        try:
            await self.drain()
        finally:
            self.pool.shutdown(wait=True)

    def submit(self, fn, *args):
        previous = self.jobs[-1] if self.jobs else None

        def ordered():
            if previous is not None:
                previous.result()
            require_owner()
            return fn(*args)

        job = self.pool.submit(copy_context().run, ordered)
        self.jobs.append(job)
        return job

    async def drain(self):
        if not self.jobs:
            return
        last = asyncio.wrap_future(self.jobs[-1])
        try:
            await asyncio.shield(last)
        except asyncio.CancelledError:
            await last
            raise
        except Exception as exc:
            raise WriteError(contract.text("journal_errors", "write", detail=exc)) from exc
        finally:
            self.jobs.clear()
            self.texts.clear()

    def record(self, checkpoint, ctx, path, before, rec):
        if self.background is not None:
            raise WriteError(contract.text("journal_errors", "pending"))
        batch = rec.detach()
        count = len(batch["messages"])
        self.background = (self.submit(checkpoint, ctx, path, before, batch), count)

    async def published(self, before, rec):
        if self.background:
            job, count = self.background
            await self.drain()
            before = job.result()
            self.background = None
            rec["messages"].extend(before["messages"][count:])
            rec["practices"].staged.clear()
        return before

    async def save(self, checkpoint, ctx, path, before, rec):
        before = await self.published(before, rec)
        job = self.submit(checkpoint, ctx, path, before, rec)
        await self.drain()
        return job.result()


class Batch(dict):
    def __init__(self, head, log, changes):
        super().__init__(head)
        self.log = log
        self.changes = changes

    def save(self, ctx, path, before):
        for kind, index, value in self.changes:
            if kind == "frame" and value is not None:
                ctx.api.structures.validate("Frame", value, f"journal.frame[{index}]")
        result = ctx.storage.publish("agent/logs", path, self.log, before, dict(self), self.changes)
        return result, dict(self)



class Practices:
    def __init__(self, log, ref):
        self.log = log
        self.pending = {}
        self.staged = {}
        self.last = ref.get("last")
        self.latest = None

    def __bool__(self):
        return self.last is not None

    def __iter__(self):
        rows = {int(k): v for k, v in self.log.read("practice").items()}
        rows.update(self.staged)
        rows.update(self.pending)
        for number in sorted(rows):
            yield rows[number]

    def get(self, number, default=None):
        if number in self.pending:
            return self.pending[number]
        if number in self.staged:
            return self.staged[number]
        if number == self.last and self.latest is not None:
            return self.latest
        row = self.log.read("practice", number).get(str(number))
        if number == self.last:
            self.latest = row
        return default if row is None else row

    def edit(self, number):
        row = self.get(number)
        if row is None:
            raise ValueError(contract.text("journal_errors", "missing", number=number))
        self.pending[number] = row
        return row

    def append(self, row):
        number = row["practice_id"]
        if self.last is not None and number <= self.last:
            raise ValueError(contract.text("journal_errors", "increment", number=number, previous=self.last))
        self.pending[number] = row
        self.last = number
        self.latest = row

    def __getitem__(self, index):
        if index != -1 or not self:
            raise IndexError(index)
        return self.get(self.last)


class Sources(dict):
    def __init__(self, saved):
        super().__init__(saved)
        self.pending = {}

    def __setitem__(self, key, value):
        self.pending[key] = value
        super().__setitem__(key, value)


class Stack:
    def __init__(self, log, depth=0, initial=()):
        self.log = log
        self.depth = depth
        self.active = {}
        self.pending = {}
        for frame in initial:
            self.append(frame)

    def __len__(self):
        return self.depth

    def __getitem__(self, index):
        if index < 0:
            index += self.depth
        if not 0 <= index < self.depth:
            raise IndexError(index)
        if index not in self.active:
            self.active[index] = self.log.read("frame", index)[str(index)]
        self.pending[index] = self.active[index]
        return self.active[index]

    def append(self, frame):
        self.active[self.depth] = self.pending[self.depth] = frame
        self.depth += 1

    def pop(self):
        self.depth -= 1
        self.pending.pop(self.depth, None)
        self.active.pop(self.depth, None)

    def published(self):
        self.pending.clear()
        self.active = {i: v for i, v in self.active.items() if i >= self.depth - policy.context.active_ancestors}


class Session(dict):
    def __init__(self, ctx, before):
        if before.keys() & {"stack", "sources", "practices"}:
            raise ValueError(contract.text("journal_errors", "inline"))
        super().__init__(deepcopy({k: v for k, v in before.items() if k != "journal"}))
        ref = before.get("journal") or {}
        self.log = ctx.storage.journal("agent/logs", ref)
        self.deliveries = {}
        self.message_count = 0
        self["practices"] = Practices(self.log, ref)
        self["sources"] = Sources(self.log.read("source"))
        self["stack"] = Stack(self.log, ref.get("depth", 0))

    def batch(self):
        turns, sources = self["practices"], self["sources"]
        stack = self.get("stack")
        if not isinstance(stack, Stack):
            stack = self["stack"] = Stack(self.log, initial=stack or ())
        for index in range(self.message_count, len(self["messages"])):
            message = self["messages"][index]
            if message.get("kind") == "delivery" and "content" in message:
                self.deliveries[index] = message
                self["messages"][index] = dict(kind="delivery", practice=message.get("practice"), delivery_ref=index)
        self.message_count = len(self["messages"])
        head = deepcopy({k: v for k, v in self.items() if k not in ("stack", "sources", "practices")})
        head["journal"] = dict(self.log.reference(), last=turns.last, depth=len(stack))
        changes = [("source", k, v) for k, v in sources.pending.items()]
        changes.extend(("delivery", k, v) for k, v in self.deliveries.items())
        changes.extend(("frame", k, v) for k, v in stack.pending.items())
        for number, turn in turns.pending.items():
            changes.append(("practice", number, turn))
            brief = {k: turn[k] for k in ("practice_id", "input_kind", "status", "tool", "caller", "operation", "dependencies", "inference",
                                        "started_at", "responded_at", "todo", "main_status", "recall_events")
                     if k in turn}
            brief["returned"] = (turn.get("dispatch") or {}).get("returned")
            brief.update(executed=turn.get("executed"), usage=turn.get("usage"), timings_ms=turn.get("timings_ms"),
                         retrieval_ms=turn.get("retrieval_ms"), previous_in_frame=turn.get("previous_in_frame"),
                         slots=(turn.get("dispatch") or {}).get("slots"),
                         delivered=bool(turn.get("delivery")), collected=bool(turn.get("return_to")),
                         failures=[r["name"] for r in turn.get("observations", {}).values() if contract.outcome(r) is False],
                         unconfirmed=[r["name"] for r in turn.get("observations", {}).values() if r.get("outcome_unknown")])
            changes.append(("timeline", number, brief))
        return Batch(head, self.log, changes)

    def release(self):
        self.deliveries.clear()
        self["practices"].pending.clear()
        self["sources"].pending.clear()
        self["stack"].published()

    def detach(self):
        batch = self.batch()
        batch.changes = deepcopy(batch.changes)
        self["practices"].staged.update(self["practices"].pending)
        self.release()
        return batch

    def save(self, ctx, path, before):
        result, head = self.batch().save(ctx, path, before)
        if result.get("ok"):
            self.release()
        return result, head
