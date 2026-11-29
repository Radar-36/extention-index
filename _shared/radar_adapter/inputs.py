from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class AdapterError(Exception):
    pass


class ActionInput(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, strict=True, extra="ignore"
    )
    id: str = Field(min_length=1, max_length=128)
    type: str = ""
    value: JsonValue = None
    ref: str | None = None
    data: dict[str, JsonValue] = Field(default_factory=dict)


class RunContext(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, strict=True, extra="ignore"
    )
    id: str = Field(min_length=1)
    projectSlug: str = Field(min_length=1, max_length=128)


class Envelope(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        frozen=True, strict=True, extra="ignore"
    )
    inputs: list[ActionInput] = Field(max_length=64)
    run: RunContext | None = None


class RunInputs:
    def __init__(self, envelope: Envelope) -> None:
        self.items: dict[str, ActionInput] = {item.id: item for item in envelope.inputs}
        if len(self.items) != len(envelope.inputs):
            raise AdapterError("Duplicate input identifier")
        project = self.items.get("project")
        if project is None or project.type != "radar.project":
            raise AdapterError("A bound project is required")
        candidates: list[str] = []
        if project.ref is not None:
            if not re.fullmatch(r"project:[A-Za-z0-9_-]{1,128}", project.ref):
                raise AdapterError("Invalid project reference")
            candidates.append(project.ref.removeprefix("project:"))
        hydrated = project.data.get("project_slug")
        if hydrated is not None:
            if not isinstance(hydrated, str) or not re.fullmatch(
                r"[A-Za-z0-9_-]{1,128}", hydrated
            ):
                raise AdapterError("Invalid hydrated project identity")
            if envelope.run is None:
                raise AdapterError("Hydrated project data requires an owning run")
            candidates.append(hydrated)
        if not candidates or len(set(candidates)) != 1:
            raise AdapterError("A matching project identity is required")
        self.project = candidates[0]
        if envelope.run is not None and envelope.run.projectSlug != self.project:
            raise AdapterError("Project input does not match its owning run")
        authorization = self.items.get("authorized")
        if authorization is None or authorization.value is not True:
            raise AdapterError("Explicit target authorization is required")

    def text(self, key: str, default: str = "") -> str:
        item = self.items.get(key)
        value = item.value if item is not None else default
        if value is None:
            return default
        if not isinstance(value, str):
            raise AdapterError("Expected text input: " + key)
        if len(value.encode()) > 16384 or "\0" in value:
            raise AdapterError("Input exceeds its text limit: " + key)
        return value

    def choice(self, key: str, options: tuple[str, ...]) -> str:
        value = self.text(key, options[0])
        if value not in options:
            raise AdapterError("Unsupported choice: " + key)
        return value


def read_inputs(workspace: Path) -> RunInputs:
    with (workspace / "input.json").open("rb") as source:
        data = source.read(131073)
    if len(data) > 131072:
        raise AdapterError("Input envelope exceeds 128 KiB")
    return RunInputs(Envelope.model_validate_json(data))


def host(value: str) -> str:
    if not value or len(value) > 253 or value != value.strip():
        raise AdapterError("One hostname or IP address is required")
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        if all(
            re.fullmatch(r"(?:[0-9]+|0x[0-9A-Fa-f]+)", label)
            for label in value.split(".")
        ):
            raise AdapterError(
                "Numeric hosts must use a canonical IP address"
            ) from None
        if not re.fullmatch(
            r"(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", value
        ):
            raise AdapterError("Invalid hostname") from None
        if any(
            not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
            for label in value.split(".")
        ):
            raise AdapterError("Invalid hostname label") from None
        return value.lower()
    if address.is_link_local or address.is_unspecified or address.is_multicast:
        raise AdapterError(
            "Link-local, unspecified and multicast destinations are not assessment targets"
        )
    return str(address)


def http_url(value: str) -> str:
    if len(value) > 2048 or any(ord(char) < 33 or char == "\\" for char in value):
        raise AdapterError("Invalid HTTP target")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        raise AdapterError("HTTP(S) URL without user information or fragment required")
    hostname = host(parsed.hostname)
    port = parsed.port
    if port is not None and not 1 <= port <= 65535:
        raise AdapterError("Invalid port")
    authority = "[" + hostname + "]" if ":" in hostname else hostname
    if port is not None and port != (443 if parsed.scheme == "https" else 80):
        authority += ":" + str(port)
    return urlunsplit((parsed.scheme, authority, parsed.path or "/", parsed.query, ""))


def ports(value: str) -> tuple[int, ...]:
    parts = value.split(",")
    if not 1 <= len(parts) <= 16 or any(
        not part.isascii() or not part.isdecimal() for part in parts
    ):
        raise AdapterError("Use one to sixteen comma-separated TCP ports")
    result = tuple(dict.fromkeys(int(part) for part in parts))
    if any(not 1 <= number <= 65535 for number in result):
        raise AdapterError("TCP port outside 1 through 65535")
    return result
