#!/usr/bin/env python3
from __future__ import annotations

import ipaddress
import json
import os
import re
from pathlib import Path
from typing import ClassVar

import yaml
from pydantic import BaseModel, ConfigDict, Field, JsonValue
from radar_adapter import RunInputs, execute
from radar_adapter.inputs import AdapterError, host
from radar_adapter.native import json_lines


class Asset(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, strict=True, extra="ignore"
    )
    source: str
    ip: str = ""
    host: str = ""
    port: int = Field(ge=0, le=65535)
    url: str = ""


def build(inputs: RunInputs, directory: Path) -> list[str]:
    query = inputs.text("query")
    if (
        not query
        or len(query) > 2048
        or query.startswith("-")
        or any(ord(char) < 32 for char in query)
    ):
        raise AdapterError("A bounded single-line provider query is required")
    engine = inputs.choice("engine", ("shodan", "censys", "fofa", "shodan-idb"))
    (directory / "query.txt").write_text(query + "\n")
    if engine == "shodan-idb":
        host(query)
        try:
            _ = ipaddress.ip_address(query)
        except ValueError as error:
            raise AdapterError(
                "InternetDB accepts one IP address, not a provider search expression"
            ) from error
        selected = directory / "provider.yaml"
        selected.write_text("{}\n")
        selected.chmod(0o600)
    else:
        selected = prepare_provider(engine, directory)
    return [
        "uncover",
        "-query",
        str(directory / "query.txt"),
        "-engine",
        engine,
        "-provider",
        str(selected),
        "-json",
        "-output",
        str(directory / "native.jsonl"),
        "-limit",
        inputs.choice("limit", ("25", "50", "100")),
        "-rate-limit",
        "1",
        "-timeout",
        "15",
        "-retry",
        "0",
        "-no-color",
    ]


def prepare_provider(engine: str, directory: Path) -> Path:
    secret = (
        Path(os.environ.get("RADAR36_SECRET_DIR", "/run/radar36/secrets"))
        / "provider-config"
    )
    with secret.open("rb") as source:
        raw = source.read(16385)
    if len(raw) > 16384:
        raise AdapterError("Provider configuration exceeds 16 KiB")
    try:
        config = yaml.safe_load(raw)
    except yaml.YAMLError as error:
        raise AdapterError("Invalid provider YAML") from error
    keys = config.get(engine) if isinstance(config, dict) else None
    if (
        not isinstance(keys, list)
        or not 1 <= len(keys) <= 16
        or any(
            not isinstance(key, str) or not key.strip() or len(key) > 2048
            for key in keys
        )
    ):
        raise AdapterError(
            "The selected provider requires one to sixteen credential strings"
        )
    selected = directory / "provider.yaml"
    selected.write_text(yaml.safe_dump({engine: keys}))
    selected.chmod(0o600)
    secrets = set(keys)
    secrets.update(
        piece for key in keys for piece in re.split(r"[:\s]+", key) if len(piece) >= 4
    )
    (directory / "redaction.json").write_text(json.dumps(sorted(secrets)))
    (directory / "redaction.json").chmod(0o600)
    return selected


def parse(directory: Path, inputs: RunInputs) -> dict[str, JsonValue]:
    engine = inputs.choice("engine", ("shodan", "censys", "fofa", "shodan-idb"))
    if re.search(r"\[(?:WRN|ERR|FTL)\]", (directory / "console.log").read_text()):
        raise AdapterError(
            "The search provider reported an error; empty results are not a successful search"
        )
    rows = json_lines(directory / "native.jsonl", Asset)
    if len(rows) > int(inputs.choice("limit", ("25", "50", "100"))):
        raise AdapterError("Provider result exceeds the selected limit")
    records: list[JsonValue] = []
    for row in rows:
        if row.source.lower() != engine:
            raise AdapterError("Result provider does not match the requested engine")
        address = host(row.host or row.ip)
        endpoint = ("[" + address + "]" if ":" in address else address) + (
            ":" + str(row.port) if row.port else ""
        )
        records.append(
            {
                "title": "Indexed asset: " + endpoint,
                "endpoint": endpoint,
                "host": address,
                "port": row.port,
                "provider": row.source,
                "severity": "INFO",
                "description": "Passive provider search result. Ownership and project scope must be verified before active testing.",
            }
        )
    return {
        "observations": records,
        "count": len(records),
        "provider": engine,
        "upstreamVersion": "1.2.1",
        "activeProbing": False,
    }


if __name__ == "__main__":
    raise SystemExit(execute("uncover", build, parse))
