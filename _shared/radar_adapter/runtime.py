from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

from pydantic import JsonValue, TypeAdapter, ValidationError

from radar_adapter.inputs import AdapterError, RunInputs, read_inputs
from radar_adapter.process import MAX_NATIVE_BYTES, run_process
from radar_adapter.redaction import Redactor

MAX_RESULT_BYTES = 4 * 1024 * 1024


def publish(path: Path, result: dict[str, JsonValue], *, maximum: int = MAX_RESULT_BYTES) -> None:
    data = json.dumps(result, ensure_ascii=False, allow_nan=False).encode()
    if len(data) > maximum:
        raise AdapterError("Result exceeds its byte limit")
    descriptor, temporary = tempfile.mkstemp(prefix=".result-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as destination:
            _ = destination.write(data)
            destination.flush()
            os.fsync(destination.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def retain_reports(native: Path, output: Path, redactor: Redactor) -> None:
    reports = output / "reports"
    reports.mkdir(mode=0o700)
    total = 0
    for path in sorted(native.iterdir()):
        if path.name not in (
            "console.log",
            "native.json",
            "native.jsonl",
            "domains.txt",
        ):
            continue
        if path.is_symlink() or not path.is_file():
            raise AdapterError("Native report must be a regular file")
        if path.stat().st_size > MAX_NATIVE_BYTES:
            raise AdapterError("Native report exceeds its byte limit")
        text = path.read_text(encoding="utf-8")
        name = path.name
        try:
            if path.suffix == ".json":
                document = TypeAdapter(JsonValue).validate_json(text)
                text = json.dumps(redactor.json(document), ensure_ascii=False)
            elif path.suffix == ".jsonl":
                text = (
                    "\n".join(
                        json.dumps(
                            redactor.json(TypeAdapter(JsonValue).validate_json(line)),
                            ensure_ascii=False,
                        )
                        for line in text.splitlines()
                        if line.strip()
                    )
                    + "\n"
                )
            else:
                text = redactor.text(text)
        except ValidationError:
            text = redactor.text(text)
            name += ".unparsed.txt"
        data = text.encode()
        total += len(data)
        if total > 3 * 1024 * 1024:
            raise AdapterError("Retained native reports exceed 3 MiB")
        target = reports / name
        with target.open("xb") as destination:
            _ = destination.write(data)
        target.chmod(0o600)


def execute(
    tool: str,
    build: Callable[[RunInputs, Path], list[str]],
    parse: Callable[[Path, RunInputs], dict[str, JsonValue]],
) -> int:
    workspace = Path(os.environ.get("WORKSPACE_DIR", "/workspace"))
    output = workspace / "output"
    output.mkdir(mode=0o700, exist_ok=True)
    result_path = output / "result.json"
    result_path.unlink(missing_ok=True)
    redactor = Redactor()
    try:
        inputs = read_inputs(workspace)
        with tempfile.TemporaryDirectory(prefix=tool + "-", dir=workspace) as scratch:
            native = Path(scratch)
            argv = build(inputs, native)
            secret_path = native / "redaction.json"
            if secret_path.exists():
                secrets = TypeAdapter(list[str]).validate_json(
                    secret_path.read_bytes(), strict=True
                )
                redactor = Redactor(tuple(secrets))
            minutes = int(inputs.choice("max-time", ("5", "1", "10")))
            print(tool + " starting; deadline minutes=" + str(minutes), flush=True)
            try:
                run_process(argv, native, minutes * 60)
                data = parse(native, inputs)
            finally:
                retain_reports(native, output, redactor)
            result: dict[str, JsonValue] = {
                "schema": "radar36.result/v1",
                "status": "partial" if data.get("complete") is False else "ok",
                "summary": (
                    tool + " returned partial coverage. " + str(data.get("coverage", "Review retained diagnostics."))
                    if data.get("complete") is False
                    else tool + " completed. Review observations; this is not proof of complete coverage or absence of vulnerabilities."
                ),
                "project": inputs.project,
                tool: redactor.json(data),
            }
            publish(result_path, result)
        print(tool + " completed; results and reports retained", flush=True)
        return 0
    except (AdapterError, OSError, ValueError, ValidationError, UnicodeError) as error:
        message = (
            str(error)
            if isinstance(error, AdapterError)
            else "Input, execution, or output processing failed"
        )
        message = redactor.text(message)[:2048]
        publish(
            result_path,
            {
                "schema": "radar36.result/v1",
                "status": "error",
                "summary": message,
                tool: {"complete": False, "error": message},
            },
        )
        print(tool + " failed: " + message, flush=True)
        return 1
