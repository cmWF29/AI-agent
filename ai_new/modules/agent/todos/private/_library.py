"""Owner console for active, revision-bound catalogs and explicit local previews."""

from string import Template

from hive_policy import project_record_path, skill_sources

from . import _contract, _execute, _frames, _journal, _label_tree, _recall, _replay, _tool_labels
from ._context import call
from . import _flat, _knowledge, _skill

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
                         params=_flat.catalog_params(item), returns=item.get("returns"),
                         workspace_files=(binding or {}).get("workspace_files"),
                         requires_args=binding.get("requires_args", False) if binding else None,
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
    if (name not in tools or action != "labels" or not isinstance(change.get("paths"), list)
            or any(not isinstance(path, list) for path in change["paths"])):
        raise ValueError("Select a tool and provide label paths.")
    previous = _tool_labels.route(tools[name], stored)
    args = dict(name=name, action="save" if change["paths"] else "remove",
                path_segments=[label for path in change["paths"] for label in path],
                path_lengths=[len(path) for path in change["paths"]],
                revision=_tool_labels.revision(ctx, previous))
    reply = _tool_labels.operate(ctx, args, session=dict(catalog=tools))
    if not reply.get("ok"):
        raise ValueError(reply["error"])


def original(ctx, markdown, additions):
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError("Provide the complete nonempty Skill Markdown.")
    digest = ctx.codec.digest(markdown)
    if not digest["ok"]:
        raise ValueError("Skill Markdown must be UTF-8.")
    key = digest["hex"]
    if key not in additions:
        additions[key] = ctx.codec.pack_text(markdown)
    return key


def attach_sources(ctx, rows, sources, additions):
    if not sources:
        raise ValueError("Select at least one source to attach.")
    count = 0
    for position, item in enumerate(sources, 1):
        url = item["provenance"].get("source")
        version = item["provenance"].get("version")
        targets = [(key, source) for key, row in rows.items() for source in skill_sources(row)
                   if url and url.strip() and (source.get("provenance") or {}).get("source") == url
                   and (not version or source["provenance"].get("version") == version)]
        if not targets:
            raise ValueError(f"Source {position} does not match any installed method.")
        digest = original(ctx, item["markdown"], additions)
        for key, source in targets:
            prior = source.get("source_sha256")
            if prior and prior != digest:
                raise ValueError(f"Source {position} already has different Markdown. Edit that method instead.")
            if not prior:
                rows[key] = dict(rows[key], source_sha256=digest)
                count += 1
    return count


def source_metadata(row):
    provenance = row.get("provenance") or {}
    return {k: provenance[k] for k in SOURCE_FIELDS if isinstance(provenance.get(k), str)}


def save_originals(ctx, item, changed, prior, additions):
    def verified_digest(entry, existing=None):
        digest = original(ctx, entry["markdown"], additions) if "markdown" in entry else existing
        if "source_sha256" in entry and entry["source_sha256"] != digest:
            raise ValueError("The Markdown does not match its source digest. Review the original and try again.")
        return digest

    primary = verified_digest(item, prior.get("source_sha256"))
    if primary:
        changed["source_sha256"] = primary
    if "additional_sources" in item:
        known = {s["source_sha256"] for s in prior.get("additional_sources", [])}
        extra = []
        for source in item["additional_sources"]:
            provenance = source_metadata(source)
            if not provenance.get("source", "").strip():
                raise ValueError("Include the source of each additional original.")
            digest = source.get("source_sha256")
            digest = verified_digest(source, digest if digest in known else None)
            if not digest:
                raise ValueError("Provide the Markdown for each new original.")
            extra.append(dict(provenance=provenance, source_sha256=digest))
        if extra:
            changed["additional_sources"] = extra
        else:
            changed.pop("additional_sources", None)
    if changed.get("additional_sources") and not primary:
        raise ValueError("Include the primary Markdown before adding more originals.")
    digests = [s["source_sha256"] for s in skill_sources(changed) if s.get("source_sha256")]
    if len(set(digests)) != len(digests):
        raise ValueError("List each original only once per method.")
    return set(digests)


def save_method(ctx, rows, method, key, additions):
    item = dict(method)
    prior = rows.get(key, {})
    if key is not None:
        item.update(checklist_id=key, revision=_label_tree.revision(ctx, prior))
    size = len(rows)
    target = _label_tree.save(ctx, rows, item, None)
    if key is None and len(rows) == size:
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
    digests = save_originals(ctx, item, changed, prior, additions)
    if key is None and digests and not item.get("allow_shared_source"):
        for row in rows.values():
            if any(s.get("source_sha256") in digests for s in skill_sources(row)):
                path = " / ".join(row["path"])
                raise ValueError(f"Original already installed under {path}. Edit it or confirm a distinct adaptation.")
    rows[target] = changed


async def methods(ctx, project, tools, stored, visible, change):
    old, rows = _label_tree.snapshot(ctx)
    keys = list(rows)
    links = _tool_labels.associations(ctx, tools, stored, project=project)
    routes = [dict(path=list(path), available=[n for n in names if n in tools],
                   unavailable=[n for n in names if n not in tools]) for path, names in links.items()]
    revision = check(ctx, change, [project, keys, old["checklists"], visible, routes])
    if change is None:
        items = []
        for row in rows.values():
            items.append(dict(path=row["path"], overview=row["overview"], **_label_tree.focus_field(row), step=row["step"],
                              tree=row.get("tree", []),
                              provenance=source_metadata(row)))
            if digest := row.get("source_sha256"):
                items[-1]["source_sha256"] = digest
            if extra := row.get("additional_sources"):
                items[-1]["additional_sources"] = [dict(provenance=source_metadata(s), source_sha256=s["source_sha256"])
                                                    for s in extra]
        return dict(revision=revision, methods=items, tools=visible, routes=routes)
    action = change["action"]
    if action == "adapt":
        return dict(revision=revision, result=await _skill.preview(ctx, change.get("text"), tools, stored))
    position = change.get("position")
    if action in ("install", "install_batch", "attach_sources") and position is None:
        key = None
    elif action in ("edit", "remove", "source") and position and 0 < position <= len(keys):
        key = keys[position - 1]
    else:
        raise ValueError("Choose a method from the current library or install a new one.")
    if action == "source":
        digest = change.get("source_sha256", rows[key].get("source_sha256"))
        if not digest:
            raise ValueError("This method has no stored Skill Markdown.")
        if not any(s.get("source_sha256") == digest for s in skill_sources(rows[key])):
            raise ValueError("Choose an original attached to this method.")
        markdown = ctx.codec.unpack_text(old["originals"][digest])
        if ctx.codec.digest(markdown)["hex"] != digest:
            raise ValueError("Stored Skill Markdown failed its integrity check.")
        return dict(revision=revision, result=dict(markdown=markdown, sha256=digest))
    additions = {}
    count = 1
    if action == "attach_sources":
        count = attach_sources(ctx, rows, change.get("sources"), additions)
    elif action == "remove":
        del rows[key]
    else:
        batch = change.get("methods") if action == "install_batch" else [change.get("method") or {}]
        if not batch:
            raise ValueError("Select at least one reviewed method.")
        count = len(batch)
        for number, method in enumerate(batch, 1):
            try:
                save_method(ctx, rows, method, key, additions)
            except ValueError as exc:
                if action == "install_batch":
                    raise ValueError(f"Method {number} could not be installed. {exc}") from exc
                raise
    _label_tree.commit(ctx, old, rows, additions=additions)
    status = {} if action == "attach_sources" else await _recall.reconcile_checklists(ctx)
    return dict(revision=revision, result=dict(saved=True, count=count, **status))


def prompts(ctx, data, execution, change):
    system = data["system"]
    keys = ("note", "focus", "method_link", "reranker_query", "selector", "selector_operations",
            "selector_notes", "selector_memory", "selector_source", "selector_source_id", "ranked", "opened", "unavailable")

    def fragments(group, names):
        for key in names:
            if key not in data.get(group, {}):
                raise ValueError(f"Missing {group}.{key} in agent/todos/prompts.yaml. Stage the matching templates.")
        return {key: data[group][key] for key in names}

    groups = dict(system, skill=data["skill"],
                  reranker_instructions=fragments("reranker_instructions", ("tools", "notes", "memory", "knowledge")),
                  selector_collections=data["selector_collections"], recall=fragments("recall", keys),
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

    def passage_key(row):
        # Rebuilding with different boundaries can change a passage at the same offset.
        return row["number"], row["view"], row.get("part"), row.get("offset"), row.get("limit")

    def practices():
        for turn in rec.get("practices", []):
            if turn.get("main_status") == "answered":
                for hit in turn.get("memory_lookup", {}).get("shown", ()):
                    shown.setdefault(passage_key(hit), set()).add(turn["practice_id"])
            yield turn

    docs = _recall.memory_documents(ctx, rec, practices(), "exchange", {}, snapshot=True)
    records = []
    for row in docs.values():
        origin = row["origin"]
        fields = ("number", "view", "status", "origin", "operation", "part", "offset", "limit", "chars")
        details = {k: origin[k] for k in fields if k in origin}
        text = row["text"]
        rounds = shown.get(passage_key(origin), ())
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
        if name == "checklists":
            _recall.prune_checklists(ctx)
        turn = {}
        with _recall.query_batch([dict(origin="assignment", query=query)]):
            await _recall.candidates(ctx, list(tools.values()), query, turn, name, automatic=True)
        trace = turn["retrieval"]
        cache = trace.get("cache", {})
        empty = name == "checklists" and trace.get("population") == 0
        if (trace.get("vector_error") or trace.get("catalog_error") or trace.get("label_error")
                or not empty and not cache.get("model_digest")):
            raise ValueError("Index sync incomplete. Check the local embedding service, model digest and catalog.")
        ranking = []
        for row in trace["ranking"]:
            label = " / ".join(row["path"]) if name == "checklists" else row["candidate"]
            match = dict(rank=row["rank"], score=row["cosine"], label=label)
            if "clause_rank" in row:
                match.update(clause=query[row["start"]:row["end"]], clause_rank=row["clause_rank"],
                             full_rank=row["full_rank"])
                if "matched_view" in row:
                    match["matched_view"] = row["matched_view"]
            ranking.append(match)
        result = dict(indexed=0 if empty else cache["indexed"], reused=0 if empty else cache["hits"],
                      ranking=ranking)
        if trace.get("clause_error"):
            result["clause_error"] = trace["clause_error"]
    return dict(revision=revision, model=model, result=result,
                indexes=ctx.storage.vector_inventory("agent/logs", collections))


async def manage(ctx, payload):
    section, change, project = payload["section"], payload.get("change"), payload.get("project")
    execution, data = payload["execution"], payload["prompts"]
    try:
        with _contract.bind(data, ctx.demand_engine, execution, ctx.codec, ctx.clock):
            rec = project_record(ctx, project)
            if change is not None and rec.get("archived") and (section, change["action"]) not in (
                    ("knowledge", "search"), ("methods", "source")):
                raise ValueError("Archived projects are read only.")
            if section == "memory":
                return memory(ctx, project, payload.get("ticket"), change)
            if payload.get("ticket") is not None:
                raise ValueError("Only Memory accepts a ticket.")
            if section == "knowledge":
                return await _knowledge.manage(ctx, rec, change, check)
            if section == "prompts":
                return prompts(ctx, data, execution, change)
            modes = execution["tool_access"]
            if section == "access" and change is None:
                return dict(revision=_tool_labels.revision(ctx, modes), access_modes=modes)
            tools, stored, visible, catalogs = catalog(ctx, project, execution)
            if section == "methods":
                return await methods(ctx, project, tools, stored, visible, change)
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
