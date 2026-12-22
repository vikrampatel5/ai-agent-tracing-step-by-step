import subprocess
import sys
from pathlib import Path

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from tracekit import (
    MaskingExporter, find_private, get_tracer, mask, render_timeline,
    setup_tracing, slowest, token_total, traced_tool,
)
from tracekit.order_agent import OrderAgent, stale_check_delivery

ROOT = Path(__file__).resolve().parents[1]


def run_agent(exporter=None, **kwargs):
    exporter = exporter or InMemorySpanExporter()
    provider = setup_tracing(exporter, batch=False)
    answer = OrderAgent(get_tracer(provider), **kwargs).run("Where is my order A-1042?")
    return answer, exporter


@pytest.fixture
def spans():
    _, exporter = run_agent()
    return {s.name: s for s in exporter.get_finished_spans()}, exporter.get_finished_spans()


def test_agent_gives_wrong_answer_without_error():
    answer, _ = run_agent()
    assert answer == "Your order arrives today."


def test_one_trace_with_one_parent(spans):
    _, all_spans = spans
    parents = [s for s in all_spans if s.parent is None]
    assert len(parents) == 1 and parents[0].name == "invoke_agent order_agent"
    assert len({s.context.trace_id for s in all_spans}) == 1


def test_model_spans_follow_conventions(spans):
    _, all_spans = spans
    chats = [s for s in all_spans if s.name == "chat example-model"]
    assert len(chats) == 2
    for s in chats:
        assert s.kind == SpanKind.CLIENT
        assert s.attributes["gen_ai.operation.name"] == "chat"
        assert s.attributes["gen_ai.provider.name"] == "example-provider"
        assert s.attributes["gen_ai.usage.input_tokens"] > 0


def test_tool_span_records_failure(spans):
    by_name, _ = spans
    tool = by_name["execute_tool check_delivery"]
    assert tool.attributes["gen_ai.tool.name"] == "check_delivery"
    assert tool.attributes["error.type"] == "TimeoutError"
    assert tool.status.status_code == StatusCode.ERROR
    assert [e.name for e in tool.events] == ["exception"]  # recorded once, not twice


def test_successful_tool_has_no_error(spans):
    by_name, _ = spans
    assert by_name["execute_tool get_order"].status.status_code == StatusCode.UNSET


def test_content_not_captured_by_default(spans):
    _, all_spans = spans
    for s in all_spans:
        assert "gen_ai.tool.call.arguments" not in s.attributes
        assert "gen_ai.tool.call.result" not in s.attributes


def test_content_captured_only_on_opt_in():
    _, exporter = run_agent(capture_content=True)
    tool = next(s for s in exporter.get_finished_spans() if s.name == "execute_tool get_order")
    assert "A-1042" in tool.attributes["gen_ai.tool.call.arguments"]


def test_timeline_marks_failed_step(spans):
    _, all_spans = spans
    lines = render_timeline(all_spans).splitlines()
    red = [l for l in lines if "X" in l.split("|")[1]]
    assert len(red) == 1 and "check_delivery" in red[0]
    assert slowest(all_spans).name == "execute_tool check_delivery"


def test_tokens_counted_on_chat_spans_only(spans):
    _, all_spans = spans
    tin, tout = token_total(all_spans)
    chats = [s for s in all_spans if s.attributes.get("gen_ai.operation.name") == "chat"]
    assert tin == sum(s.attributes["gen_ai.usage.input_tokens"] for s in chats)
    assert tout == 18


def test_stale_data_shows_no_red_bar():
    answer, exporter = run_agent(delivery_tool=stale_check_delivery)
    assert "out for delivery" in answer
    assert all(s.status.status_code != StatusCode.ERROR for s in exporter.get_finished_spans())


def test_error_message_leaks_even_with_content_off(spans):
    _, all_spans = spans
    leaks = find_private(all_spans)
    assert any("exception.message" in l and "priya@example.com" in l for l in leaks)
    assert any(l.endswith("status: no reply for priya@example.com") for l in leaks)


def test_masking_exporter_removes_private_data():
    inner = InMemorySpanExporter()
    run_agent(MaskingExporter(inner))
    out = inner.get_finished_spans()
    assert find_private(out) == []
    tool = next(s for s in out if s.name == "execute_tool check_delivery")
    assert tool.events[0].attributes["exception.message"] == "no reply for [email]"


def test_mask_handles_email_and_phone():
    assert mask("call +91 98765 43210 or mail a.b@shop.in") == "call [phone] or mail [email]"


def test_traced_tool_reraises():
    exporter = InMemorySpanExporter()
    tracer = get_tracer(setup_tracing(exporter, batch=False))

    def boom():
        raise ValueError("bad")

    with pytest.raises(ValueError):
        traced_tool(tracer, "boom", boom)
    assert exporter.get_finished_spans()[0].attributes["error.type"] == "ValueError"


def test_demo_runs():
    out = subprocess.run([sys.executable, "demo.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert "Your order arrives today." in out
    assert "private data left in trace: 0" in out
