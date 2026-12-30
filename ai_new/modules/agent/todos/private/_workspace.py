"""Make an archived result available to exec in its own private workspace."""

from hive_policy import workspace_excerpt_path as excerpt_path

from . import _contract as contract
from . import _graph as graph


def write_excerpt(ctx, session, digest, text):
    """Resolve the archive lazily, only for a missing file."""
    path = excerpt_path(digest)
    if not path or not session.get("project") or not session.get("ticket"):
        raise graph.Gap(contract.text("recall", "overflow_unavailable"))
    request = dict(project=session["project"], ticket=session["ticket"], digest=digest)
    try:
        result = ctx.api.call("store.workspace_excerpt", request, caller=None)
        if result.get("state") == "missing":
            result = ctx.api.call("store.workspace_excerpt", dict(request, text=text()), caller=None)
        if result.get("state") == "ready" and result.get("path") == path:
            return path
    except graph.Gap:
        raise
    except (OSError, ValueError, KeyError, ctx.ApiError) as exc:
        raise graph.Gap(contract.text("recall", "overflow_unavailable")) from exc
    raise graph.Gap(contract.text("recall", "overflow_unavailable"))
