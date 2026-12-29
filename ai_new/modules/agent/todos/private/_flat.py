"""Project tool arguments to one level. Restore storage and provider data only at their boundaries."""
from copy import deepcopy

from . import _contract as contract


_STEPS = {"step_ids", "steps", "parent_ids", "receive_from", "receive_to"}
_SCALARS = ("string", "number", "boolean", "null")


def _strings(values):
    return isinstance(values, list) and all(isinstance(v, str) for v in values)


def _check_columns(args):
    """Explain every mismatched column before decoding a replacement tree."""
    ids, steps = args.get("step_ids"), args.get("steps")
    issues = []
    replacing = bool(_STEPS.intersection(args))
    required = set()
    if replacing:
        required.update(("step_ids", "steps"))
        if not _strings(ids) or not _strings(steps) or len(ids) != len(steps):
            issues.append(contract.text("flat", "steps"))
        parents = args.get("parent_ids")
        if "parent_ids" in args and (not _strings(parents) or not _strings(steps)
                                    or len(parents) != len(steps)):
            issues.append(contract.text("flat", "parents"))
        if "receive_from" in args or "receive_to" in args:
            required.update(("receive_from", "receive_to"))
            sources, targets = args.get("receive_from"), args.get("receive_to")
            if (not _strings(sources) or not _strings(targets) or len(sources) != len(targets)
                    or targets and (not _strings(ids) or not set(targets).issubset(ids))):
                issues.append(contract.text("flat", "edges"))
    if "focus" in args:
        titles = args["focus"]
        if not _strings(titles) or not titles or any(not t.strip() or t.splitlines() != [t] for t in titles):
            issues.append(contract.text("flat", "focus"))
        if args.get("include"):
            if issues:
                issues.append(contract.text("flat", "composed_titles"))
        elif _strings(steps) or (not replacing and "checklist_id" not in args):
            extra = len(steps) if replacing else 0
            if _strings(titles) and len(titles) != extra + 1:
                issues.append(contract.text("flat", "titles", extra=extra, total=extra + 1))
    if issues:
        counts = []
        for name in ("step_ids", "steps", "parent_ids", "receive_from", "receive_to", "focus", "include"):
            if name in args:
                count = len(args[name]) if _strings(args[name]) else contract.text("flat", "invalid_list")
            elif name in required:
                count = contract.text("flat", "missing")
            else:
                continue
            counts.append(contract.text("flat", "column", field=name, count=count))
        raise ValueError(contract.text("flat", "columns", counts=", ".join(counts), issues=" ".join(issues)))


def checklist(args):
    """Omission keeps the tree. Explicit empty step columns replace it with an empty tree."""
    _check_columns(args)
    if not _STEPS.intersection(args):
        return args
    ids, steps = args["step_ids"], args["steps"]
    parents = args.get("parent_ids")
    nodes = [dict(id=key, step=steps[i], parent=parents[i] if parents else "") for i, key in enumerate(ids)]
    by_id = {node["id"]: node for node in nodes}
    if "receive_from" in args or "receive_to" in args:
        for source, target in zip(args["receive_from"], args["receive_to"], strict=True):
            by_id[target].setdefault("receive", []).append(source)
    return dict({k: v for k, v in args.items() if k not in _STEPS}, tree=nodes)


def proposal(method):
    """Expose a draft as the same arguments accepted by checklist.save."""
    result = dict(method)
    tree = result.pop("tree")
    result.update(step_ids=[row["id"] for row in tree], steps=[row["step"] for row in tree],
                  parent_ids=[row.get("parent", "") for row in tree])
    links = [(source, row["id"]) for row in tree for source in row.get("receive", ())]
    if links:
        result.update(receive_from=[source for source, _ in links], receive_to=[target for _, target in links])
    return result


def routes(args):
    if "path_segments" not in args and "path_lengths" not in args:
        return []
    labels, lengths = args.get("path_segments"), args.get("path_lengths")
    if (not _strings(labels) or not isinstance(lengths, list)
            or any(type(n) is not int or n <= 0 for n in lengths) or sum(lengths) != len(labels)):
        raise ValueError(contract.text("flat", "routes"))
    paths = []
    start = 0
    for length in lengths:
        paths.append(labels[start:start + length])
        start += length
    return paths


def check(name, args, spec, field):
    """Reject nested values and mismatched columns before any call in the batch runs."""
    if any(isinstance(v, dict) or isinstance(v, list) and any(isinstance(i, (dict, list)) for i in v)
           for v in args.values()):
        raise ValueError(contract.text("flat", "nested", field=field))
    if args.get("action") == "save":
        if name == "checklist":
            checklist(args)
        elif name == "tool_labels":
            routes(args)


def leaf(prop, *, array=True):
    """A native parameter has an explicit scalar type or a single array of scalars."""
    if (not isinstance(prop, dict) or not prop.get("type") or prop.keys() & {
            "properties", "patternProperties", "additionalProperties", "prefixItems", "$ref", "contentSchema"}):
        return False
    if prop["type"] == "array":
        return array and leaf(prop.get("items"), array=False)
    types = prop["type"] if isinstance(prop["type"], list) else [prop["type"]]
    return "items" not in prop and all(t in (*_SCALARS, "integer") for t in types)


def _pointer(parts):
    return "".join("/" + s.replace("~", "~0").replace("/", "~1") for s in parts)


def _parts(pointer):
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise ValueError(contract.text("flat", "remote_pointer", path=pointer))
    parts = tuple(s.replace("~1", "/").replace("~0", "~") for s in pointer[1:].split("/"))
    if _pointer(parts) != pointer:
        raise ValueError(contract.text("flat", "remote_pointer", path=pointer))
    return parts


def _type(schema):
    if schema is False:
        return contract.text("flat", "remote_forbidden")
    if isinstance(schema, dict) and schema.get("type"):
        kind = schema["type"]
        return "|".join(kind) if isinstance(kind, list) else kind
    return contract.text("flat", "remote_any")


def _guide(schema, path):
    """Describe dynamic keys and array members without a second serialized argument language."""
    if not isinstance(schema, dict):
        return
    for key, child in schema.get("properties", {}).items():
        sub = (*path, key)
        required = contract.text("flat", "remote_required") if key in schema.get("required", ()) else ""
        detail = child.get("description", "") if isinstance(child, dict) else ""
        yield " ".join(filter(None, (_pointer(sub), _type(child), required, detail)))
        yield from _guide(child, sub)
    if "items" in schema:
        yield _pointer((*path, "*")) + " " + _type(schema["items"])
        yield from _guide(schema["items"], (*path, "*"))


def _primitive(schema):
    """Keep public scalar constraints. Validate all other provider rules against the restored object."""
    result = {k: deepcopy(v) for k, v in schema.items() if k in (
        "type", "description", "minLength", "maxLength", "pattern", "minimum", "maximum",
        "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minItems", "maxItems", "uniqueItems")}
    if "enum" in schema and all(not isinstance(v, (dict, list)) for v in schema["enum"]):
        result["enum"] = deepcopy(schema["enum"])
    if "const" in schema and not isinstance(schema["const"], (dict, list)):
        result["const"] = schema["const"]
    if schema["type"] == "array":
        result["items"] = _primitive(schema["items"])
    return result


class _Projection:
    """Allocate collision-free names deterministically from one pinned MCP contract."""

    def __init__(self, schema):
        self.names = {}
        self.properties = {}
        self.required = []
        self.dynamic = False
        self.empty_objects = False
        self.required_arrays = []
        self.required_objects = []
        self.object_parents = []
        self.reserved = set(schema.get("properties", {}))
        self._walk(schema, (), True)
        self.columns = {}
        if self.dynamic or self.empty_objects:
            self._column("object_paths", contract.text("flat", "remote_objects"), paths=self.required_objects,
                         implicit=self.object_parents)
        if self.dynamic:
            self._column("array_paths", contract.text("flat", "remote_arrays"), paths=self.required_arrays)
            values = self._name("values")
            guide = ", ".join(_guide(schema, ()))
            desc = contract.text("flat", "remote_paths", values=values)
            if guide:
                desc += " " + contract.text("flat", "remote_fields", fields=guide)
            self._column("value_paths", desc)
            self._column("values", contract.text("flat", "remote_values", paths=self.columns["value_paths"]),
                         kind=list(_SCALARS))

    def _name(self, key):
        while key in self.reserved or key in self.properties:
            key += "_"
        return key

    def _column(self, key, desc, *, kind="string", paths=(), implicit=()):
        name = self._name(key)
        self.columns[key] = name
        field = dict(type="array", items=dict(type=kind))
        if paths:
            self.required.append(name)
            field["minItems"] = len(paths)
            desc += " " + contract.text("flat", "remote_required_paths", paths=", ".join(paths))
        if implicit:
            desc += " " + contract.text("flat", "remote_parent_paths", paths=", ".join(implicit))
        field["description"] = desc
        self.properties[name] = field

    def _walk(self, schema, prefix, required):
        if schema.get("additionalProperties") is not False or schema.get("patternProperties"):
            self.dynamic = True
        if prefix and not schema.get("required"):
            self.empty_objects = True
            if required:
                explicit = (schema.get("additionalProperties") is False
                            and not schema.get("properties") and not schema.get("patternProperties"))
                (self.required_objects if explicit else self.object_parents).append(_pointer(prefix))
        for key, prop in schema.get("properties", {}).items():
            path = (*prefix, key)
            needed = required and key in schema.get("required", ())
            if prop is False:
                continue
            if isinstance(prop, dict) and prop.get("type") == "object":
                self._walk(prop, path, needed)
                continue
            if leaf(prop):
                field = _primitive(prop)
            else:
                self.dynamic = True
                if isinstance(prop, dict) and prop.get("type") == "array":
                    if needed:
                        self.required_arrays.append(_pointer(path))
                    continue
                needed = False
                field = dict(type=list(_SCALARS))
                if isinstance(prop, dict) and prop.get("description"):
                    field["description"] = prop["description"]
            name = self._name("__".join(path)) if prefix else key
            if prefix:
                field["description"] = contract.text("flat", "remote_leaf", path=_pointer(path),
                                                     detail=field.get("description", "")).rstrip()
            self.names[name] = path
            self.properties[name] = field
            if needed:
                self.required.append(name)

    def restore(self, args):
        columns = {key: args[name] for key, name in self.columns.items() if name in args}
        paths, values = columns.get("value_paths", []), columns.get("values", [])
        if ("value_paths" in columns) != ("values" in columns) or len(paths) != len(values):
            raise ValueError(contract.text("flat", "remote_pair", paths=self.columns["value_paths"],
                                           values=self.columns["values"]))
        nodes = {(): {}}
        containers = {()}

        def insert(path, value):
            if path in nodes:
                raise ValueError(contract.text("flat", "remote_conflict", path=_pointer(path)))
            nodes[path] = value

        for key, factory in (("object_paths", dict), ("array_paths", list)):
            for pointer in columns.get(key, ()):
                path = _parts(pointer)
                insert(path, factory())
                containers.add(path)
        for name, value in args.items():
            if name in self.columns.values():
                continue
            if name not in self.names:
                raise ValueError(contract.text("flat", "remote_extra", name=name))
            insert(self.names[name], value)
        for pointer, value in zip(paths, values):
            insert(_parts(pointer), value)
        for path in list(nodes):
            parent = path[:-1]
            while parent not in nodes:
                nodes[parent] = {}
                containers.add(parent)
                parent = parent[:-1]
        children = {}
        for path, value in nodes.items():
            if not path:
                continue
            parent = path[:-1]
            if parent not in containers:
                raise ValueError(contract.text("flat", "remote_conflict", path=_pointer(parent)))
            children.setdefault(parent, {})[path[-1]] = value
        for path, fields in children.items():
            target = nodes[path]
            if isinstance(target, list):
                if any(str(i) not in fields for i in range(len(fields))):
                    raise ValueError(contract.text("flat", "remote_indices", path=_pointer(path)))
                target.extend(fields[str(i)] for i in range(len(fields)))
            else:
                target.update(fields)
        return nodes[()]


def parameters(schema):
    projection = _Projection(schema)
    return dict(type="object", properties=projection.properties, required=projection.required, additionalProperties=False)


def remote(schema, args):
    """Validate before scheduling and again at execution using the same saved declaration."""
    from jsonschema import Draft202012Validator

    restored = _Projection(schema).restore(args)
    error = next(Draft202012Validator(schema).iter_errors(restored), None)
    if error:
        raise ValueError(contract.text("flat", "remote_invalid", path=error.json_path, reason=error.message))
    return restored


def catalog_params(tool):
    """Use the callable names and descriptions in retrieval, manuals and tool inspection."""
    if not tool.get("mcp"):
        return tool.get("params", [])
    schema = parameters(tool["input_schema"])
    return [dict(prop, name=name, desc=prop.get("description", ""), required=name in schema["required"])
            for name, prop in schema["properties"].items()]
