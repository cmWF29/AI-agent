"""Keep the running ticket separate from the saved practices it can inspect."""

from hive_policy import (can_wake, check_decision, check_inbox, checkpoint_error, interrupt_allowed,
                         journal_bound as bound, journal_idle as idle, pending_messages as pending,
                         policy, resume_requested)
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar, copy_context
from copy import deepcopy

from . import _contract as contract


_current = ContextVar("ticket_writer", default=None)
_ownership = ContextVar("ticket_ownership", default=None)
_recall_events = ContextVar("recall_events", default=None)


_PREPARATION_FIELDS = ("available", "lookup_actions", "action_requests", "schema_order", "registrations", "recent_tools")


def stage_preparation(rec, frame):
    """Capture the exact reversible changes before grants or automatic search begin."""
    grants = deepcopy({key: frame[key] for key in _PREPARATION_FIELDS if key in frame})
    saved = dict(grants=grants, search_seq=rec["meta"].get("search_seq"))
    rec.preparation = saved
    return saved


def prepared(log, turn):
    """The answer identifies a single immutable preparation, never its contents."""
    number = turn["practice_id"]
    state = log.read("decision", number).get(str(number))
    check_decision(dict(id=log.uid, revision=log.revision), number, turn.get("prepared_revision"), state)
    return state


def restore_grants(frame, saved):
    """Recovery and rebuild undo the same grants. Nothing is derived from an answer."""
    grants = saved["grants"]
    for key in _PREPARATION_FIELDS:
        if key in grants:
            frame[key] = deepcopy(grants[key])
        else:
            frame.pop(key, None)


def reset_preparation(rec, frame, saved):
    """Undo the uncommitted search along with its grants when replacing a preparation."""
    restore_grants(frame, saved)
    meta = rec["meta"]
    if meta.get("search_seq") != saved["search_seq"]:
        key = contract.search_key(meta['search_seq'])
        rec["sources"].pop(key, None)
        if isinstance(rec["sources"], Sources):
            rec["sources"].pending.pop(key, None)
        if saved["search_seq"] is None:
            meta.pop("search_seq")
        else:
            meta["search_seq"] = saved["search_seq"]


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
        scope = cluster.execution(owner, lease) if lease and hasattr(type(cluster), "execution") else nullcontext()
        with scope:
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
        self.failure = None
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
        if self.failure is not None:
            raise self.failure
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
            self.background = None
            self.failure = WriteError(contract.text("journal_errors", "write", detail=exc))
            raise self.failure from exc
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
            if kind in ("frame", "decision") and value is not None:
                schema = "Frame" if kind == "frame" else "PreparedDecision"
                ctx.api.structures.validate(schema, value, f"journal.{kind}[{index}]")
        result = ctx.storage.publish("agent/logs", path, self.log, before, dict(self), self.changes)
        if result.get("ok") and any(kind == "practice" for kind, _, _ in self.changes):
            from . import _recall
            _recall.index_committed(ctx, self)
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

    def _cached(self, number):
        latest = self.latest if number == self.last else None
        return self.pending.get(number, self.staged.get(number, latest))

    def numbered(self, first, last, fields):
        """Use the same staged and unpublished rows as a single practice lookup."""
        low, high = first, last
        while low <= high and self._cached(low) is not None:
            low += 1
        while low <= high and self._cached(high) is not None:
            high -= 1
        rows = self.log.numbered("practice", low, high, fields) if low <= high else {}
        for number in range(first, last + 1):
            row = self._cached(number) or rows.get(str(number))
            if not row or row.get("practice_id") != number:
                raise ValueError(contract.text("journal_errors", "missing", number=number))
            yield row

    def get(self, number, default=None):
        cached = self._cached(number)
        if cached is not None:
            return cached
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

    def load_active(self):
        """Read missing owners together, preserving uncommitted frames and the pending write set."""
        saved = self.log.read("frame") if len(self.active) < self.depth else {}
        for index in range(self.depth):
            if index in self.active:
                continue
            frame = saved.get(str(index))
            if not isinstance(frame, dict):
                raise ValueError(contract.text("journal_errors", "frame", index=index, revision=self.log.revision))
            self.active[index] = frame
        return [self.active[i] for i in range(self.depth)]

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


def active_frames(stack):
    """Inspect the caller chain on both journal-backed runs and detached checkpoints."""
    return stack.load_active() if isinstance(stack, Stack) else stack


class Session(dict):
    def __init__(self, ctx, before):
        if before.keys() & {"stack", "sources", "practices"}:
            raise ValueError(contract.text("journal_errors", "inline"))
        super().__init__(deepcopy({k: v for k, v in before.items() if k != "journal"}))
        ref = before.get("journal") or {}
        self.log = ctx.storage.journal("agent/logs", ref)
        self.deliveries = {}
        # User inputs arrive outside the checkpoint transaction. Remember the
        # positions already committed and revisit only unassigned entries.
        cursor = self.log.read("inbox", "cursor").get("cursor")
        if ref:
            check_inbox(cursor, self.log.read("inbox", "request").get("request"), self.log.revision)
        self.message_count = cursor["count"] if cursor else 0
        self.queued = set(cursor["queued"]) if cursor else set()
        self.admissions = {} if cursor else {"request": before["meta"]["request"]}
        self["practices"] = Practices(self.log, ref)
        self["sources"] = Sources(self.log.read("source"))
        self["stack"] = Stack(self.log, ref.get("depth", 0))
        self.ticket = None
        self.ticket_changes = []
        self.preparation = None

    def stage_ticket(self, row):
        """Keep the ticket outside recall and store each new history entry once per run."""
        if row == self.ticket:
            return
        previous = len(self.ticket["history"]) if self.ticket else 0
        self.ticket = row
        record = dict(row)
        history = record.pop("history")
        self.ticket_changes = [("ticket", "state", dict(record=record, count=len(history)))]
        self.ticket_changes.extend(("ticket", i, history[i]) for i in range(previous, len(history)))

    def stage_messages(self):
        for index in range(self.message_count, len(self["messages"])):
            message = self["messages"][index]
            if message.get("kind") == "delivery" and "content" in message:
                self.deliveries[index] = message
                self["messages"][index] = dict(kind="delivery", practice=message.get("practice"), delivery_ref=index)
            elif message.get("kind") == "human":
                self.admissions[index] = message
                self.queued.add(index)
        for index in tuple(self.queued):
            message = self["messages"][index]
            if message.get("root_round") or message.get("superseded"):
                self.admissions[index] = message
                self.queued.remove(index)
        self.message_count = len(self["messages"])
        if self.admissions or self.deliveries:
            self.admissions["cursor"] = dict(count=self.message_count, queued=sorted(self.queued),
                                             human_count=self["meta"].get("human_count", 0))

    def batch(self):
        turns, sources = self["practices"], self["sources"]
        stack = self.get("stack")
        if not isinstance(stack, Stack):
            stack = self["stack"] = Stack(self.log, initial=stack or ())
        self.stage_messages()
        ref = dict(self.log.reference(), last=turns.last, depth=len(stack))
        waiting = self.get("in_flight")
        # A failed first read must leave the original queued owner available for retry.
        if (not self.log.revision and not self.ticket_changes) or (waiting and not self.ticket):
            if failure := self["meta"].get("recovery"):
                raise WriteError(failure)
            raise checkpoint_error("ticket_snapshot_missing", ref["revision"])
        if waiting:
            if self.preparation is None:
                raise checkpoint_error("preparation_missing", ref["revision"])
            waiting["prepared_revision"] = ref["revision"]
        head = deepcopy({k: v for k, v in self.items() if k not in ("stack", "sources", "practices")})
        head["journal"] = ref
        changes = [("source", k, v) for k, v in sources.pending.items()]
        changes.extend(self.ticket_changes)
        changes.extend(("inbox", k, v) for k, v in self.admissions.items())
        if waiting:
            # The model's answer can mutate the practice, including prior lookups.
            # Record the prepared turn before submission in the same frame revision.
            meta = {k: v for k, v in head["meta"].items() if k not in ("request", "successful")}
            state = dict(turn=head["in_flight"], meta=meta, journal=ref, preparation=self.preparation)
            check_decision(ref, waiting["practice_id"], ref["revision"], state)
            changes.append(("decision", waiting["practice_id"], state))
        changes.extend(("delivery", k, v) for k, v in self.deliveries.items())
        changes.extend(("frame", k, v) for k, v in stack.pending.items())
        for number, turn in turns.pending.items():
            changes.append(("practice", number, turn))
            brief = {k: turn[k] for k in ("practice_id", "input_kind", "status", "tool", "caller", "operation", "dependencies", "inference",
                                        "started_at", "responded_at", "todo", "main_status", "recall_events", "handoff", "handoff_from")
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
        self.admissions.clear()
        self.preparation = None
        self.ticket_changes.clear()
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
