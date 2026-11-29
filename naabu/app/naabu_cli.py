from __future__ import annotations

import subprocess
import sys
from typing import Final

STARTUP_NOTICES: Final = frozenset(
    {
        "[WRN] UI Dashboard is disabled, Use -dashboard option to enable",
        "[INF] Host discovery disabled: less than two ports were specified",
        "[INF] Running CONNECT scan with non root privileges",
    }
)


def main() -> int:
    with subprocess.Popen(
        ["naabu", *sys.argv[1:]],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    ) as process:
        assert process.stdout is not None
        for line in process.stdout:
            if line.strip() not in STARTUP_NOTICES:
                print(line, end="", flush=True)
        return process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
