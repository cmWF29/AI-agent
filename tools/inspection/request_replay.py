"""Drive the direct-ticket executor against in-memory observations, without starting a service."""
from copy import deepcopy
from functools import lru_cache
import inspect
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import yaml


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ai_new.modules.agent import artifacts, cloud, decompose, knowledge, nodes, secretary, sessions, tickets, timer, todos
from ai_new.modules.agent.todos.private import _execute
from ai_new.modules.agent.library.private import _pure as library
from ai_new.modules.agent.projects.private import _pure as projects
from ai_new.modules.agent_common import llm, react, tools, scope
from ai_new.modules.agent_common.codec.private import _codec


SESSION = "session.yaml"
TICKET = "ticket.yaml"
PAYLOAD = dict(path=SESSION, id="owner", ticket_path=TICKET)
DEFAULT = ROOT / "ai_new/modules/agent_common/config/data/config.default.yaml"
LOCAL = "http://127.0.0.1:11434/v1"
OBSERVATION = "⟨observation⟩"


class Boundary(BaseException):
    """A request with no further scripted model response."""


class Unsupported(BaseException):
    """Unexpected dependencies must never fall through to a real implementation."""


class ApiError(Exception):
    def __init__(self, message, code="error", status=400, **details):
        super().__init__(message)
        self.message, self.code, self.status = message, code, status


@lru_cache(None)
def read_doc(path):
    return yaml.load(path.read_text(encoding="utf-8-sig"), Loader=yaml.CSafeLoader) or {}


def load_store(root):
    contents = {}
    for module in ("agent/" + m for m in ("todos", "cloud", "timer", "nodes", "secretary", "library",
                                          "sessions", "tickets", "knowledge", "artifacts", "decompose")):
        for key in ("messages.yaml", "execution.yaml", "label-tree.yaml", "tool-labels.yaml", "checklist-templates.yaml"):
            path = root / module / key
            if path.is_file() and path.resolve().is_relative_to(root):
                contents[module, key] = read_doc(path)
    for key in ("tools", "react"):
        path = root / "agent_common" / key / "messages.yaml"
        if path.is_file() and path.resolve().is_relative_to(root):
            contents["agent_common/" + key, "messages.yaml"] = read_doc(path)
    contents["agent_common/tools", "tools.yaml"] = {}
    contents["agent/library", "skills.yaml"] = {}
    return contents


class Ticket:
    ApiError = ApiError
    codec = _codec

    def __init__(self, store, case):
        self.api = self.runtime = self
        self.hooks = SimpleNamespace(point=lambda *args, **kwargs: None)
        self.routes = {}
        self.store = dict(store)
        self.case = deepcopy(case)
        self.steps = []
        self.notes = []
        self.cfg = deepcopy(read_doc(DEFAULT))
        self.cfg["llm"] = dict(base_url=LOCAL, model="⟨model⟩", context_length=case.get("capacity", 8192))
        if case.get("ranking"):
            self.cfg["todos"].update(embedding_model="fixture", embedding_url="http://localhost:11434/api/embed")
        else:
            self.cfg["todos"].pop("embedding_model", None)
        self.cfg["todos"]["label_inquiry"] = True
        self.owner = dict(id="owner", project=case.get("project","project"), kind="pm",
                          role=case.get("role","pm"), ticket="ticket", updated="0", messages=[],
                          meta=dict(todo_owner=True, request=case.get("input", "⟨input⟩")))
        for key in ("tool_access", "before_done"):
            if key in case:
                self.owner["meta"][key] = case[key]
        self.store["agent/logs", SESSION] = self.owner
        self.store["agent/tickets", TICKET] = dict(pm="owner", id="ticket", status="open")
        for module in (tools, react, llm, todos, artifacts, knowledge, sessions, tickets, timer, secretary,
                       cloud, nodes, decompose):
            module.setup(self)
        self.current = {}
        self.cursor = 0

    def register(self, name, fn, *args, **kwargs):
        self.routes[name] = fn

    def cancelled(self, *args):
        return False

    def stream_clear(self, *args):
        pass

    def call(self, name, args, caller=None):
        if name in ("codec.json_encode", "codec.json_decode", "codec.digest"):
            return getattr(_codec, name.split(".")[1])(**args)
        if name == "clock.now":
            return dict(ts=str(self.cursor))
        if name == "config.get":
            value = self.cfg
            for k in args["key"].split("."):
                value = value.get(k, {}) if isinstance(value, dict) else {}
            return dict(value=value)
        if name.startswith("store."):
            key = args["module"], args.get("path")
            if name in ("store.read","store.read_text"):
                value = self.store.get(key, args.get("fallback"))
                return dict(ok=True, exists=key in self.store, value=deepcopy(value))
            if name == "store.write_text":
                self.store[key] = args["text"]
                return dict(ok=True)
            if name == "store.cas":
                if self.store.get(key) != args["expected"]:
                    return dict(ok=False, conflict=True, current=deepcopy(self.store.get(key)))
                self.store[key] = deepcopy(args["value"])
                return dict(ok=True)
            if name == "store.glob":
                return dict(items=[])
        if name == "library.disabled_skills":
            return library.disabled_p(args)
        if name == "projects.workspace":
            return dict(ok=True,mode="empty")
        if name == "host.readiness":
            return dict(ready=not self.current.get("unavailable"))
        if name == "scope.args":
            return scope._route_args(self,args)
        if name == "projects.override_parts":
            return projects.override_parts(args)
        if name.startswith("react.") and name != "react.run":
            return self.routes[name](args)
        if name in ("tools.pick","llm.encode"):
            return self.routes[name](self,args)
        raise Unsupported((name, sorted(args)))

    def apply(self, payload):
        effects = payload["effect"]
        for effect in effects:
            if effect["kind"] != "append_text" or effect["module"] != "agent/todos":
                raise Unsupported(effect["kind"])
            key = effect["module"], effect["path"]
            self.store[key] = self.store.get(key,"") + effect["text"]
        return dict(applied=[dict(ok=True) for _ in effects])

    async def apply_demand(self, args):
        if args["id"] == "position-tools":
            return dict(ok=True, result=self.call("tools.pick",args["input"]))
        if args["id"] == "ticket-note":
            self.notes.append(args["input"]["text"])
            return dict(ok=True,result={})
        raise Unsupported(args["id"])

    def vectors(self, args):
        if args["url"].endswith(("/api/tags","/api/ps")):
            return dict(ok=False)
        if not args["url"].endswith("/api/embed"):
            raise Unsupported("Only embedding fixtures are supported.")
        if self.case.get("vector_error"):
            return dict(ok=False,error="⟨embedding failure⟩")
        strings = json.loads(args["body"])["input"]
        preferred = self.case["ranking"]
        vectors = [[1,0] if any(key in s for key in preferred) else [0,1] for s in strings]
        return dict(ok=True,status=200,text=json.dumps(dict(embeddings=vectors)))

    async def acall(self, name, args, caller=None):
        if name == "llm.chat":
            return self.respond(args)
        if name == "net.request":
            return self.vectors(args)
        if name in ("exec.run","demand_engine.run"):
            self.steps[-1]["fixture"] = name
            observation=deepcopy(self.current.get("receipt",dict(ok=True,result=OBSERVATION)))
            self.steps[-1]["observation"]=observation
            return observation if name=="exec.run" else dict(ok=observation.get("ok",True),result=observation)
        if name == "tools.execute":
            return await self.observe(args)
        if name in ("llm.input_size","react.run","todos.observe"):
            value = self.routes[name](self,args)
            return await value if inspect.isawaitable(value) else value
        raise Unsupported(name)

    async def observe(self, request):
        name, args = request["name"], request["args"]
        self.steps[-1]["dispatch"] = dict(name=name, arguments=deepcopy(args))
        if self.current.get("closed") and name == "ticket_close":
            self.store["agent/tickets", TICKET].update(status="closed",verdict=args.get("verdict"))
        record=self.tools._tools.get(name, {})
        if name in ("context","checklist","tool_labels","project_tool","shell","repo_read") or record.get("demand") or not record:
            result = await tools._route_execute(self, request)
        else:
            self.steps[-1]["fixture"] = "tools.execute"
            result = deepcopy(self.current.get("receipt",dict(ok=True, result=OBSERVATION)))
        self.steps[-1]["observation"] = deepcopy(result)
        return result

    def respond(self, payload):
        journal = self.store["agent/logs",SESSION]
        turn = journal["in_flight"]
        request = llm._encode_call(self, payload, True)
        if not request["ok"]:
            raise Unsupported(request.get("error"))
        alt = llm._encode_call(self, dict(payload,base_url=llm._client.DEEPSEEK,api_key="fixture"), True)
        row = dict(number=turn["practice_id"], kind=turn["input_kind"], request=request["payload"],
                   messages_api=alt.get("payload",alt.get("error")), window=turn.get("window"),
                   stack=[dict(kind="child" if f["path"] else "root", caller=f["caller"], path=f["path"], state=f["state"])
                          for f in journal.get("stack",[])], note=turn.get("note_matches"),
                   note_error=turn.get("note_error"), omitted=turn.get("note_omitted"), offered=turn["offered"])
        self.steps.append(row)
        if self.cursor == len(self.case["steps"]):
            raise Boundary()
        step = self.current = self.case["steps"][self.cursor]
        self.cursor += 1
        if step.get("incoming"):
            journal["messages"].append(dict(kind=step.get("origin","human"),content=step["incoming"]))
        if step.get("response") is not None:
            response = deepcopy(step["response"])
        else:
            calls=[]
            for i,call in enumerate(step.get("calls",[step] if "name" in step else [])):
                fn=dict(name=call["name"],arguments=json.dumps(call.get("args",{}),ensure_ascii=False))
                calls.append(dict(id=f"call_{self.cursor}_{i+1}",type="function",function=fn))
            response=dict(ok=True, content=step.get("text",""),tool_calls=calls or None,
                          finish=step.get("finish","tool_calls" if calls else "stop"))
        row["response"] = deepcopy(response)
        return response

    async def run(self):
        try:
            await _execute.run_ticket(self,PAYLOAD)
        except Boundary:
            pass
        saved=self.store["agent/logs",SESSION]
        for step,turn in zip(self.steps,saved.get("practices",[])):
            step["event"] = {k:turn[k] for k in ("status","error","delivery","return_to","receipt","retry_of","operation","dispatch","lookups","transitions")
                             if k in turn}
        if self.cursor!=len(self.case["steps"]):
            raise ValueError((self.case["title"],self.cursor,saved["meta"],self.notes))
        return dict(title=self.case["title"],group=self.case.get("group","Custom"),turns=self.steps,
                    scenario=self.case, outcome=saved["meta"].get("role_state"),notes=self.notes,
                    delivery=[m["content"] for m in saved["messages"] if m.get("kind")=="delivery"])
