"""Step 5: read the timeline.

A tiny text "trace viewer": one row per span, indented under its parent, with a
bar showing when it ran and how long it took. Failed spans are marked with X.
In a real setup you would open the same trace in Jaeger, Grafana Tempo, Phoenix,
Langfuse or any other OpenTelemetry-compatible viewer.
"""
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.trace import StatusCode

WIDTH = 26


def _depth(span: ReadableSpan, by_id: dict[int, ReadableSpan]) -> int:
    depth, parent = 0, span.parent
    while parent is not None and parent.span_id in by_id:
        depth += 1
        parent = by_id[parent.span_id].parent
    return depth


def failed(span: ReadableSpan) -> bool:
    return span.status.status_code == StatusCode.ERROR


def render_timeline(spans: list[ReadableSpan]) -> str:
    """Draw the spans of one trace as an indented bar chart."""
    if not spans:
        return "(no spans)"
    by_id = {s.context.span_id: s for s in spans}
    spans = sorted(spans, key=lambda s: (s.start_time, _depth(s, by_id)))
    t0 = min(s.start_time for s in spans)
    total = max(s.end_time for s in spans) - t0 or 1
    rows = []
    for s in spans:
        a = round((s.start_time - t0) / total * WIDTH)
        b = max(a + 1, round((s.end_time - t0) / total * WIDTH))
        mark = "X" if failed(s) else "#"
        bar = " " * a + mark * (b - a) + " " * (WIDTH - b)
        name = "  " * _depth(s, by_id) + s.name
        ms = (s.end_time - s.start_time) / 1e6
        note = f"  {s.attributes.get('error.type')}" if failed(s) else ""
        rows.append(f"{name:<32}|{bar}|{ms:7.1f} ms{note}")
    return "\n".join(rows)


def slowest(spans: list[ReadableSpan]) -> ReadableSpan:
    """The longest child step (the parent run is always longest, so skip it)."""
    children = [s for s in spans if s.parent is not None] or spans
    return max(children, key=lambda s: s.end_time - s.start_time)


def token_total(spans: list[ReadableSpan]) -> tuple[int, int]:
    """Input and output tokens, counted on model-call ("chat") spans ONLY.

    Agent spans can report the same tokens again, so adding every span
    would double count.
    """
    chats = [s for s in spans if s.attributes.get("gen_ai.operation.name") == "chat"]
    return (
        sum(s.attributes.get("gen_ai.usage.input_tokens", 0) for s in chats),
        sum(s.attributes.get("gen_ai.usage.output_tokens", 0) for s in chats),
    )
