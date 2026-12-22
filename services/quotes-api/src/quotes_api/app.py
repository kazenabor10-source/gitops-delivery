"""HTTP layer: routes, metrics and structured request logs."""

from __future__ import annotations

import json
import logging
import sys
import time
from collections.abc import Awaitable, Callable
from decimal import Decimal

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel, Field

from quotes_api import pricing

log = logging.getLogger("quotes_api")

# Probes and scrapes would hide real traffic in the SLO, so they are not counted.
UNTRACKED = {"/healthz", "/readyz", "/metrics"}


class QuoteRequest(BaseModel):
    weight_kg: Decimal = Field(gt=0, le=70)
    length_cm: int = Field(gt=0, le=300)
    width_cm: int = Field(gt=0, le=300)
    height_cm: int = Field(gt=0, le=300)
    speed: pricing.Speed = pricing.Speed.STANDARD


class QuoteResponse(BaseModel):
    price: Decimal
    currency: str = "CAD"
    billable_weight_kg: Decimal


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    log.handlers = [handler]
    log.setLevel(logging.INFO)
    log.propagate = False


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="quotes-api")
    # One registry per app keeps tests independent.
    registry = CollectorRegistry()
    requests = Counter(
        "http_requests_total", "Requests served.", ["method", "route", "status"], registry=registry
    )
    duration = Histogram(
        "http_request_duration_seconds",
        "Request duration.",
        ["method", "route"],
        # 0.3 is the latency SLO threshold, so it must be a bucket edge.
        buckets=(0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2.5),
        registry=registry,
    )

    @app.middleware("http")
    async def observe(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in UNTRACKED:
            return await call_next(request)
        start, status = time.perf_counter(), 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - start
            # The route template, never the raw path: raw paths make unlimited label values.
            route = getattr(request.scope.get("route"), "path", "unmatched")
            requests.labels(request.method, route, str(status)).inc()
            duration.labels(request.method, route).observe(elapsed)
            log.info(
                json.dumps(
                    {
                        "method": request.method,
                        "route": route,
                        "status": status,
                        "duration_ms": round(elapsed * 1000, 2),
                    }
                )
            )

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> dict[str, str]:
        return {"status": "ready"}

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    @app.post("/v1/quotes")
    def create_quote(body: QuoteRequest) -> QuoteResponse:
        size = (body.weight_kg, body.length_cm, body.width_cm, body.height_cm)
        return QuoteResponse(
            price=pricing.quote(*size, body.speed),
            billable_weight_kg=pricing.billable_weight(*size),
        )

    return app
