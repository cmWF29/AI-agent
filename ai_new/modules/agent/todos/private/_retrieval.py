"""Retrieve procedures by lexical evidence. Only approved steps can acquire a tool."""
from collections import Counter
from math import log
import re

from . import _graph as graph


def terms(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if len(w) > 2 and w not in {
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
            r"\b" + re.escape(phrase.lower()) + r"\b", query.lower())]
        score = 0.0
        for term in overlap:
            idf = log(1 + (len(bags) - freq[term] + .5) / (freq[term] + .5))
            score += idf * bag[term] * 2.2 / (bag[term] + 1.2 * (.25 + .75 * sum(bag.values()) / mean))
        if matches or overlap:
            hits.append(dict(id=key, score=round(score + 4 * bool(matches), 4),
                             terms=overlap, triggers=matches))
    return sorted(hits, key=lambda h: (-h["score"], h["id"]))


def retrieve(query, library, records, allowed):
    docs = [(s["id"], " ".join([s["description"], *s["triggers"]]), s["triggers"])
            for s in library["skills"] if s["id"] in allowed]
    candidates = [h for h in ranked(query, docs) if h["triggers"] or len(h["terms"]) >= 3]
    if not candidates:
        return None
    skill = next(s for s in library["skills"] if s["id"] == candidates[0]["id"])
    docs = [(q["id"], " ".join([q["ask"], q["raised_while"]]), [])
            for q in records if skill["id"] in q.get("applies_to", []) and q.get("status", "active") == "active"]
    related = [h for h in ranked(query, docs) if h["id"] not in skill["questions"]][:library["question_limit"]]
    return dict(skill=skill, candidates=candidates, related=related, version=library["version"])


def add_questions(nodes, hit, bank):
    skill = hit["skill"]
    prefix = "pm/skill/" + skill["id"]
    ids = list(dict.fromkeys(skill["questions"] + [h["id"] for h in hit["related"]]))
    decision = nodes.pop()
    nodes.extend(graph.clarify(prefix, "pm", ids, bank, decision["after"]))
    decision["after"] = [nodes[-1]["id"]]
    nodes.append(decision)


def compile_steps(hit, sizes, tools):
    skill = hit["skill"]
    prefix = "pm/skill/" + skill["id"]
    nodes = []
    previous = ["pm/decide"]
    groups = {}
    for step in skill["steps"]:
        sid, tool = step["id"], step["tool"]
        if not re.fullmatch("[a-z][a-z0-9_-]*", sid) or sid in groups or tool not in tools:
            raise graph.Gap("Check the skill step ID and authorized tool " + sid)
        source = step.get("each") or step.get("from")
        if source and source not in groups:
            raise graph.Gap("Reference an earlier skill step: " + source)
        count = sizes.get(source, 1) if step.get("each") else 1
        if not isinstance(count, int) or not 1 <= count <= 64:
            raise graph.Gap("Supply between 1 and 64 source units")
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
