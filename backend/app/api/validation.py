"""Reading request bodies: strict shapes, no echo of what was sent."""

from typing import Any

from flask import request
from pydantic import BaseModel, ConfigDict, ValidationError

from app.api.errors import ApiError


class RequestModel(BaseModel):
    """Unknown fields are refused, so a typo is an error rather than silently ignored."""

    model_config = ConfigDict(extra="forbid", frozen=True)


def read_body[M: RequestModel](model: type[M], *, optional: bool = False) -> M:
    payload: Any = request.get_json(silent=True)
    if payload is None:
        if optional and not request.get_data():
            payload = {}
        else:
            raise ApiError("INVALID_REQUEST", "The request body must be a JSON object.", 400)
    try:
        return model.model_validate(payload)
    except ValidationError as error:
        # Field names and the kind of problem help a client fix it; the values are never echoed.
        fields = sorted({".".join(str(part) for part in item["loc"]) for item in error.errors()})
        raise ApiError(
            "INVALID_REQUEST",
            "The request body is not valid.",
            400,
            {"fields": fields},
        ) from error


def idempotency_key() -> str | None:
    return request.headers.get("Idempotency-Key") or None
