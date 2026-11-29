#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue
from radar_adapter import RunInputs, execute
from radar_adapter.inputs import AdapterError, host, ports
from radar_adapter.native import json_lines


class Port(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, strict=True, extra="ignore"
    )
    ip: str
    port: int = Field(ge=1, le=65535)
    host: str = ""
    protocol: str = "tcp"


def build(inputs: RunInputs, directory: Path) -> list[str]:
    target = host(inputs.text("target"))
    selected = ports(inputs.text("ports", "80,443"))
    rate = inputs.choice("rate", ("25", "10", "50"))
    (directory / "targets.txt").write_text(target + "\n")
    return [
        sys.executable,
        str(Path(__file__).with_name("naabu_cli.py")),
        "-list",
        str(directory / "targets.txt"),
        "-p",
        ",".join(map(str, selected)),
        "-scan-type",
        "c",
        "-skip-host-discovery",
        "-json",
        "-o",
        str(directory / "native.jsonl"),
        "-rate",
        rate,
        "-c",
        "1",
        "-retries",
        "1",
        "-timeout",
        "2s",
        "-verify",
        "-no-stdin",
        "-disable-update-check",
        "-no-color",
    ]


def parse(directory: Path, inputs: RunInputs) -> dict[str, JsonValue]:
    target = host(inputs.text("target"))
    selected = ports(inputs.text("ports", "80,443"))
    records: list[JsonValue] = []
    seen: set[tuple[str, int]] = set()
    for row in json_lines(directory / "native.jsonl", Port):
        address = host(row.ip)
        if target != address and (not row.host or host(row.host) != target):
            raise AdapterError("Port result does not match the authorized host")
        if (
            row.port not in selected
            or row.protocol != "tcp"
            or (row.host and host(row.host) not in (target, address))
        ):
            raise AdapterError("Port result falls outside the authorized TCP profile")
        identity = (address, row.port)
        if identity in seen:
            continue
        seen.add(identity)
        endpoint = (
            ("[" + address + "]" if ":" in address else address) + ":" + str(row.port)
        )
        records.append(
            {
                "title": "Open TCP port " + str(row.port),
                "endpoint": endpoint,
                "host": target,
                "address": address,
                "port": row.port,
                "protocol": "tcp",
                "severity": "INFO",
                "description": "TCP connection verified by Naabu. An open port alone is not proof of a vulnerability.",
            }
        )
    return {
        "target": target,
        "ports": list(selected),
        "observations": records,
        "count": len(records),
        "scanType": "connect",
        "upstreamVersion": "2.6.1",
    }


if __name__ == "__main__":
    raise SystemExit(execute("naabu", build, parse))
