"""Project-scoped learning host. Only the isolated runtime evaluates generated code."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory(root):
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
    return {s: root / s for s in names if s.endswith(".md") and not s.startswith(".")
            and (root / s).resolve().is_relative_to(root) and (root / s).is_file()}


def observe(root, job):
    files = inventory(root)
    if job["action"] == "survey":
        return dict(paths=sorted(files, key=lambda s: (s.count("/"), s))[:100],
                    total=len(files), scope="Tracked project Markdown, first 100 paths by depth")
    name = job["task"]
    if name not in files:
        raise ValueError("Choose one exact listed project path.")
    data = files[name].read_bytes()
    text = data.decode("utf-8-sig")
    start = job.get("start", 1)
    lines = text.splitlines()
    if not isinstance(start, int) or not 1 <= start <= len(lines):
        raise ValueError("Start at a valid line in this file.")
    chosen = []
    size = 0
    for line in lines[start-1:]:
        if size + len(line) > 5500:
            break
        chosen.append(line)
        size += len(line)+1
    if not chosen:
        raise ValueError("First line exceeds the observation budget.")
    end = start + len(chosen) - 1
    return dict(path=name, sha256=digest(data), text="\n".join(chosen), start=start,
                end=end, total=len(lines), truncated=end < len(lines))


def describe(data):
    receipt = dict(bytes=len(data), sha256=digest(data))
    if not zipfile.is_zipfile(io.BytesIO(data)):
        receipt["preview"] = data[:220].decode(errors="replace")
        return receipt
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries = z.infolist()
        if len(entries) > 5000 or sum(i.file_size for i in entries) > 64000000 or z.testzip():
            raise ValueError("Archive invalid or too large for verification.")
        groups = {}
        for item in entries:
            group = re.sub(r"\d+", "#", item.filename)
            groups[group] = groups.get(group, 0) + 1
        receipt.update(entries=len(entries), groups=dict(list(groups.items())[:32]), crc="ok")
    return receipt


def run_process(argv, folder, env, content="", timeout=35):
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.run(argv, cwd=folder, env=env, input=content.encode(), stdout=out,
                           stderr=err, timeout=timeout)
        if p.returncode:
            err.seek(0)
            raise ValueError(err.read(2400).decode(errors="replace")[:1250] or "Runtime rejected tool.")
        if out.tell() > 16000000:
            raise ValueError("Tool output exceeds budget.")
        out.seek(0)
        return out.read()


def evaluate(args, job, folder):
    package = job["package"]
    if package != "NONE" and not re.fullmatch(r"(?:@[a-z0-9-]+/)?[a-z0-9][a-z0-9_.-]{0,75}", package):
        raise ValueError("Use a single public npm library name or NONE.")
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "TEMP", "TMP", "PATH") if key in os.environ}
    env.update(DENO_DIR=str(args.home / "cache"), DENO_NO_UPDATE_CHECK="1", NO_COLOR="1")
    flags = ["--no-config", "--node-modules-dir=none", "--no-remote", "--no-lock"]
    imports = "const lib = null;"
    if package != "NONE":
        spec = "npm:" + package
        run_process([args.deno, "cache", *flags, spec], folder, env, timeout=105)
        imports = 'import * as pkg from ' + json.dumps(spec) + '; const lib = pkg.default ?? pkg;'
    runner = folder / "runner.mjs"
    runner.write_text(imports + """
const input = await new Response(Deno.stdin.readable).json();
const AsyncFunction = (async function(){}).constructor;
const fn = new AsyncFunction("data","lib",input.source);
const output = await fn(input.data,lib);
const bytes = output instanceof Blob ? new Uint8Array(await output.arrayBuffer()) :
  output instanceof ArrayBuffer ? new Uint8Array(output) :
  typeof output === "string" ? new TextEncoder().encode(output) : output;
if (!(bytes instanceof Uint8Array) || !bytes.length || bytes.length > 10000000)
  throw Error("Return nonempty bytes, Blob or a text string.");
const stream = Deno.stdout.writable.getWriter();
await stream.write(bytes);
""", encoding="utf8")
    return run_process([args.deno, "run", *flags, "--cached-only", "--no-prompt",
                        "--v8-flags=--max-old-space-size=192", str(runner)], folder, env,
                       json.dumps(dict(source=job["source"], data=job["data"])), timeout=20)


def examples(markdown):
    fence = ""
    body = []
    for line in markdown.splitlines():
        if not fence:
            match = re.match(r"^ {0,3}(\x60{3,}|~{3,})(.*)$", line)
            if match:
                fence = match[1]
                language = match[2].strip().lower().split(" ")[0]
                body = []
        elif re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), line.strip()):
            block = "\n".join(body).strip()
            if language in ("", "js", "ts", "javascript", "typescript", "jsx", "tsx", "mjs", "node"):
                if re.search(r"\bnew\s|\bimport\s+|\w+\.\w+\(", block):
                    yield block[:1250]
            fence = ""
        else:
            body.append(line)


def examine(args, job):
    probe = """
const shape = obj => obj ? Object.getOwnPropertyNames(obj).slice(0,80) : [];
return JSON.stringify({type:typeof lib, name:lib?.name, keys:shape(lib),
  instance_methods:shape(lib?.prototype)});
"""
    with tempfile.TemporaryDirectory(dir=args.home) as temp:
        raw = evaluate(args, dict(job, data=[], source=probe), Path(temp))
    info = json.loads(raw)
    if job["package"] == "NONE":
        return info
    root = args.home / "cache/npm/registry.npmjs.org" / job["package"]
    hints = []
    for f in sorted(root.glob("*/**/*.d.ts"))[:50]:
        if f.stat().st_size > 1500000:
            continue
        lines = f.read_text(encoding="utf8", errors="replace").splitlines()
        for i, line in enumerate(lines):
            if re.search(r"arraybuffer|uint8array|nodebuffer|\bblob\b|buffer\b|^\s*(write|export|encode|serialize)\s*\(", line, re.I):
                hints.append("\n".join(lines[max(0, i-1):i+2])[:300])
            if len(hints) >= 14:
                break
        if len(hints) >= 14:
            break
    info["in_memory_output_declarations"] = hints
    samples = []
    for doc in sorted(root.glob("*/README*"))[:2]:
        if not doc.is_file() or doc.stat().st_size > 1000000:
            continue
        markdown = doc.read_text(encoding="utf8", errors="replace")
        samples.extend(examples(markdown))
    info["usage_examples"] = samples[:3]
    return info


def produce(args, job):
    name = job["filename"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}\.[A-Za-z0-9]{1,12}", name):
        raise ValueError("Use a plain filename with one extension.")
    if name.split(".")[-1].lower() in {"exe", "com", "scr", "cmd", "bat", "msi", "ps1",
                                       "vbs", "js", "lnk", "hta", "url", "dll"}:
        raise ValueError("Choose a non-executable data file.")
    fingerprint = job["input_sha256"]
    if not re.fullmatch("[0-9a-f]{64}", fingerprint):
        raise ValueError("Invalid request digest.")
    folder = args.home / "tools" / fingerprint
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "function.js.txt").write_text(job["source"], encoding="utf8")
    source = job["source"].strip()
    if re.fullmatch(r"(?:async\s+)?function\s+\w+\s*\([^)]*\)\s*\{.*\}\s*;?", source, re.S):
        source = "return await (" + source.rstrip(";") + ")(data, lib);"
    with tempfile.TemporaryDirectory(dir=args.home) as temp:
        result = evaluate(args, dict(job, source=source), Path(temp))
    if not result or len(result) > 10000000:
        raise ValueError("Empty or oversized output.")
    receipt = describe(result)
    target = folder / "output" / name
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(result)
    receipt.update(path=str(target), package=job["package"], tool=job["name"], candidate=fingerprint,
                   source_sha256=digest(job["source"].encode()), status="candidate")
    (folder / "receipt.json").write_text(json.dumps(receipt), encoding="utf8")
    return receipt


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--home", type=Path, required=True)
    p.add_argument("--deno", type=Path, required=True)
    args = p.parse_args()
    job = json.load(sys.stdin)
    try:
        if job["action"] in ("read", "survey"):
            result = observe(args.repo.resolve(), job)
        elif job["action"] == "library":
            result = examine(args, job)
        elif job["action"] == "build":
            result = produce(args, job)
        else:
            raise ValueError("Unknown host operation.")
        print(json.dumps(dict(ok=True, input_sha256=job["input_sha256"], result=result)))
    except Exception as exc:
        print(json.dumps(dict(ok=False, error=str(exc)[:1400], input_sha256=job["input_sha256"])))


if __name__ == "__main__":
    main()
