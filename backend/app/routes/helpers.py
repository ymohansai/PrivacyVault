from datetime import datetime, time

from flask import request
from marshmallow import ValidationError

from app.utils import ApiError


def json_body() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError(400, "INVALID_JSON", "Send a JSON object in the request body.")
    return body


def load(schema_cls, data=None) -> dict:
    try:
        return schema_cls().load(json_body() if data is None else data)
    except ValidationError as err:
        raise ApiError(422, "VALIDATION_ERROR", "Some fields need attention.", err.messages)


def load_query(schema_cls) -> dict:
    return load(schema_cls, request.args.to_dict())


def like(term: str) -> str:
    return "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def day_start(d):
    return datetime.combine(d, time.min)


def day_end(d):
    return datetime.combine(d, time.max)
