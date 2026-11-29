from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from types import FrameType

from radar_adapter.inputs import AdapterError

MAX_NATIVE_BYTES = 6 * 1024 * 1024


def directory_size(directory: Path) -> int:
    size = 0
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise AdapterError("Scanner output contains a symlink")
        if path.is_file():
            size += path.stat().st_size
    return size


def run_process(argv: list[str], directory: Path, seconds: int) -> None:
    def cancelled(_signum: int, _frame: FrameType | None) -> None:
        raise AdapterError("Run cancelled")

    previous = {
        sig: signal.signal(sig, cancelled) for sig in (signal.SIGTERM, signal.SIGINT)
    }
    child = None
    try:
        with (directory / "console.log").open("wb") as console:
            child = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("child.py")), *argv],
                stdin=subprocess.DEVNULL,
                stdout=console,
                stderr=subprocess.STDOUT,
                cwd=directory,
                env={
                    **os.environ,
                    "HOME": str(directory),
                    "XDG_CONFIG_HOME": str(directory / "config"),
                },
                start_new_session=True,
            )
            started = time.monotonic()
            next_progress = started + 30
            while child.poll() is None:
                now = time.monotonic()
                if now - started >= seconds:
                    raise AdapterError(
                        "Scanner deadline exceeded; output is incomplete"
                    )
                if directory_size(directory) > 256 * 1024 * 1024:
                    raise AdapterError("Scanner working directory budget exceeded")
                for path in directory.iterdir():
                    if (
                        path.is_file()
                        and path.suffix in (".log", ".json", ".jsonl", ".txt")
                        and path.stat().st_size > MAX_NATIVE_BYTES
                    ):
                        raise AdapterError("Scanner report budget exceeded")
                if now >= next_progress:
                    print(
                        "Scanner running; elapsed seconds=" + str(int(now - started)),
                        flush=True,
                    )
                    next_progress = now + 30
                time.sleep(0.1)
            if child.returncode != 0:
                raise AdapterError(
                    "Scanner exited unsuccessfully: " + str(child.returncode)
                )
            if directory_size(directory) > 256 * 1024 * 1024:
                raise AdapterError("Scanner working directory budget exceeded")
    finally:
        try:
            if child is not None:
                for sig in previous:
                    signal.signal(sig, signal.SIG_IGN)
                with suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        finally:
            for sig, handler in previous.items():
                _ = signal.signal(sig, handler)
