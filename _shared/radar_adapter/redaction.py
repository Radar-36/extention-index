from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote

from pydantic import JsonValue


@dataclass(frozen=True, slots=True)
class Redactor:
    secrets: tuple[str, ...] = ()

    def text(self, value: str) -> str:
        value = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)
        for secret in sorted(self.secrets, key=len, reverse=True):
            if secret:
                value = value.replace(secret, "[REDACTED]").replace(
                    quote(secret, safe=""), "[REDACTED]"
                )
        value = re.sub(
            r"(?im)\b(?:authorization|proxy-authorization|cookie|set-cookie)\s*:[^\r\n]*",
            "[REDACTED HEADER]",
            value,
        )
        value = re.sub(
            r"(?i)\b(?:Bearer|Basic)\s+[A-Za-z0-9+/_.=-]+", "[REDACTED]", value
        )
        value = re.sub(r"https?://[^/\s@]+@", "https://[REDACTED]@", value)
        value = re.sub(
            r"\brk36(?:rt|agent|recovery)?[._-][A-Za-z0-9._-]+", "[REDACTED]", value
        )
        return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", value)

    def json(self, value: JsonValue) -> JsonValue:
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, list):
            return [self.json(item) for item in value]
        if isinstance(value, dict):
            return {key: self.json(item) for key, item in value.items()}
        return value
