---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. A breadth-first search by callee name reduced 76 whole-file candidates to 14, including ten real gaps. Recorded two blind spots. A single-file index misses calls across files, and literal scans miss keys supplied by constant tuples."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 02 Limit review to reachable function bodies

## When to use it

When checking whether requirements or module contracts cover the code, look for counterexamples along the path under review. Too many unrelated matches discourage reviewers from examining any of them.

## What goes wrong

One module's `__init__.py` and `private/` can hold a dozen unrelated features. For a “save configuration” requirement, a whole-file scan found **76 candidate keys**. Roughly half came from unrelated object storage and WebDAV functions. Following calls from the entry point reduced this to **14 candidates**, ten of them real gaps.

## Prompt

```
Examine only the code along this path. Keep the rest of the file out of scope.

1. Find the module directory from the first business call declared in the requirement, such as module.func.
   Skip primitives such as store, clock and runtime. They supply capabilities to other modules.
2. Starting at func or _route_func, follow callee names breadth first for three levels to find reachable functions.
3. Extract only input keys, response keys, error codes, path literals and registered route names from these functions.
4. Report file:line for each symbol so a reviewer can check it.
```

The three-level limit belongs to this example. The current [scope helper](../../tools/demand/code_scope.py) collects `call` and `send` from the `do` tree, resolves handlers and follows recognized calls within the module until the queue is empty. Check module boundaries in the [architecture contract](../ARCHITECTURE.md).

## Acceptance checks

- In the original review, the target was 10–40 candidates per requirement. More than 60 usually meant the scope was too broad. Fewer than five suggested missed code.
- Check 20 candidates manually. At least 50% should be real gaps. Below that, revisit the noise level.

## What happened

We first blamed untidy code for poor precision. The file `private/_pure.py` contained configuration validation, an object storage client and path guards. A whole-file search mixed all three.

The first narrower scan missed routes in the facade calling validators in `private/`. Build the function index across the module directory.

A scan limited to literal keys at the point of access still misses loops such as `for key in ("a","b","c")`. All three misses among 18 known gaps had this form. Use the scanner as an index. It cannot certify complete coverage.
