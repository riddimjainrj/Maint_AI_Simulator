import json
import logging

from app.core.logging import JsonFormatter, request_id_ctx


def test_json_formatter_includes_extra_fields_and_request_id() -> None:
    record = logging.makeLogRecord(
        {"name": "test", "levelname": "INFO", "msg": "hello %s", "args": ("world",)}
    )
    record.equipment_id = "P-101"
    token = request_id_ctx.set("req-1")
    try:
        output = json.loads(JsonFormatter().format(record))
    finally:
        request_id_ctx.reset(token)

    assert output["message"] == "hello world"
    assert output["level"] == "INFO"
    assert output["equipment_id"] == "P-101"
    assert output["request_id"] == "req-1"
