"""One decision and effect loop for a claimed owner or a private checkpoint."""
from . import _contract as contract, _execute as execute, _frames as frames, _journal as journal


class Live:
    """Claimed storage, cancellation and allowance effects for the live ticket."""
    def __init__(self, ctx, payload, before, writer, started):
        self.ctx, self.payload, self.before = ctx, payload, before
        self.path, self.writer = payload["path"], writer
        self.started, self.measured = started, contract.now()

    async def save(self, rec):
        self.before = await self.writer.save(execute.checkpoint, self.ctx, self.path, self.before, rec)

    def record(self, rec):
        self.writer.record(execute.checkpoint, self.ctx, self.path, self.before, rec)

    async def boundary(self, rec):
        if self.ctx.runtime.cancelled(rec["id"], self.started):
            if self.writer.background:
                await self.save(rec)
            return False
        pending = journal.pending(rec)
        if self.writer.background and pending and (
                not rec.get("stack") or any(m.get("interrupt") for m in pending)):
            await self.save(rec)
        execute.redirect(rec)
        return True

    def elapsed(self, meta):
        if meta.get("limits"):
            now = contract.now()
            execute.account(meta, seconds=max(0, now - self.measured))
            self.measured = now

    async def pause(self, rec, action):
        meta = rec["meta"]
        self.elapsed(meta)
        reached = execute.limit_reached(meta, action)
        if not reached:
            return False
        meta.update(exceeded=reached)
        rec["status"] = "idle"
        await self.save(rec)
        await execute.demand(self.ctx, "ticket-freeze", dict(
            id=rec["ticket"], origin=rec["id"], reason=contract.text("drive", "limit", resource=reached)))
        return True

    async def admitted(self, rec):
        """Persist the intended invocation before any model or tool effect."""
        await self.save(rec)
        execute.ticket(self.ctx, rec, self.payload)
        if not any(m.get("interrupt") for m in journal.pending(rec)):
            return True
        if turn := rec.get("in_flight"):
            turn.update(status="interrupted", main_status="skipped", error=contract.text("drive", "replaced"))
            rec["practices"].append(rec.pop("in_flight"))
        execute.redirect(rec)
        await self.save(rec)
        return False


def recover(rec):
    meta = rec["meta"]
    active = rec.pop("in_flight", None)
    if active:
        active.update(status="interrupted", error=contract.text("drive", "interrupted"))
        rec["practices"].append(active)
        if (rec.get("stack") and frames.pending_request(rec["stack"][-1], active["practice_id"])
                and not rec.get("pending_tool") and execute.unanswered(active)):
            journal.restore_grants(rec["stack"][-1], rec.preparation)
            frames.transition(rec["stack"][-1], "resume_request", practice=active["practice_id"])
            meta.pop("resume_request", None)
        else:
            meta["recovery"] = active["error"]
        rec.preparation = None
    if rec.get("pending_tool"):
        meta["recovery"] = contract.text("decision_text", "unconfirmed") + contract.text(
            "drive", "uncertain", name=rec["pending_tool"])
    if meta.get("recovery"):
        execute.redirect(rec)
    meta.pop("blocked", None)


def rebuild(rec):
    """Replace only this unconsumed preparation at its original input boundary."""
    turn = rec.pop("in_flight")
    frame = rec["stack"][-1]
    journal.reset_preparation(rec, frame, rec.preparation)
    frames.rewind_request(frame, turn["practice_id"])
    rec["meta"]["practice_seq"] = turn["practice_id"] - 1
    rec.preparation = None
    return {k: turn[k] for k in ("file_count", "file_error", "file_listing") if k in turn}


async def model(ctx, rec, policy, live, step):
    frame, meta = rec["stack"][-1], rec["meta"]
    if live:
        live.before = await live.writer.published(live.before, rec)
    begin = contract.now()
    turn = rec.get("in_flight") or execute.new_turn(rec, frame)
    number = turn["practice_id"]
    session = await execute.environment(ctx, rec, policy, number, frame)
    if step and not step.step:
        step.restore_files(ctx, session)
    if rec.get("in_flight"):
        request = step.request
    else:
        turn.update(recall_events=[], main_status="pending", timings_ms=dict(tools=0))
        options = step.options(ctx, session) if step else {}
        saved = journal.stage_preparation(rec, frame)
        try:
            with journal.record_recall(turn):
                request = await execute.prepare(ctx, rec, turn, frame, session, **options)
        except Exception:
            journal.reset_preparation(rec, frame, saved)
            rec.preparation = None
            raise
        meta["practice_seq"] = number
        rec["in_flight"] = turn
    if step:
        await step.edit(ctx, turn, request, frame)
    if live:
        if not await live.admitted(rec):
            return False
        request["cancel"] = dict(id=rec["id"], since=live.started)
        await execute.recall.stage_input(ctx, rec, turn)
    submitted = contract.now()
    times = turn["timings_ms"]
    times["prepare"] = round(1000 * (submitted - begin)) - times.get("recall", 0)
    journal.require_owner()
    turn["main_status"] = "failed"
    try:
        result = await contract.run("todo-infer", request)
        if result.get("ok") is not False:
            turn["main_status"] = "answered"
    finally:
        times["model"] = round(1000 * (contract.now() - submitted))
    if live:
        execute.meter_response(ctx, meta, result.get("usage"))
    if step:
        step.trace(ctx, turn, request, result, frame)
    execute.interpret(ctx, rec, turn, result, request, session)
    rec["practices"].append(rec.pop("in_flight"))
    if step:
        step.answered(turn)
    return True


async def tool(ctx, rec, policy, ticket_path, live, step, received):
    frame = rec["stack"][-1]
    invocation, session = await execute.dispatch_slot(ctx, rec, frame, policy)
    if live and not await live.admitted(rec):
        return False, False
    if step:
        step.space.publications.clear()
    # Publishing the wait cleared the dirty stack. Track the new receipt in the next revision.
    frame = rec["stack"][-1]
    closed = await execute.execute_slot(ctx, rec, frame, session, invocation, ticket_path,
                                        live.started if live else None, on_receipt=received)
    if live:
        execute.account(rec["meta"], "tools")
    return True, bool(closed)


async def run(ctx, rec, policy, ticket_path, *, live=None, step=None):
    """A private step yields before another decision, never between a call and its receipts."""
    meta = rec["meta"]
    if live:
        recover(rec)
    elif rec.get("in_flight") and step.rebuild:
        step.inventory = rebuild(rec)
    received = step.record_receipt if step else None
    decided = False
    while not meta.get("recovery"):
        journal.require_owner()
        if live and not await live.boundary(rec):
            return "cancelled"
        if not rec.get("stack") and (step or not ("next_input" in rec or journal.pending(rec))):
            meta["role_state"], rec["status"] = "completed", "idle"
            if live:
                live.elapsed(meta)
                await live.save(rec)
                if journal.pending(rec):
                    continue
            return "returned"
        meta["role_state"], rec["status"] = "working", "running"
        try:
            if not rec.get("stack"):
                execute.start(rec)
            action = "waiting_model" if rec.get("in_flight") else execute.next_action(ctx, rec, on_receipt=received)
            if action == "returned":
                continue
            if step and decided and action == "preparing":
                return "ready"
            if live:
                execute.ticket(ctx, rec, live.payload, snapshot=action == "preparing")
                if await live.pause(rec, action):
                    return "paused"
            if action == "slots":
                completed, closed = await tool(ctx, rec, policy, ticket_path, live, step, received)
                if closed:
                    if live:
                        await live.save(rec)
                    return "returned"
            else:
                with ctx.resident_counts():
                    completed = await model(ctx, rec, policy, live, step)
                decided = decided or completed
        except journal.WriteError:
            raise
        except Exception as exc:
            if step and step.row is None:
                raise
            meta["recovery"] = str(exc) or type(exc).__name__
            if turn := rec.pop("in_flight", None):
                turn.update(status="failed", error=meta["recovery"])
                rec["practices"].append(turn)
            break
        if live and completed:
            live.record(rec)
    frames.block(rec)
    # An explicit release which could not match an unanswered wait is now visibly blocked again.
    meta.pop("resume_request", None)
    meta.update(role_state="blocked", blocked=dict(reason="practice_interrupted", missing=[meta["recovery"]]))
    rec["status"] = "idle"
    if live:
        await live.save(rec)
        journal.require_owner()
        await execute.demand(ctx, "ticket-note", dict(id=rec["ticket"], text=meta["recovery"]))
    return "blocked"
