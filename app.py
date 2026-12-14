"""Standalone FastAPI HTTP API shell for HarborFlow (API_CONTRACT.md v1.0).

Human-authored API shell outside the Factory write sandbox (`allowed_write_prefixes: ["harborflow/"]`).
Delegates all deterministic order, event, HF-V1 exception, and audit logic strictly to
`harborflow.engine.HarborFlowStore`. Zero runtime Software Factory or LLM dependencies.

Isolation statement:
Customer query filters and composite keys `(customer_id, order_id)` / `(customer_id, event_id)`
provide deterministic data separation only — NOT production authentication or authorization.
"""

from __future__ import annotations

import argparse
import os
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

import harborflow.engine as _engine_mod


def _error_response(status_code: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": detail, "code": code},
    )


def _validate_customer_id_param(customer_id: str | None) -> str | None:
    if (
        not isinstance(customer_id, str)
        or not customer_id
        or customer_id != customer_id.strip()
    ):
        return None
    return customer_id


def create_app(store: Any | None = None, db_path: str | None = None) -> FastAPI:
    """Create a FastAPI application bound to a HarborFlowStore instance."""
    resolved_db = db_path if db_path is not None else os.environ.get("HARBORFLOW_DB_PATH")
    active_store = store if store is not None else _engine_mod.HarborFlowStore(db_path=resolved_db)

    application = FastAPI(
        title="HarborFlow Exception Management API",
        description=(
            "Deterministic transport order & delay exception API (HF-V1). "
            "Synthetic course project; no external notifications are ever sent."
        ),
        version="1.0.0",
    )
    application.state.store = active_store

    @application.get("/health")
    def get_health() -> JSONResponse:
        engine_source = ""
        try:
            engine_file = getattr(_engine_mod, "__file__", None)
            if engine_file:
                with open(engine_file, encoding="utf-8") as fh:
                    engine_source = fh.read()
        except Exception:
            engine_source = ""
        if "TODO_FACTORY_GENERATION" in engine_source:
            return _error_response(
                501,
                "not_implemented",
                "TODO_FACTORY_GENERATION: harborflow/engine.py has not been generated yet.",
            )
        return JSONResponse(
            status_code=200,
            content={"status": "ok", "rule_version": _engine_mod.RULE_VERSION},
        )

    @application.post("/api/v1/import/orders")
    async def post_import_orders(request: Request) -> JSONResponse:
        try:
            body = await request.json()
        except Exception as exc:
            return _error_response(422, "invalid_json", f"Invalid JSON body: {exc}")

        if not isinstance(body, dict) or not isinstance(body.get("orders"), list):
            return _error_response(
                422,
                "invalid_request",
                "Request body must be a JSON object containing an 'orders' list.",
            )

        try:
            result = active_store.import_orders(body["orders"])
            return JSONResponse(status_code=200, content=result)
        except NotImplementedError as exc:
            return _error_response(501, "not_implemented", str(exc))
        except ValueError as exc:
            return _error_response(422, "invalid_record", str(exc))

    @application.post("/api/v1/import/events")
    async def post_import_events(request: Request) -> JSONResponse:
        try:
            body = await request.json()
        except Exception as exc:
            return _error_response(422, "invalid_json", f"Invalid JSON body: {exc}")

        if not isinstance(body, dict) or not isinstance(body.get("events"), list):
            return _error_response(
                422,
                "invalid_request",
                "Request body must be a JSON object containing an 'events' list.",
            )

        try:
            result = active_store.import_events(body["events"])
            return JSONResponse(status_code=200, content=result)
        except NotImplementedError as exc:
            return _error_response(501, "not_implemented", str(exc))
        except ValueError as exc:
            return _error_response(422, "invalid_record", str(exc))

    @application.get("/api/v1/orders")
    def get_orders(customer_id: str | None = Query(default=None)) -> JSONResponse:
        clean_cid = _validate_customer_id_param(customer_id)
        if clean_cid is None:
            return _error_response(
                422,
                "invalid_customer_id",
                "Query parameter 'customer_id' must be a non-empty trimmed string.",
            )
        try:
            result = active_store.get_orders(clean_cid)
            return JSONResponse(status_code=200, content=result)
        except NotImplementedError as exc:
            return _error_response(501, "not_implemented", str(exc))

    @application.get("/api/v1/exceptions")
    def get_exceptions(customer_id: str | None = Query(default=None)) -> JSONResponse:
        clean_cid = _validate_customer_id_param(customer_id)
        if clean_cid is None:
            return _error_response(
                422,
                "invalid_customer_id",
                "Query parameter 'customer_id' must be a non-empty trimmed string.",
            )
        try:
            result = active_store.get_exceptions(clean_cid)
            return JSONResponse(status_code=200, content=result)
        except NotImplementedError as exc:
            return _error_response(501, "not_implemented", str(exc))

    @application.post("/api/v1/decisions")
    async def post_decisions(request: Request) -> JSONResponse:
        try:
            body = await request.json()
        except Exception as exc:
            return _error_response(422, "invalid_json", f"Invalid JSON body: {exc}")

        if not isinstance(body, dict):
            return _error_response(
                422,
                "invalid_request",
                "Request body must be a JSON object.",
            )

        try:
            result = active_store.record_decision(
                customer_id=body.get("customer_id"),
                order_id=body.get("order_id"),
                action=body.get("action"),
                reviewer=body.get("reviewer"),
                decision=body.get("decision"),
                reason=body.get("reason"),
            )
            return JSONResponse(status_code=200, content=result)
        except _engine_mod.DecisionValidationError as exc:
            return _error_response(422, "invalid_decision", str(exc))
        except _engine_mod.DecisionConflictError as exc:
            return _error_response(409, "decision_conflict", str(exc))
        except NotImplementedError as exc:
            return _error_response(501, "not_implemented", str(exc))

    @application.get("/api/v1/audit")
    def get_audit(customer_id: str | None = Query(default=None)) -> JSONResponse:
        clean_cid = _validate_customer_id_param(customer_id)
        if clean_cid is None:
            return _error_response(
                422,
                "invalid_customer_id",
                "Query parameter 'customer_id' must be a non-empty trimmed string.",
            )
        try:
            result = active_store.get_audit(clean_cid)
            return JSONResponse(status_code=200, content=result)
        except NotImplementedError as exc:
            return _error_response(501, "not_implemented", str(exc))

    return application


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Start the standalone HarborFlow FastAPI service."
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("HARBORFLOW_HOST", "127.0.0.1"),
        help="Bind host (default: 127.0.0.1 or HARBORFLOW_HOST).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("HARBORFLOW_PORT", os.environ.get("PORT", "8000"))),
        help="Bind port (default: 8000 or HARBORFLOW_PORT / PORT).",
    )
    args = parser.parse_args()

    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
