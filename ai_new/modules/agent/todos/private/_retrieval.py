"""Retrieve procedures by lexical evidence. Only approved steps can acquire a tool."""
from collections import Counter
from math import log
import re

from . import _graph as graph


def terms(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    pairs = [run[i:i+2] for run in re.findall(r"[\u3400-\u9fff]+", text) for i in range(len(run)-1)]
    return pairs + [w for w in words if len(w) > 2 and w not in {
        "hive", "source", "its", "was", "has", "that", "this", "but", "the", "and", "with", "from", "when", "how", "for", "can", "what", "does", "are", "into"}]


def ranked(query, documents):
    """BM25 over small mutable collections, with an exact trigger bonus and deterministic ties."""
    tokens = set(terms(query))
    if not tokens or not documents:
        return []
    bags = [Counter(terms(text)) for _, text, _ in documents]
    freq = Counter(t for bag in bags for t in bag)
    mean = max(1, sum(sum(b.values()) for b in bags) / len(bags))
    hits = []
    for (key, _, triggers), bag in zip(documents, bags):
        overlap = sorted(tokens.intersection(bag))
        matches = [phrase for phrase in triggers if re.search(
            r"(?<![a-z0-9_])" + re.escape(phrase.lower()) + r"(?![a-z0-9_])", query.lower())]
        score = 0.0
        for term in overlap:
            idf = log(1 + (len(bags) - freq[term] + .5) / (freq[term] + .5))
            score += idf * bag[term] * 2.2 / (bag[term] + 1.2 * (.25 + .75 * sum(bag.values()) / mean))
        if matches or overlap:
            hits.append(dict(id=key, score=round(score + 4 * bool(matches), 4),
                             terms=overlap, triggers=matches))
    return sorted(hits, key=lambda h: (-h["score"], h["id"]))


def retrieve(query, library, records, allowed, series=None, target=None):
    docs = [(s["id"], " ".join([s["description"], *s["triggers"]]), s["triggers"])
            for s in library["skills"] if s["id"] in allowed]
    candidates = [h for h in ranked(query, docs) if h["triggers"] or len(h["terms"]) >= 3]
    if not candidates:
        return None
    skill = next(s for s in library["skills"] if s["id"] == candidates[0]["id"])
    active = {q["id"]: q for q in records if q.get("status", "active") == "active"
              and (not q.get("target_file") or q["target_file"] == target)}
    missing = set(skill["questions"]) - {q["id"] for q in records}
    if missing:
        raise graph.Gap("Restore the declared questions: " + ", ".join(sorted(missing)))
    skill = dict(skill, questions=[key for key in skill["questions"] if key in active])
    docs = [(q["id"], " ".join([q["ask"], q["raised_while"]]), [])
            for q in active.values() if skill["id"] in q.get("applies_to", [])]
    related = [h for h in ranked(query, docs) if h["id"] not in skill["questions"]]
    if target:
        seen = set(skill["questions"]) | {h["id"] for h in related}
        related.extend(dict(id=key, terms=[], triggers=[target], score=0)
                       for key, _, _ in docs if key not in seen and active[key].get("target_file") == target)
    if series is None:
        related = related[:library["question_limit"]]
    return dict(skill=skill, candidates=candidates, related=related, version=library["version"])


def select_series(query, profile, policy, records, skill=None):
    def matches(triggers):
        text = query.lower().replace("_", " ").replace("-", " ")
        return any(re.search(r"(?<![a-z0-9])" + re.escape(word.lower().replace("-", " ")) +
                             r"(?![a-z0-9])", text) for word in triggers)

    domains = set(profile["domains"])
    domains.update(k for k, words in policy.get("inquiry_domains", {}).items() if matches(words))
    requested = list(profile["requested"])
    selectors = set(domains)
    if skill:
        selectors.add(skill["id"])
        requested.extend(skill["questions"])
    if "bootstrap" in policy:
        selectors.add("bootstrap")
        requested.extend(policy["bootstrap"]["questions"])
    if "frontend" in domains:
        selectors.add("buttons")
    if "ppt" in domains:
        selectors.update(("presentations", "plan-presentation"))
    if "governance" in domains:
        selectors.add("quality")
    if "backend" in domains:
        selectors.add("business")
    for key, topic in policy.get("inquiry_topics", {}).items():
        if matches(topic["triggers"]):
            selectors.add(key)
            requested.extend(topic["questions"])
    active = [q for q in records if q.get("status", "active") == "active"]
    requested.extend(q["id"] for q in active if not q.get("origin_ticket") and
                     not q.get("target_file") and selectors.intersection(q.get("applies_to", [])))
    wanted = {ref for q in active if q["id"] in requested for ref in q.get("refs", [])}
    entries = profile["records"]
    for item in entries:
        if domains.intersection(item.get("domains", [])):
            wanted.add(item["id"])
            wanted.update(item.get("refs", []))
        elif item.get("selectors") and (profile.get("full_review") or "all" in item["selectors"]):
            wanted.add(item["id"])
    for item in reversed(entries):
        if item["id"] in wanted and item.get("when"):
            wanted.add(item["when"][0])
    return dict(domains=sorted(domains), requested=list(dict.fromkeys(requested)), sections=len(profile.get("sections", [])),
                records=[q for q in entries if q["id"] in wanted])


def expand_series(nodes, hit, bank, series):
    extra = series["records"]
    additions = graph.questions(extra)
    if additions.keys() & bank.keys():
        raise graph.Gap("Use distinct question IDs for the project interview")
    lookup = dict(bank)
    lookup.update({q["id"]: q for q in extra if q["id"] in additions})
    existing = [n["question"]["id"] for n in nodes if n.get("question")]
    requested = hit["skill"]["questions"] + [r["id"] for r in hit["related"]] + series["requested"]
    ids = list(dict.fromkeys(requested + list(additions)))
    ids = [key for key in ids if key not in existing]
    prefix = "todo/skill/" + hit["skill"]["id"]
    decision = nodes.pop()
    if ids:
        nodes.extend(graph.clarify(prefix, ids, lookup, decision["after"]))
    seen = set()
    for node in nodes:
        if not node.get("question"):
            continue
        item = node["question"]
        if item.get("when") and item["when"][0] not in seen:
            raise graph.Gap("Restore the earlier condition for " + item["id"])
        seen.add(item["id"])
    hit["series"] = dict(domains=series["domains"], ids=existing + ids)
    level = [n["id"] for n in nodes if n.get("question")]
    if not level:
        raise graph.Gap("Select at least one initial question.")
    for ordinal in range(series.get("sections", 0)):
        key = f"{prefix}/section/{ordinal}"
        nodes.append(graph.node(key, "section", "Read source section " + str(ordinal + 1), [], ordinal=ordinal))
        level.append(key)
    depth = 0
    while True:
        parents = []
        for offset in range(0, len(level), 8):
            key = f"{prefix}/brief/{depth}/{offset // 8}"
            children = level[offset:offset + 8]
            nodes.append(graph.node(key, "brief", "Carry findings and open questions into the decision",
                                    children, members=children))
            parents.append(key)
        if len(parents) == 1:
            break
        depth += 1
        level = parents
    decision["after"] = parents
    hit["series"]["brief"] = parents[0]
    nodes.append(decision)


def ordinary_series(rec, policy, bank, profile):
    nodes, meta = rec["todos"], rec["meta"]
    series = select_series(meta["request"], profile, policy, policy["records"])
    hit = dict(skill=dict(id="inquiry", questions=[]), related=[])
    tail = []
    if "bootstrap" in policy:
        pos = next(i for i, n in enumerate(nodes) if n.get("action") == "understand")
        tail = nodes[pos + 1:]
        del nodes[pos + 1:]
    expand_series(nodes, hit, bank, series)
    nodes.extend(tail)
    meta["interview"] = hit["series"]


def add_questions(nodes, hit, bank):
    skill = hit["skill"]
    prefix = "todo/skill/" + skill["id"]
    ids = list(dict.fromkeys(skill["questions"] + [h["id"] for h in hit["related"]]))
    decision = nodes.pop()
    nodes.extend(graph.clarify(prefix, ids, bank, decision["after"]))
    decision["after"] = [nodes[-1]["id"]]
    nodes.append(decision)


def compile_steps(hit, sizes, tools):
    skill = hit["skill"]
    prefix = "todo/skill/" + skill["id"]
    nodes = []
    previous = ["todo/decide"]
    groups = {}
    for step in skill["steps"]:
        sid, tool = step["id"], step["tool"]
        if not re.fullmatch("[a-z][a-z0-9_-]*", sid) or sid in groups or tool not in tools:
            raise graph.Gap("Check the skill step ID and authorized tool " + sid)
        source = step.get("each") or step.get("from")
        if source and source not in groups:
            raise graph.Gap("Reference an earlier skill step: " + source)
        count = sizes.get(source, 1) if step.get("each") else 1
        if not isinstance(count, int) or count < 1:
            raise graph.Gap("Supply at least one source unit")
        if tool == "source_pack":
            sizes[sid] = sizes.get(step["source"], 0)
        else:
            sizes[sid] = count
        keys = []
        for i in range(count):
            key = prefix + "/" + sid + ("/" + str(i + 1) if step.get("each") else "")
            keys.append(key)
            n = graph.node(key, "skill", step.get("instruction") or tool, previous,
                           step=sid, tool=tool, ordinal=i)
            nodes.append(n)
        groups[sid] = keys
        previous = keys
    if not groups:
        raise graph.Gap("A skill needs an executable step")
    return nodes


def topics(query, policy):
    entries = policy["topics"]
    docs = [(k, " ".join(row["triggers"]), row["triggers"]) for k, row in entries.items()]
    matches = [h for h in ranked(query, docs) if h["triggers"]]
    ids = [q for hit in matches for q in entries[hit["id"]]["questions"]]
    return dict(matches=matches, questions=list(dict.fromkeys(ids)))


def procedure(task, mode, policy):
    procedures = policy["procedures"]
    eligible = {k: p for k, p in procedures.items() if p["mode"] == mode}
    docs = [(k, " ".join(p["triggers"]), p["triggers"]) for k, p in eligible.items() if p.get("triggers")]
    hits = ranked(task, docs)
    key = hits[0]["id"] if hits else next((k for k, p in eligible.items() if not p.get("triggers")), None)
    if not key:
        raise graph.Gap("No approved procedure for " + mode)
    related = topics(task, policy)
    ids = list(dict.fromkeys(eligible[key]["questions"] + related["questions"]))
    return dict(eligible[key], id=key, matches=hits, topics=related["matches"], questions=ids)

def installed(policy, records, approved, disabled):
    for name in approved:
        item = records.get(name) or {}
        procedure = item.get("procedure") or {}
        if (name in disabled or item.get("status") != "enabled" or not procedure.get("states")
                or not item.get("triggers")):
            continue
        policy["procedures"]["skill/" + name] = dict(
            procedure, mode="workflow", triggers=item["triggers"], skill=name,
            tools=item.get("tools") or [], questions=policy["procedures"]["change"]["questions"])
