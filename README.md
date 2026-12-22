# Add tracing to your AI agent, step by step

Your AI agent just gave a customer the wrong answer. No error. Nothing crashed. **So which step broke?**

This repo is the companion to the TheVectorForge reel. It adds OpenTelemetry tracing to a small order-support agent in five steps, then shows the silent killer: **private customer data leaking into your traces, even through error messages.**

> Think of it like a parcel. You order shoes online and you track them: packed, sorted, on the way, delivered.
> The whole journey is a **trace**. One stop on it is a **span**.

## Run it

```bash
git clone https://github.com/vikrampatel5/ai-agent-tracing-step-by-step.git
cd ai-agent-tracing-step-by-step
pip install opentelemetry-api opentelemetry-sdk pytest
python demo.py                     # the whole story, offline, no API key
python -m pytest -q                # 15 tests
python examples/console_trace.py   # step 1 for real: spans printed as JSON
```

What `python demo.py` prints (durations change from run to run):

```text
=== The problem: wrong answer, no error
customer: Where is my order A-1042?
agent:    Your order arrives today.
errors shown to the customer: none. So which step broke?

=== Step 5: read the timeline
invoke_agent order_agent        |##########################|  512.2 ms
  chat example-model            |####                      |   80.2 ms
  execute_tool get_order        |    ###                   |   50.2 ms
  execute_tool check_delivery   |       XXXXXXXXXXXXXXX    |  301.3 ms  TimeoutError
  chat example-model            |                      ####|   80.5 ms

broke:   execute_tool check_delivery (invoke_agent order_agent still returned an answer)
slowest: execute_tool check_delivery (301 ms)
tokens:  52 in, 18 out (counted on chat spans only)
```

The delivery tool timed out, the agent swallowed the error, and the model guessed. The customer saw no error, but the trace shows exactly which step failed.

## The five steps

| Step | What you do | File |
|---|---|---|
| 1. Set up the tracer | `TracerProvider` + span processor + exporter (console to start) | `tracekit/setup.py` |
| 2. Wrap the whole run | one parent span: `invoke_agent order_agent` | `tracekit/agent_span.py` |
| 3. Wrap each model call | child span `chat {model}` with provider, model and `gen_ai.usage.input_tokens` / `output_tokens` | `tracekit/model_span.py` |
| 4. Wrap each tool call | child span `execute_tool {tool}` with `gen_ai.tool.name`, and `error.type` + Error status if it fails | `tracekit/tool_span.py` |
| 5. Read the timeline | find the red (failed) bar, the slow bar and where tokens went | `tracekit/timeline.py` |

Span and attribute names follow the [OpenTelemetry GenAI semantic conventions](https://github.com/open-telemetry/semantic-conventions-genai). **Their status is Development, so names may still change.**

Count tokens on model-call (`chat`) spans only: agent spans can report the same tokens again.

## The silent killer: private data in your traces

Prompts and tool results can carry names, emails and addresses. The conventions make that content opt-in, but **tools differ**: some instrumentations record prompts by default. So **check your tool's default**. There is no single environment variable that works everywhere.

And even with content switched off, an error message can still carry an email:

```text
=== The silent killer: private data in the trace
content capture is OFF, yet:
  LEAK  execute_tool check_delivery event attribute exception.message: no reply for priya@example.com
  LEAK  execute_tool check_delivery event attribute exception.stacktrace: TimeoutError: no reply for priya@example.com
  LEAK  execute_tool check_delivery status: no reply for priya@example.com
```

The fix: mask before the trace leaves your process, in error messages too. `tracekit/privacy.py` has a `MaskingExporter` that wraps any exporter:

```python
from tracekit import MaskingExporter, setup_tracing
provider = setup_tracing(MaskingExporter(your_exporter))
```

```text
fix: mask before the trace leaves your process
  exception.message now: no reply for [email]
  private data left in trace: 0
```

## Honest limits

- Tracing shows failed and slow steps. **A tool that succeeds with stale data shows no red bar** (the demo shows this too). Add your own checks on results.
- The masking patterns here catch emails and phone numbers only. Extend them for addresses, IDs and anything else you handle, and test them.
- The model, tools and customer are fake, and all durations, tokens and customer details are sample data.
- The GenAI conventions are in development; check the current spec before you rely on a name.

## Layout

```text
tracekit/
  setup.py        step 1  tracer provider, processor, exporter
  agent_span.py   step 2  parent span for the whole run
  model_span.py   step 3  chat spans with model and tokens
  tool_span.py    step 4  tool spans with error.type on failure
  timeline.py     step 5  text timeline, slowest step, token total
  privacy.py      the silent killer: mask + MaskingExporter + leak finder
  order_agent.py  the reel's example agent (fake model and tools)
demo.py           the story, start to finish
examples/console_trace.py
tests/            15 pytest tests
docs/             the PDF guide
```

The full guide with every step explained is in [`docs/`](docs/).

Made by Vikram Patel for **TheVectorForge**. Follow on Instagram for more AI explained simply. MIT licence.
