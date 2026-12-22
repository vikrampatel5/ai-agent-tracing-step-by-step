"""Step 4: wrap each tool call.

Each tool call gets a child span: "execute_tool {tool name}", kind INTERNAL,
with gen_ai.tool.name. If the tool fails, save error.type and let the span end
with that error, then re-raise so your code decides what to do.

Tool arguments and results are Opt-In in the conventions because they can hold
private data, so they are only recorded when capture_content=True.
"""
import json
from typing import Any, Callable

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode


def traced_tool(
    tracer: trace.Tracer,
    name: str,
    fn: Callable[..., Any],
    capture_content: bool = False,
    **kwargs: Any,
) -> Any:
    """Run a tool inside an "execute_tool {name}" span."""
    with tracer.start_as_current_span(
        f"execute_tool {name}",
        kind=SpanKind.INTERNAL,
        attributes={"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name},
        record_exception=False,      # we record it ourselves, once, below
        set_status_on_exception=False,
    ) as span:
        if capture_content:
            span.set_attribute("gen_ai.tool.call.arguments", json.dumps(kwargs))
        try:
            result = fn(**kwargs)
        except Exception as exc:
            span.set_attribute("error.type", type(exc).__name__)
            span.record_exception(exc)                 # adds an "exception" event with its message
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            raise
        if capture_content:
            span.set_attribute("gen_ai.tool.call.result", json.dumps(result))
        return result
