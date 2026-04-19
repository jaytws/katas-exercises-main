"""OpenTelemetry tracing for Travel Assistant using Phoenix.

Provides observability into:
- Graph execution and node transitions
- Agent decisions and outputs
- RAG retrieval (documents, scores, timing)
- Database operations
- Memory operations
- Guardrail validations
"""

import logging
import requests
from pydantic_ai import Agent

logger = logging.getLogger(__name__)


def init_telemetry(
    project_name: str = "Travel Assistant",
    endpoint: str = "http://127.0.0.1:6006",
    enrich_spans: bool = True,
) -> None:
    """
    Initialize OpenTelemetry tracing for Phoenix visualization.

    Traces:
    - Agent runs (router, location_suggester, weather_analyzer, etc.)
    - Graph execution flow
    - Tool calls (RAG retrieval, memory access)
    - Database operations
    - Guardrail validations
    - LLM calls (tokens, latency, errors)

    Args:
        project_name: Project name shown in Phoenix UI
        endpoint: Phoenix server base URL (default: http://127.0.0.1:6006)
        enrich_spans: If True, add OpenInference enrichment for richer visualizations

    Returns:
        None

    Example:
        >>> from travel_assistant.telemetry import init_telemetry
        >>> init_telemetry(project_name="Travel Assistant Dev")

    Configuration:
        Environment variables:
        - OTEL_ENDPOINT: Override endpoint (default: http://127.0.0.1:6006)
        - OTEL_ENABLED: Set to 'false' to disable (default: true)
    """
    import os

    # Check if telemetry is explicitly disabled
    if os.getenv("OTEL_ENABLED", "true").lower() == "false":
        logger.info("[Telemetry] Disabled via OTEL_ENABLED=false")
        return

    # Use environment variable endpoint if provided
    endpoint = os.getenv("OTEL_ENDPOINT", endpoint)

    # Check if Phoenix is running
    try:
        response = requests.get(f"{endpoint}/v1/traces", timeout=2)
        response.raise_for_status()
        logger.info(f"[Telemetry] Connected to Phoenix at {endpoint}")
    except requests.RequestException as e:
        logger.warning(
            f"[Telemetry] Could not connect to Phoenix at {endpoint}. "
            f"Tracing disabled. Error: {str(e)[:100]}. "
            f"Start Phoenix with: px launch"
        )
        return

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor

        # Create TracerProvider with project name
        resource = Resource.create({"openinference.project.name": project_name})
        tracer_provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(tracer_provider)

        # Add OpenInference span processor for rich visualizations
        if enrich_spans:
            try:
                from openinference.instrumentation.pydantic_ai import OpenInferenceSpanProcessor
                tracer_provider.add_span_processor(OpenInferenceSpanProcessor())
                logger.info("[Telemetry] OpenInference span enrichment enabled")
            except ImportError:
                logger.warning("[Telemetry] openinference not installed, skipping enrichment")

        # Add OTLP exporter (sends to Phoenix)
        tracer_provider.add_span_processor(
            SimpleSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint}/v1/traces"))
        )

        # Enable automatic instrumentation for pydantic-ai
        Agent.instrument_all()

        logger.info(f"[Telemetry] Initialized with project '{project_name}'")
        logger.info(f"[Telemetry] Access traces at: {endpoint}/")

    except ImportError as e:
        logger.warning(
            f"[Telemetry] OpenTelemetry dependencies not installed: {str(e)}. "
            f"Install with: pip install opentelemetry-api opentelemetry-sdk "
            f"opentelemetry-exporter-otlp"
        )
    except Exception as e:
        logger.error(f"[Telemetry] Initialization failed: {str(e)}")


def get_tracer(name: str) -> "trace.Tracer":
    """
    Get a tracer for manual span creation.

    Usage:
        tracer = get_tracer(__name__)
        with tracer.start_as_current_span("my_operation") as span:
            span.set_attribute("key", "value")
            # Do work
    """
    from opentelemetry import trace
    return trace.get_tracer(name)
