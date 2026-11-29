from __future__ import annotations

import os
import resource
import sys


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Missing scanner command")
    limit = 256 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    os.execvpe(sys.argv[1], sys.argv[1:], os.environ)


if __name__ == "__main__":
    main()
