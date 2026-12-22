"""Step 1 for real: print every span to the console as JSON.

    pip install opentelemetry-api opentelemetry-sdk
    python examples/console_trace.py

Replace the fake model and tools with your own calls; the spans stay the same.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tracekit import get_tracer, install_globally, setup_tracing  # noqa: E402
from tracekit.order_agent import OrderAgent  # noqa: E402

provider = setup_tracing()          # ConsoleSpanExporter + BatchSpanProcessor
install_globally(provider)
print("agent:", OrderAgent(get_tracer()).run("Where is my order A-1042?"))
provider.shutdown()                 # flush the batch so every span prints
