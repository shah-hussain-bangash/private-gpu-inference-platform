"""Export spans for gateway inference while omitting payloads and credentials."""

from functools import partial
from urllib.parse import urlsplit


def instrument_gateway(app, endpoint: str) -> None:
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

    url = urlsplit(endpoint)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Set a private HTTPS OTLP HTTP trace endpoint without URL credentials.")
    provider = TracerProvider(resource=Resource.create({"service.name": "private-inference-gateway"}),
                              sampler=TraceIdRatioBased(0.1))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=3)))
    for backend in app.state.serving_backends:
        backend.instrument_client = partial(HTTPXClientInstrumentor.instrument_client, tracer_provider=provider)
    FastAPIInstrumentor.instrument_app(
        app, tracer_provider=provider, excluded_urls=r"/(?:internal/|healthz|readyz|operations)",
        http_capture_headers_server_request=[], http_capture_headers_server_response=[],
        exclude_spans=["receive", "send"],
    )
