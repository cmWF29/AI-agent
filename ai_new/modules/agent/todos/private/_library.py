"""Owner console for active, revision-bound catalogs and explicit local previews."""

from string import Template

from hive_policy import project_record_path

from . import _contract, _execute, _frames, _journal, _label_tree, _recall, _replay, _tool_labels
from ._context import call
from . import _skill

SOURCE_FIELDS = ("source", "version", "adaptation", "license_url", "license")


def commit(ctx, module, path, old, value):
    result = ctx.api.call("store.cas", dict(module=module, path=path, expected=old, value=value), caller=None)
    if not result.get("ok"):
        raise ValueError("Could not save this revision. Reload the library before trying again.")


def check(ctx, change, data):
    revision = _tool_labels.revision(ctx, data)
    if change is not None:
        if not change["confirm"]:
            raise ValueError("Confirm this change first.")
        if revision != change["revision"]:
            raise ValueError("The library changed. Reload and review the current version.")
    return revision


def project_record(ctx, project):
    if project is None:
        return {}
    if not project or call(ctx, "store.id", value=project)["id"] != project:
        raise ValueError("Select a valid project.")
    rec = call(ctx, "store.read", module="agent/projects", path=project_record_path(ctx.cfg, project)).get("value")
    if not rec or rec.get("id") != project:
        raise ValueError("Project unavailable.")
    return rec


def catalog(ctx, project, execution):
    items = call(ctx, "tools.pick", project=project)["items"]
    modes = execution["tool_access"]
    catalogs = {mode["catalog"]: _execute.requirement_catalog(items, mode["value"], execution)
                for mode in modes}
    tools, controls = catalogs["all"]
    stored = _tool_labels.read(ctx)
    _, stale = _tool_labels.route_status(ctx, tools.values(), stored)
    rows = []
    for name, item in tools.items():
        binding = item.get("binding")
        scope = "control" if name in controls else "builtin"
        if binding:
            scope = "shared" if binding["project"] == "*" else "project"
        rows.append(dict(name=name, read=name in catalogs["read"][0], scope=scope, description=item.get("desc", ""),
                         available_in=[m["label"] for m in modes if name in catalogs[m["catalog"]][0]],
                         params=item.get("params", []), returns=item.get("returns"),
                         workspace_files=(binding or {}).get("workspace_files"),
                         paths=_tool_labels.routes(_tool_labels.route(item, stored) or {}), stale=name in stale))
    return tools, stored, rows, catalogs


def can_register(ctx, project, tools):
    return bool(project and not project.get("archived") and ctx.cfg["server"]["auth"].get("enabled")
                and "exec" in tools and "project_tool" in tools)


def update_tool(ctx, project, tools, stored, disabled, change):
    name, action = change.get("name"), change["action"]
    if action in ("register", "replace", "unregister"):
        cmd = change.get("command")
        if not can_register(ctx, project, tools) or not name or not cmd:
            raise ValueError("Sign in to an authenticated server with exec and project_tool available.")
        prior = tools.get(name, {}).get("binding")
        if action == "register":
            if name in tools:
                raise ValueError("Choose a new command name.")
        elif not prior or cmd["scope"] != ("shared" if prior["project"] == "*" else "project"):
            raise ValueError("Choose an existing command in its current scope.")
        result = ctx.api.call("tools.manage_command", dict(project=project["id"], name=name,
                              revision=(prior or {}).get("revision"), command=cmd,
                              remove=action == "unregister"), caller=None)
        if result.get("ok") is False:
            raise ValueError(result["error"])
        return
    if action in ("enable", "disable"):
        if not project:
            raise ValueError("Select a project to change its exclusions.")
        if action == "enable" and name in disabled:
            wanted = [item for item in disabled if item != name]
        elif action == "disable" and name in tools and (tools[name].get("module") or tools[name].get("binding")):
            wanted = [*disabled, name]
        else:
            raise ValueError("Select an available project tool or an existing exclusion.")
        overrides = dict(project.get("overrides") or {}, tools=wanted)
        commit(ctx, "agent/projects", project_record_path(ctx.cfg, project["id"]), project, dict(project, overrides=overrides))
        return
    if name not in tools or action != "labels" or not isinstance(change.get("paths"), list):
        raise ValueError("Select a tool and provide label paths.")
    previous = _tool_labels.route(tools[name], stored)
    args = dict(name=name, action="save" if change["paths"] else "remove", paths=change["paths"],
                revision=_tool_labels.revision(ctx, previous))
    reply = _tool_labels.operate(ctx, args, session=dict(catalog=tools))
    if not reply.get("ok"):
        raise ValueError(reply["error"])


def methods(ctx, project, tools, visible, change):
    old, rows = _label_tree.snapshot(ctx)
    keys = list(rows)
    revision = check(ctx, change, [project, keys, old, visible])
    if change is None:
        items = []
        for row in rows.values():
            source = row.get("provenance") or {}
            items.append(dict(path=row["path"], overview=row["overview"], step=row["step"],
                              tree=row.get("tree", []), tools=row.get("tools", []),
                              provenance={k: source[k] for k in SOURCE_FIELDS if isinstance(source.get(k), str)}))
        return dict(revision=revision, methods=items, tools=visible)
    action = change["action"]
    position = change.get("position")
    if action == "install" and position is None:
        key = None
    elif action in ("edit", "remove") and position and 0 < position <= len(keys):
        key = keys[position - 1]
    else:
        raise ValueError("Choose a method from the current library or install a new one.")
    if action == "remove":
        del rows[key]
    else:
        item = dict(change.get("method") or {})
        if key is not None:
            item.update(checklist_id=key, revision=_label_tree.revision(ctx, rows[key]))
        prior = rows.get(key, {})
        unavailable = set(item.get("tools", ())) - tools.keys() - set(prior.get("tools", ()))
        if unavailable:
            raise ValueError("Unavailable in this project: " + ", ".join(sorted(unavailable)))
        target = _label_tree.save(ctx, rows, item, None)
        if key is None and target in old["checklists"]:
            raise ValueError("This method already exists. Open it to review changes.")
        source = {k: v for k, v in (item.get("provenance") or {}).items() if v}
        if source and not source.get("source", "").strip():
            raise ValueError("Include the source of this adaptation.")
        changed = dict(rows[target])
        if item.get("provenance") is not None:
            extra = {k: v for k, v in (prior.get("provenance") or {}).items()
                     if k not in SOURCE_FIELDS or not isinstance(v, str)}
            if source or extra:
                changed["provenance"] = {**extra, **source}
            else:
                changed.pop("provenance", None)
        rows[target] = changed
    commit(ctx, "agent/todos", _label_tree.STORE, old, dict(checklists=rows))
    return dict(revision=revision, result=dict(saved=True))


def prompts(ctx, data, execution, change):
    system = data["system"]
    groups = dict(system, summary=data["summary"], skill=data["skill"],
                  recall={k: data["recall"][k] for k in ("note", "method_link", "note_question", "selector", "selector_notes",
                                                        "selector_excerpt", "selector_context", "selector_evidence",
                                                        "linked", "unavailable")},
                  controls={row["name"]: row["desc"] for row in data["controls"]})
    revision = check(ctx, change, data)
    if change is None:
        return dict(revision=revision, prompts=groups, execution=execution)
    group, name, text = change.get("group"), change.get("name"), change.get("text")
    current = groups.get(group, {}).get(name)
    if change["action"] != "template" or not current or not text or not text.strip():
        raise ValueError("Choose an existing system fragment and enter its replacement.")

    def variables(value):
        template = Template(value)
        if not template.is_valid():
            raise ValueError("Invalid template. Escape literal dollar signs with $$.")
        return _contract.template_variables(template)

    if variables(current) != variables(text):
        raise ValueError("Preserve the original template variables and their counts.")
    if group in system:
        updated = dict(data, system={**system, group: {**system[group], name: text}})
    elif group == "controls":
        updated = dict(data, controls=[dict(row, desc=text) if row["name"] == name else row
                                       for row in data["controls"]])
        if name == "todo" and data["descriptions"]["todo"] == current:
            updated["descriptions"] = dict(data["descriptions"], todo=text)
    else:
        updated = {**data, group: {**data[group], name: text}}
    commit(ctx, "agent/todos", "prompts.yaml", data, updated)
    return dict(revision=revision, result=dict(saved=True))


def memory(ctx, project, ticket, change):
    if not project or not ticket or change is not None:
        raise ValueError("Choose one project and ticket. Journal evidence is read only.")
    rec = _replay.bound_session(ctx, dict(id=ticket))["value"]
    if rec["project"] != project:
        raise ValueError("Select a ticket from this project.")
    owner = [project, ticket, rec["id"]]
    if ref := rec.get("journal"):
        log = ctx.storage.journal("agent/logs", ref)
        rec["practices"] = _journal.Practices(log, ref)
    shown = {}

    def practices():
        for turn in rec.get("practices", []):
            if turn.get("main_status") == "answered":
                for hit in turn.get("memory_lookup", {}).get("shown", ()):
                    shown.setdefault((hit["number"], hit["view"]), set()).add(turn["practice_id"])
            yield turn

    docs = _recall.memory_documents(ctx, rec, practices(), "exchange", {}, snapshot=True)
    records = []
    for row in docs.values():
        origin = row["origin"]
        fields = ("number", "view", "status", "origin", "operation", "summarized_at", "summary_profile")
        details = {k: origin[k] for k in fields if k in origin}
        text = row["text"]
        if origin.get("tool_record"):
            text = origin["tool_record"] + "\n" + text
        rounds = shown.get((origin["number"], origin["view"]), ())
        records.append(dict(details, text=text, shown_in=sorted(rounds)))
    indexes = ctx.storage.vector_inventory("agent/logs", ["memory"], owner)
    return dict(revision=check(ctx, None, owner), records=records, indexes=indexes)


async def indexes(ctx, project, tools, visible, change):
    model = ctx.cfg.get("todos", {}).get("embedding_model")
    _, rows = _label_tree.snapshot(ctx)
    revision = check(ctx, change, [project, model, visible, rows])
    collections = ("tools", "checklists")
    result = {}
    if change is not None:
        query, name = change.get("query"), change.get("name")
        if change["action"] != "sync" or name not in collections or not query or not query.strip():
            raise ValueError("Choose Tools or Checklists and enter a search query.")
        turn = {}
        await _recall.candidates(ctx, list(tools.values()), query, turn, name, automatic=True)
        trace = turn["retrieval"]
        cache = trace.get("cache", {})
        if (trace.get("vector_error") or trace.get("catalog_error") or trace.get("label_error")
                or not cache.get("model_digest")):
            raise ValueError("Index sync incomplete. Check the local embedding service, model digest and catalog.")
        ranking = [dict(rank=row["rank"], score=row["cosine"],
                        label=" / ".join(row["path"]) if name == "checklists" else row["candidate"])
                   for row in trace["ranking"]]
        result = dict(indexed=cache["indexed"], reused=cache["hits"], ranking=ranking)
    return dict(revision=revision, model=model, result=result,
                indexes=ctx.storage.vector_inventory("agent/logs", collections))


async def manage(ctx, payload):
    section, change, project = payload["section"], payload.get("change"), payload.get("project")
    execution, data = payload["execution"], payload["prompts"]
    try:
        with _contract.bind(data, ctx.demand_engine, execution, ctx.codec, ctx.clock):
            rec = project_record(ctx, project)
            if change is not None and rec.get("archived"):
                raise ValueError("Archived projects are read only.")
            if section == "memory":
                return memory(ctx, project, payload.get("ticket"), change)
            if payload.get("ticket") is not None:
                raise ValueError("Only Memory accepts a ticket.")
            if section == "prompts":
                return prompts(ctx, data, execution, change)
            modes = execution["tool_access"]
            if section == "access" and change is None:
                return dict(revision=_tool_labels.revision(ctx, modes), access_modes=modes)
            tools, stored, visible, catalogs = catalog(ctx, project, execution)
            if section == "methods":
                if change and change["action"] == "adapt":
                    old, rows = _label_tree.snapshot(ctx)
                    revision = check(ctx, change, [project, list(rows), old, visible])
                    return dict(revision=revision, result=await _skill.preview(ctx, change.get("text"), tools))
                return methods(ctx, project, tools, visible, change)
            if section == "indexes":
                return await indexes(ctx, project, tools, visible, change)
            if section != "tools":
                raise ValueError("Choose a library section.")
            disabled = (rec.get("overrides") or {}).get("tools", [])
            revision = check(ctx, change, [rec, stored, tools])
            if change is not None:
                update_tool(ctx, rec, tools, stored, disabled, change)
                return dict(revision=revision, result=dict(saved=True))
            requirements = {key: _frames.available_requirements(eligible) for key, (eligible, _) in catalogs.items()}
            return dict(revision=revision, tools=visible, disabled=disabled, access_modes=modes, requirements=requirements,
                        commands=can_register(ctx, rec, tools))
    except ValueError as exc:
        return dict(ok=False, code="library", error=str(exc))
