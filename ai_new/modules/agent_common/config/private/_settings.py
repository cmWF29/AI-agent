"""Build a typed console view without publishing the deployment mapping."""

from copy import deepcopy
from hashlib import sha256
import hmac
import os
import re

import yaml

import hive_policy as boot
from . import _loader


class Invalid(ValueError):
    """Only these error messages can reach the console."""


def _set(obj, path, value):
    *parents, leaf = path.split(".")
    for part in parents:
        obj = obj.setdefault(part, {})
    obj[leaf] = value


def _provider(row, config, names):
    url = (row.get("base_url") or "").rstrip("/")
    if not url:
        return "Unconfigured"
    if url in {f"http://{host}:{port}/v1" for port in config.get("ollama_ports", ())
               for host in ("localhost", "127.0.0.1")}:
        return "Ollama"
    if url == boot.DEEPSEEK_MESSAGES:
        return names["deepseek"]
    if url == boot.DEEPSEEK_BETA:
        return names["deepseek_strict"]
    return names["chat"]


def _profile_name(name):
    return isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name)


def _inputs(ctx, *, strict=False):
    def read(name):
        return _loader._read(ctx, name, strict=strict)
    return read("config.default.yaml"), read("config.yaml"), _loader._node_overlay(), read("pc-model.yaml")


def startup(ctx, *, strict=False):
    directory = boot.demand_directory()
    active = Snapshot(directory, _inputs(ctx, strict=strict), boot.policy, boot.startup_settings(directory))
    active.secret = os.urandom(boot.policy.session.nonce_bytes)
    return active


def _check(field, value):
    kind = field["kind"]
    if kind == "read":
        raise Invalid("This setting belongs to the deployment.")
    if kind == "bool":
        valid = type(value) is bool
    elif kind == "choice":
        valid = value in field["options"]
    elif kind == "number" or kind == "int":
        valid = (type(value) in ((int, float) if kind == "number" else (int,))
                 and field["min"] <= value <= field["max"])
    elif kind == "model":
        valid = (isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_][-A-Za-z0-9_./:]*", value)
                 and ".." not in value and not value.lower().endswith((":cloud", "-cloud")))
    else:
        valid = isinstance(value, str) and value.isprintable() and value.strip() == value and bool(value)
    if not valid:
        raise Invalid(f"Check the value for {field['label']}.")


def _catalog(rules):
    """Only explicitly documented controls can enter the public view."""
    fields = {}
    for section in rules["catalog"]:
        for key, row in section["fields"].items():
            if key in fields or not all(row.get(part, "").strip() for part in ("label", "description")):
                raise Invalid("Each console control needs a unique entry, a label and a description.")
            fields[key] = dict(row, section=section["section"], advanced=section["advanced"])
    for prefix in ("profile", "local", "config", "policy"):
        groups = [rules[prefix]] if prefix in ("profile", "local") else rules[prefix].values()
        scope = {"profile": "profile.", "local": "profile.", "policy": "policy."}.get(prefix, "")
        for group in groups:
            for key, rule in group.items():
                entry = fields.get(scope + key)
                if not entry or (rule in rules["ranges"] and not entry.get("unit")):
                    raise Invalid("Document every setting and its units in settings-control.yaml.")
    return fields


class Snapshot:
    def __init__(self, directory, inputs, settings, values):
        self.directory = directory
        self.rules = boot.controls(directory)
        self.catalog = _catalog(self.rules)
        self.values = values
        self.base, self.shared, self.local, self.pc = inputs
        self.env = {f"{s}.{k}": name for name, (s, k, _) in _loader.ENV_OVERRIDES.items() if os.getenv(name)}
        self.policy = settings.values()
        overlay = _loader._deep_merge(self.shared, self.local)
        if "pc_route" in values and "pc_route" not in self.local:
            overlay["pc_route"] = values["pc_route"]
        if (values.get("pc_route") == "local" and "pc_route" not in self.local
                and (overlay.get("llm", {}).get("api_key") or "llm.base_url" in self.env)):
            raise Invalid("The default provider is pinned by deployment. Keep the existing route.")
        self.cfg = _loader.deployment(self.base, overlay, self.pc, node_overlay=bool(self.local), settings=settings)
        self.cfg.setdefault("server", {})
        _loader._apply_env(self.cfg)
        self.fields = {}
        self.resident_fields = set()
        self.custom = {k.removeprefix("source."): v for k, v in values.items() if k.startswith("source.")}
        self._profiles(settings)
        # The managed local mirror can replace the default URL. Environment bindings win last.
        _loader._apply_env(self.cfg)
        self._fields()
        self._protected()
        if values.keys() - self.fields.keys() - {"source." + name for name in self.custom}:
            raise Invalid("Unknown setting. Reload the console and check your deployment.")

    def _source(self, path):
        if path in self.env:
            return self.env[path]
        for label, data in (("Node override", self.local), ("config.yaml", self.shared),
                            ("config.default.yaml", self.base)):
            if _loader._nested_get(data, path) is not None:
                return label
        if _loader._nested_get(self.policy["defaults"], path) is not None:
            return "platform-contract.yaml"
        return "Unset"

    def _field(self, key, group, current, source, rule="read", *, pinned=False):
        name = "profile." + key.rsplit(".", 1)[1] if key.startswith("profile.") else key
        field = dict(self.catalog[name], key=key, group=group,
                     next=current, source=source, kind=rule, override=key in self.values)
        if name in self.rules["upper_bounds"]:
            relation = dict(self.rules["upper_bounds"][name])
            for term in ("floor", "factor"):
                if term in relation:
                    relation[term] = _loader._nested_get(self.policy, relation[term])
            field["upper_bound"] = relation
        if rule in self.rules["ranges"]:
            low, high = self.rules["ranges"][rule]
            field.update(kind="number" if rule in ("fraction", "score") else "int", min=low, max=high)
        elif rule in self.rules["choices"]:
            field.update(kind="choice", options=self.rules["choices"][rule])
        if key in self.values and not pinned:
            if source == "Node override" or key in self.env:
                field.update(kind="read", source=source + " (overrides console)")
            else:
                _check(field, self.values[key])
                field.update(next=self.values[key], source="Console override")
        self.fields[key] = field
        return field["next"]

    def _profiles(self, settings):
        config = self.cfg["llm"]
        local = self.cfg.get("pc_route") == "local"
        profiles = config.setdefault("profiles", {})
        deployed = {"default": config, **profiles}
        self.sources = [name for name, row in deployed.items()
                        if row.get("base_url") and row.get("model") and not (name == "default" and local)]
        for name, source in self.custom.items():
            if (not _profile_name(name) or name in deployed or name == "pc" or source not in self.sources):
                raise Invalid("Choose an unused profile name and a configured service.")
        efforts = config.setdefault("ollama_reasoning_effort", {})
        unbound = {}
        for name in [*deployed, *self.custom]:
            if name in self.custom:
                profiles[name] = deepcopy({k: v for k, v in deployed[self.custom[name]].items()
                                           if k not in ("profiles", "ollama_reasoning_effort", "pricing")})
            row = config if name == "default" else profiles[name]
            group = "Profile · " + name
            prefix = "profile." + name + "."
            path = "llm." if name == "default" else "llm.profiles." + name + "."
            managed = bool(name == "pc" and self.cfg.get("pc_route"))
            relay_alias = self.custom.get(name) == "pc" and self.cfg.get("pc_route") == "relay"
            provider = _provider(row, config, self.rules["providers"])
            source = self._source(path + "base_url")
            if managed:
                source = "Managed " + self.cfg["pc_route"]
            elif local and name == "default" and "llm.base_url" not in self.env:
                source = "Alias of pc"
            elif name in self.custom:
                source = "From " + self.custom[name]
            self._field(prefix + "provider", group, provider, source)
            self._field(prefix + "credential", group, "Configured" if row.get("api_key") else
                        self.rules["providers"]["env"] if row.get("use_deepseek_env") else "None", "Deployment")
            if local and name == "default":
                continue
            rules = dict(self.rules["profile"])
            previous_model = row.get("model")
            if provider == "Ollama":
                rules.update(self.rules["local"])
            for key in sorted(rules, key=lambda key: key != "model"):
                rule = rules[key]
                if managed and key == "think" and row["model"] != previous_model:
                    efforts.setdefault(row["model"], efforts.get(previous_model))
                value = efforts.get(row.get("model")) if key == "think" else row.get(key)
                origin = self._source(path + key)
                if managed:
                    origin = ("pc-model.yaml" if key == "think" or key in self.pc["llm"]["profiles"]["pc"]
                              else "platform-contract.yaml")
                    if key == "timeout" and "pc_timeout" in self.cfg:
                        origin = self._source("pc_timeout")
                elif name in self.custom:
                    origin = source
                elif key == "think":
                    origin = self._source("llm.ollama_reasoning_effort")
                if (provider == "Unconfigured" or origin == "Node override"
                        or key == "think" and (name in self.custom or value is not None and type(value) is not bool)):
                    rule = "read"
                if relay_alias and key == "model":
                    # The relay permits only its resident model. Retain a previous local
                    # override on disk so returning to local mode restores that choice.
                    binding = "inactive" if prefix + key in self.values else "relay"
                    self._field(prefix + key, group, value, self.rules["providers"][binding], pinned=True)
                    continue
                resident = (provider == "Ollama" and row.get("model")
                            and row["model"] == boot.native_model(self.cfg))
                shared = resident and self.custom.get(name) == "pc"
                if key == "context_length":
                    window = boot.model_window(row, settings, managed=managed and resident)
                    if window:
                        unbound[name] = value
                        row[key] = window["context_length"]
                        self.resident_fields.add(prefix + key)
                        self._field(prefix + key, group, row[key], self.rules["providers"]["fixed_window"], pinned=True)
                        if prefix + key in self.values:
                            self._inactive(self.fields[prefix + key], source="fixed_window_inactive")
                        continue
                    if self.custom.get(name) in unbound and row["model"] != previous_model:
                        value = row[key] = unbound[self.custom[name]]
                if (resident and key == "keep_alive") or (shared and key == "num_batch"):
                    # The copy already holds the resolved PC value. Preserve any
                    # saved Ollama setting for a later switch away from the decoder.
                    self.resident_fields.add(prefix + key)
                    self._field(prefix + key, group, value, self.rules["providers"]["resident"], pinned=True)
                    if prefix + key in self.values:
                        self._inactive(self.fields[prefix + key])
                    continue
                requested = self._field(prefix + key, group, value, origin, rule)
                if shared and key == "context_length":
                    field = self.fields[prefix + key]
                    field["upper_bound"] = self.rules["resident_window"]
                    if requested > value:
                        requested = value
                        field["next"] = value
                        self._inactive(field)
                if prefix + key in self.values and rule != "read":
                    if key == "think":
                        efforts[row["model"]] = requested
                    else:
                        row[key] = requested
            if managed and local:
                config.update(row)

    def _inactive(self, field, *, source="resident_inactive"):
        field["source"] = self.rules["providers"][source]
        field["description"] += " " + self.rules["inactive_override"].format(value=self.values[field["key"]])

    def _fields(self):
        for group, rules in self.rules["policy"].items():
            for key, rule in rules.items():
                origin = "ticket-fork.yaml" if key.startswith("fork.") else "platform-contract.yaml"
                self._field("policy." + key, group, _loader._nested_get(self.policy, key), origin, rule)
        for group, rules in self.rules["config"].items():
            for key, rule in rules.items():
                origin = self._source(key)
                value = _loader._nested_get(self.cfg, key)
                if self.cfg.get("pc_route") and key.startswith("todos."):
                    if _loader._nested_get(self.pc, key) is not None:
                        origin = "pc-model.yaml"
                    elif _loader._nested_get(self.policy["pc"], key) is not None:
                        origin = "platform-contract.yaml"
                if (origin == "Node override" or key in self.env
                        or key.startswith("todos.recall_selector.") and not self.cfg.get("pc_route")
                        or key.startswith("pc_") and not self.pc):
                    rule = "read"
                requested = self._field(key, group, value, origin, rule)
                if key in self.values and rule != "read":
                    _set(self.cfg, key, requested)

    def _protected(self):
        cfg = self.cfg
        group = "Host and routing"
        for path in self.rules["status"]:
            value = _loader._nested_get(cfg, path)
            if path in ("server.token", "nodes.endpoint", "todos.embedding_url", "exec.windows_checkpoint_runtime", "web.bundle"):
                value = "Configured" if value else "Unset"
            source = self._source(path)
            if path == "todos.embedding_url" and cfg.get("pc_route"):
                source = "Managed " + cfg["pc_route"]
            self._field(path, group, value, source)
        for module in self.rules["paths"]:
            self._field(module + ".paths", "Deployment", len(cfg.get(module, {}).get("paths", {})),
                        "Deployment")
        notes = self.rules["explanation"]
        self._field("selector", "Recall", _loader._nested_get(cfg, "todos.recall_selector.profile"),
                    "pc-model.yaml")
        self._field("temperature", "Inference", notes["temperature"], "Provider contract")
        self._field("pricing", "Inference", notes["pricing" if cfg["llm"].get("pricing") else "no_pricing"],
                    self._source("llm.pricing"))
        self._field("ownership", "Deployment", "Automatic", "Runtime")

    def _view(self, revision):
        result = []
        for key in dict.fromkeys([*self.fields, *self.active.fields]):
            before = self.active.fields.get(key, {})
            row = self.fields.get(key)
            if row is None:
                row = dict(before, next=None, source="Removed", kind="read", override=False)
            result.append(dict(row, current=before.get("next"), origin=before.get("source", "New")))
        return dict(revision=revision, fields=result, sources=self.sources, custom=list(self.custom),
                    pending=self.values != self.active.values or any(f["current"] != f["next"] for f in result))

    def _change(self, payload):
        values = dict(self.values)
        created, removed = payload.get("create"), payload.get("remove")
        if created:
            name = created["name"]
            if name in self.custom:
                raise Invalid("Choose an unused profile name.")
            values["source." + name] = created["source"]
        if removed is not None:
            if removed not in self.custom:
                raise Invalid("Only a console-created profile can be removed.")
            del values["source." + removed]
            values = {k: v for k, v in values.items() if not k.startswith("profile." + removed + ".")}
        changed = set()
        for item in payload.get("changes") or ():
            key = item["key"]
            field = self.fields.get(key)
            if not field or key in changed:
                raise Invalid("Select a writable setting once.")
            changed.add(key)
            if item.get("reset"):
                if key not in values or "value" in item:
                    raise Invalid("Reset an existing override without supplying a value.")
                values.pop(key)
            else:
                # In one save a model switch may release a resident-owned field.
                # Validate it against the proposed profile before committing.
                if key not in self.resident_fields:
                    _check(field, item.get("value"))
                values[key] = item["value"]
        return values

    def _snapshot(self, ctx, values):
        directory = self.directory
        settings = boot.load_policy(directory, values)
        candidate = Snapshot(directory, _inputs(ctx), settings, values)
        candidate.active = self
        return candidate

    def _revision(self, text):
        digest = sha256()
        for name in ("settings-control", "platform-contract", "ticket-fork"):
            digest.update((self.directory / (name + ".yaml")).read_bytes())
        for name in ("config.default.yaml", "config.yaml", "pc-model.yaml"):
            path = _loader._data_dir() / name
            digest.update(path.read_bytes() if path.is_file() else b"")
        digest.update(repr(_loader._node_overlay()).encode())
        digest.update(repr(text).encode())
        return hmac.digest(self.secret, digest.digest(), "sha256").hex()

    def handle(self, ctx, payload):
        try:
            path = boot.settings_path(self.directory)
            text = path.read_text(encoding="utf8") if path.exists() else None
            revision = self._revision(text)
            staged = self._snapshot(ctx, yaml.safe_load(text) if text is not None else {})
            if payload.get("restart"):
                if payload.get("revision") != revision or any(payload.get(k) is not None for k in ("changes", "create", "remove")):
                    raise Invalid("Reload settings before restarting. Submit edits separately.")
                if not callable(getattr(ctx, "request_restart", None)):
                    raise Invalid("This host does not support a console restart.")
                if ctx.runtime.active_keys():
                    raise Invalid("This node has active work. Pause it or wait before restarting.")
                return dict(staged._view(revision), restarting=True)
            if not (payload.get("changes") or payload.get("create") or payload.get("remove") is not None):
                return staged._view(revision)
            if payload.get("revision") == revision:
                values = staged._change(payload)
                proposed = self._snapshot(ctx, values)
                for item in payload.get("changes") or ():
                    if not item.get("reset"):
                        field = proposed.fields[item["key"]]
                        if field["kind"] == "read":
                            raise Invalid("The selected service controls this field. Check the PC profile.")
                        if field["next"] != item["value"]:
                            raise Invalid("The profile's token budget exceeds the PC decoder window.")
                data = yaml.safe_dump(values, allow_unicode=True, sort_keys=True)
                store = ctx.storage.own(__file__)
                if (store.root.resolve() == path.parent.resolve() and self._revision(text) == revision
                        and store.write_text_locked(path.name, data, expected=text)):
                    return proposed._view(self._revision(data))
            return dict(ok=False, status=409, code="settings_conflict",
                        error="Settings changed. Reload and review your edits.")
        except Invalid as exc:
            return dict(ok=False, status=400, code="invalid_setting", error=str(exc))
        except (ValueError, TypeError, KeyError, OverflowError, AttributeError, yaml.YAMLError):
            return dict(ok=False, status=400, code="settings_contract",
                        error="Check the deployment, selected route, profile references and policy limits.")
        except OSError:
            return dict(ok=False, status=500, code="settings_storage",
                        error="Settings storage is unavailable. Check the data root and permissions.")
