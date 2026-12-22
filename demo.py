"""Offline demo: the reel's story, start to finish. Run: python demo.py

Uses a fake model and fake tools, so it needs no API key and no network.
Spans go to an in-memory exporter so we can print them nicely.
"""
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from tracekit import (
    MaskingExporter, find_private, get_tracer, render_timeline,
    setup_tracing, slowest, token_total,
)
from tracekit.order_agent import OrderAgent, stale_check_delivery

QUESTION = "Where is my order A-1042?"


def run(exporter, **agent_kwargs):
    provider = setup_tracing(exporter, batch=False)
    agent = OrderAgent(get_tracer(provider), **agent_kwargs)
    answer = agent.run(QUESTION)
    provider.shutdown()
    return answer


print("=== The problem: wrong answer, no error")
plain = InMemorySpanExporter()
answer = run(plain)
print(f"customer: {QUESTION}")
print(f"agent:    {answer}")
print("errors shown to the customer: none. So which step broke?")

spans = plain.get_finished_spans()

print("\n=== Step 1: set up the tracer")
print("TracerProvider + SimpleSpanProcessor + an exporter (console in real life, in-memory here)")
print(f"spans captured for one question: {len(spans)}")

print("\n=== Step 2: wrap the whole run")
parent = next(s for s in spans if s.parent is None)
print(f"parent span: {parent.name}")
print(f"children share its trace id: {all(s.context.trace_id == parent.context.trace_id for s in spans)}")

print("\n=== Step 3: wrap each model call")
for s in spans:
    if s.attributes.get("gen_ai.operation.name") == "chat":
        a = s.attributes
        print(f"{s.name}: model={a['gen_ai.request.model']} "
              f"in={a['gen_ai.usage.input_tokens']} out={a['gen_ai.usage.output_tokens']}")

print("\n=== Step 4: wrap each tool call")
for s in spans:
    if s.attributes.get("gen_ai.operation.name") == "execute_tool":
        print(f"{s.name}: status={s.status.status_code.name} error.type={s.attributes.get('error.type', '-')}")
print("(UNSET is the default and means no error)")

print("\n=== Step 5: read the timeline")
print(render_timeline(spans))
slow = slowest(spans)
tin, tout = token_total(spans)
print(f"\nbroke:   execute_tool check_delivery ({parent.name} still returned an answer)")
print(f"slowest: {slow.name} ({(slow.end_time - slow.start_time) / 1e6:.0f} ms)")
print(f"tokens:  {tin} in, {tout} out (counted on chat spans only)")

print("\n=== Honest limit: a tool that succeeds with old data")
stale = InMemorySpanExporter()
answer = run(stale, delivery_tool=stale_check_delivery)
red = [s.name for s in stale.get_finished_spans() if s.status.status_code.name == "ERROR"]
print(f"agent: {answer}")
print(f"red bars: {red or 'none'} -> tracing cannot see stale data; add your own checks on results")

print("\n=== The silent killer: private data in the trace")
print("content capture is OFF, yet:")
for hit in find_private(spans):
    print(f"  LEAK  {hit}")

print("\nfix: mask before the trace leaves your process")
masked = InMemorySpanExporter()
run(MaskingExporter(masked))
tool = next(s for s in masked.get_finished_spans() if s.name == "execute_tool check_delivery")
print(f"  exception.message now: {tool.events[0].attributes['exception.message']}")
print(f"  private data left in trace: {len(find_private(masked.get_finished_spans()))}")

print("\n=== Recap")
print("set up the tracer -> wrap the run -> wrap model calls -> wrap tool calls -> read the timeline")
print("and keep private data out: check your tool's default, then mask, in error messages too")
