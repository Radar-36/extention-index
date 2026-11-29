from __future__ import annotations

from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, JsonValue, TypeAdapter

from radar_adapter.inputs import AdapterError

T = TypeVar("T", bound=BaseModel)


def json_lines(path: Path, model: type[T]) -> list[T]:
    result: list[T] = []
    with path.open("rb") as source:
        for line in source:
            if len(line) > 1024 * 1024 or len(result) >= 4096:
                raise AdapterError("Native record budget exceeded")
            if line.strip():
                result.append(model.model_validate_json(line))
    return result


def json_array(path: Path, model: type[T]) -> list[T]:
    if path.stat().st_size > 6 * 1024 * 1024:
        raise AdapterError("Native JSON exceeds its byte budget")
    values = TypeAdapter(list[JsonValue]).validate_json(path.read_bytes())
    if len(values) > 4096:
        raise AdapterError("Native record budget exceeded")
    return [model.model_validate(value) for value in values]
