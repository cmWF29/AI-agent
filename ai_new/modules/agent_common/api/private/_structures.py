"""Compile module declarations once. Validate both sides of every registered call."""
from hive_policy import module_text

from collections.abc import Mapping

from ._errors import ApiError


_PRIMITIVES = {
    "bool": bool, "int": int, "number": (int, float), "str": str, "bytes": bytes,
    "list": list, "map": dict, "mapping": Mapping, "value": object,
}


class Struct(dict):
    """A named request with checked field access, including optional reads."""
    __slots__ = ()

    def _field(self, key):
        if key not in self.__annotations__:
            raise ApiError(module_text("agent_common/api", "undeclared", record=type(self).__name__, key=key),
                           code="unknown_field", status=500)

    def get(self, key, default=None):
        self._field(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self._field(key)
        return super().__getitem__(key)

    def __getattr__(self, key):
        if key.startswith("_"):
            raise AttributeError(key)
        return self.get(key)


class Structures:
    def __init__(self, definitions, routes):
        self.fields = dict(definitions["structures"])
        self.open = set(definitions.get("extensible", []))
        self.inputs = {}
        self.outputs = {}
        for route, spec in routes.items():
            label = "".join(word.title() for word in route.replace(".", "_").split("_"))
            if set(spec) != {"in", "out"} or not isinstance(spec["in"], dict):
                raise ValueError(f"{route} must declare in and out in data/api.yaml")
            self.inputs[route] = self._add(label + "Input", spec["in"])
            out = spec["out"]
            self.outputs[route] = self._add(label + "Output", out) if isinstance(out, dict) else out
        for name, fields in self.fields.items():
            if not isinstance(fields, dict):
                raise ValueError(f"Expected a field map for {name}")
            for field, expression in fields.items():
                self._verify(f"{name}.{field}", expression)
        for route, expression in self.outputs.items():
            self._verify(route, expression)
            if any(t not in self.fields for t in expression.split("|")):
                raise ValueError(f"{route}.out must name a record or declare fields")
        self.classes = {name: type(name, (Struct,), {"__annotations__": fields, "__slots__": ()})
                        for name, fields in self.fields.items()}

    def _add(self, name, fields):
        if name in self.fields:
            raise ValueError(f"Duplicate structure {name}")
        self.fields[name] = fields
        return name

    def _verify(self, path, expression):
        if isinstance(expression, str):
            for part in expression.removesuffix("?").split("|"):
                name = part.removesuffix("[]")
                if name not in self.fields and name not in _PRIMITIVES and name != "callback":
                    break
            else:
                return
        raise ValueError(f"Unknown field type for {path}: {expression}")

    def names(self, expression):
        return set().union(*(self.fields[t] for t in expression.split("|")))

    def _record(self, name, data, path, extras=()):
        if not isinstance(data, dict):
            raise ValueError(module_text("agent_common/api", "expected", path=path, expected=name, actual=type(data).__name__))
        self._fields(self.fields[name], data, path, extras, name in self.open)

    def _fields(self, fields, data, path, extras=(), allow_extensions=False):
        if not allow_extensions:
            unknown = data.keys() - fields.keys() - set(extras)
            if unknown:
                raise ValueError(module_text("agent_common/api", "unexpected_fields", path=path, fields=sorted(map(str, unknown))))
        for key, kind in fields.items():
            if key not in data:
                if not kind.endswith("?"):
                    raise ValueError(module_text("agent_common/api", "required", path=path, key=key, kind=kind))
                continue
            self._value(kind, data[key], f"{path}.{key}")

    def _value(self, kind, value, path):
        if kind.endswith("?") and value is None:
            return
        kind = kind.removesuffix("?")
        if "|" in kind:
            errors = []
            for variant in kind.split("|"):
                try:
                    return self._value(variant, value, path)
                except ValueError as exc:
                    errors.append(str(exc))
            raise ValueError(module_text("agent_common/api", "alternatives").join(dict.fromkeys(errors)))
        if kind.endswith("[]") and isinstance(value, (list, tuple)):
            for i, item in enumerate(value):
                self._value(kind[:-2], item, f"{path}[{i}]")
            return
        if kind in self.fields:
            return self._record(kind, value, path)
        if kind == "callback" and callable(value):
            return
        if isinstance(value, _PRIMITIVES.get(kind, ())) and not (
                kind in ("int", "number") and isinstance(value, bool)):
            return
        raise ValueError(module_text("agent_common/api", "expected", path=path, expected=kind, actual=type(value).__name__))

    def validate(self, name, data, path):
        try:
            self._record(name, data, path)
        except ValueError as exc:
            raise ApiError(module_text("agent_common/api", "bad_record", error=exc, name=name), code="bad_record", status=500) from exc

    def demand(self, name, fields, data):
        if not isinstance(fields, dict):
            raise ValueError(f"{name}.yaml requires an input structure")
        if not isinstance(data, dict):
            raise ApiError(module_text("agent_common/api", "bad_input_kind", name=name), code="bad_input")
        try:
            self._fields(fields, data, name + ".input")
        except ValueError as exc:
            raise ApiError(module_text("agent_common/api", "bad_input", error=exc, name=name), code="bad_input") from exc

    def update_args(self, name, args, path):
        """The store binds rec under the lock. Check every other field before the batch starts."""
        fields = self.fields.get(self.inputs.get(name), {})
        if "rec" not in fields:
            raise ApiError(module_text("agent_common/api", "bad_update", path=path, name=name),
                           code="bad_update")
        try:
            self._fields({k: v for k, v in fields.items() if k != "rec"}, args, f"{path}.{name}.in")
        except ValueError as exc:
            raise ApiError(module_text("agent_common/api", "bad_write", error=exc, module=name.split(".")[0]),
                           code="bad_update") from exc

    def request(self, route, payload):
        name = self.inputs[route]
        try:
            self._record(name, payload, route + ".in")
        except ValueError as exc:
            raise ApiError(module_text("agent_common/api", "bad_dispatch", error=exc, module=route.split(".")[0]),
                           code="bad_payload", status=400) from exc
        return self.classes[name](payload)

    def response(self, route, payload, result):
        kind = self.outputs[route]
        path = route + ".out"
        try:
            if isinstance(result, dict) and dict.get(result, "ok") is False:
                extras = self.names(kind)
                if route == "runtime.apply":
                    extras.update(payload.get("echo") or {})
                self._record("Error", result, path, extras)
                if "|" not in kind:
                    for key in result.keys() & self.fields[kind].keys():
                        if key not in self.fields["Error"]:
                            self._value(self.fields[kind][key], result[key], f"{path}.{key}")
            elif route == "runtime.apply":
                self._record(kind, result, path, payload.get("echo") or {})
            else:
                self._value(kind, result, path)
        except ValueError as exc:
            raise ApiError(module_text("agent_common/api", "bad_return", error=exc, module=route.split(".")[0]),
                           code="bad_result", status=500) from exc
        return dict(result) if isinstance(result, Struct) else result
