from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


def wait_ready(engine: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if engine.poll() is not None:
            raise RuntimeError("Amass engine stopped before readiness")
        try:
            with urlopen("http://127.0.0.1:4000/api/v1/health", timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(0.1)
    raise RuntimeError("Amass engine readiness deadline exceeded")


def main() -> int:
    root, directory = sys.argv[1:]
    native = Path(directory)
    state = native / "state"
    state.mkdir(mode=0o700)
    with subprocess.Popen(
        ["amass", "engine", "-nocolor", "-log-dir", str(state)]
    ) as engine:
        try:
            wait_ready(engine)
            subprocess.run(
                [
                    "amass",
                    "enum",
                    "-d",
                    root,
                    "-passive",
                    "-rigid",
                    "-timeout",
                    "2",
                    "-dir",
                    str(state),
                    "-nocolor",
                ],
                check=True,
            )
            subprocess.run(
                [
                    "amass",
                    "subs",
                    "-d",
                    root,
                    "-names",
                    "-dir",
                    str(state),
                    "-nocolor",
                    "-o",
                    str(native / "domains.txt"),
                ],
                check=True,
            )
        finally:
            if engine.poll() is None:
                engine.terminate()
            try:
                _ = engine.wait(timeout=5)
            except subprocess.TimeoutExpired:
                engine.kill()
                _ = engine.wait()
    (native / "amass-complete.json").write_text(
        json.dumps({"domain": root, "engineStopped": True})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
