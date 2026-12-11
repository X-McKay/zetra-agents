"""Strict readers the tools share: a refusal that carries no detail, timestamps that
state their zone, and JSON objects without duplicate keys or non-finite numbers."""

import json
from datetime import datetime


class InvalidResult(ValueError):
    pass


def timestamp(value):
    if not isinstance(value, str) or len(value) > 64:
        raise InvalidResult()
    try:
        result = datetime.fromisoformat(value)
    except ValueError:
        raise InvalidResult() from None
    if result.tzinfo is None:
        raise InvalidResult()
    return result


def json_object(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise InvalidResult()
            result[key] = value
        return result

    def nonfinite(value):
        raise InvalidResult()

    value = json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)
    if not isinstance(value, dict):
        raise InvalidResult()
    return value
