#!/usr/bin/env python3
from __future__ import annotations

import ipaddress
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import JsonValue
from radar_adapter import RunInputs, execute
from radar_adapter.inputs import AdapterError, host, http_url


def domain(inputs: RunInputs) -> str:
    value = inputs.text("domain")
    try:
        if "://" in value:
            value = urlsplit(http_url(value)).hostname or ""
        value = host(value)
    except (AdapterError, ValueError):
        raise AdapterError(
            "Enter one DNS domain (example.com) or a valid HTTP(S) URL without credentials"
        ) from None
    try:
        _ = ipaddress.ip_address(value)
    except ValueError:
        if "." not in value:
            raise AdapterError("A DNS root domain is required") from None
        return value
    raise AdapterError("Use a DNS root domain rather than an IP")


def build(inputs: RunInputs, directory: Path) -> list[str]:
    return [
        sys.executable,
        str(Path(__file__).with_name("scan.py")),
        domain(inputs),
        str(directory),
    ]


def parse(directory: Path, inputs: RunInputs) -> dict[str, JsonValue]:
    root = domain(inputs)
    marker = json.loads((directory / "amass-complete.json").read_text())
    if marker != {"domain": root, "engineStopped": True}:
        raise AdapterError("Amass completion and engine cleanup are unverified")
    discovered: set[str] = set()
    with (directory / "domains.txt").open() as source:
        for line in source:
            value = host(line.strip())
            if value != root and not value.endswith("." + root):
                raise AdapterError(
                    "Amass exported a name outside the authorized root domain"
                )
            discovered.add(value)
            if len(discovered) > 4096:
                raise AdapterError("Amass domain output exceeds 4096 records")
    records: list[JsonValue] = [
        {
            "title": "Domain observation: " + value,
            "endpoint": value,
            "domain": value,
            "severity": "INFO",
            "description": "Domain retained in the run-owned Amass graph. It may originate from supplied scope or passive discovery; this does not prove a vulnerability or authorize active testing.",
        }
        for value in sorted(discovered)
    ]
    return {
        "domain": root,
        "observations": records,
        "count": len(records),
        "upstreamVersion": "5.1.1",
        "profile": "passive-rigid",
        "engineStopped": True,
    }


if __name__ == "__main__":
    raise SystemExit(execute("amass", build, parse))
