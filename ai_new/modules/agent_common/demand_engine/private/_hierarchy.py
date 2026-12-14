"""Organizational edges only. Tag groups contain roots, never executable steps."""


class HierarchyError(ValueError):
    def __init__(self, code, detail):
        super().__init__(f"{code}: {detail}")
        self.code = code


def _valid_id(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def build(records, tag_names):
    """Return an ID-indexed forest without nesting or recursively copying subtrees."""
    nodes, roots = {}, {}
    for record in records:
        key = record.get("id")
        parent = record.get("parent_id")
        if not _valid_id(key) or (parent is not None and not _valid_id(parent)):
            raise HierarchyError("invalid_demand_id", f"{key!r} -> {parent!r}")
        if key in nodes:
            raise HierarchyError("duplicate_demand_id", key)
        status = "active" if record.get("enabled", True) else "disabled"
        nodes[key] = {"id": key, "title": record.get("title", ""),
                      "status": "retired" if record.get("retired") else status,
                      "parent_id": parent, "children": []}
        if parent is None:
            group = (record.get("tags") or ["core"])[0]
            roots.setdefault(group, []).append(key)

    # Walk parent chains iteratively, including components unreachable from any root.
    done = set()
    for key in sorted(nodes):
        path = {}
        current = key
        while current is not None and current not in done:
            if current in path:
                cycle = list(path)[path[current]:] + [current]
                raise HierarchyError("demand_parent_cycle", " -> ".join(cycle))
            path[current] = len(path)
            parent = nodes[current]["parent_id"]
            if parent is not None and parent not in nodes:
                raise HierarchyError("missing_demand_parent", f"{current} -> {parent}")
            current = parent
        done.update(path)
        parent = nodes[key]["parent_id"]
        if parent is not None:
            nodes[parent]["children"].append(key)

    labels = {"retired": "已退役", **tag_names}
    return {"groups": [{"id": key, "title": labels.get(key, key), "children": sorted(ids)}
                       for key, ids in sorted(roots.items())],
            "nodes": nodes}
