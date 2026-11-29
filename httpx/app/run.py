#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue
from radar_adapter import RunInputs, execute
from radar_adapter.inputs import AdapterError, http_url
from radar_adapter.native import json_lines


class Response(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, strict=True, extra="ignore"
    )
    url: str = Field(max_length=2048)
    status_code: int = Field(ge=100, le=599)
    title: str = Field(default="", max_length=4096)
    tech: list[str] = Field(default_factory=list, max_length=128)
    host: str = ""
    webserver: str = ""


def build(inputs: RunInputs, directory: Path) -> list[str]:
    target = http_url(inputs.text("target"))
    (directory / "targets.txt").write_text(target + "\n")
    rate = inputs.choice("rate", ("5", "1", "10"))
    return [
        "httpx",
        "-l",
        str(directory / "targets.txt"),
        "-json",
        "-o",
        str(directory / "native.jsonl"),
        "-status-code",
        "-title",
        "-tech-detect",
        "-omit-body",
        "-no-fallback-scheme",
        "-threads",
        "1",
        "-rate-limit",
        rate,
        "-timeout",
        "10",
        "-retries",
        "0",
        "-disable-update-check",
        "-no-color",
    ]


def parse(directory: Path, inputs: RunInputs) -> dict[str, JsonValue]:
    target = http_url(inputs.text("target"))
    rows = json_lines(directory / "native.jsonl", Response)
    if not rows:
        raise AdapterError(
            "No HTTP response was observed; target availability is unverified"
        )
    records: list[JsonValue] = []
    for row in rows:
        if http_url(row.url).rstrip("/") != target.rstrip("/"):
            raise AdapterError("HTTP output does not match the authorized URL")
        records.append(
            {
                "title": ("HTTP service: " + (row.title or row.url))[:255],
                "endpoint": row.url,
                "severity": "INFO",
                "description": "HTTP response observation; review applicability before promoting a draft.",
                "status_code": row.status_code,
                "technologies": row.tech,
                "server": row.webserver,
                "address": row.host,
            }
        )
    return {
        "target": target,
        "observations": records,
        "count": len(records),
        "upstreamVersion": "1.12.0",
        "redirectsFollowed": False,
    }


if __name__ == "__main__":
    raise SystemExit(execute("httpx", build, parse))
