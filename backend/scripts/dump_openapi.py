"""Writes the OpenAPI document without running a server.

Used by the web client generator and by the CI drift check (SDP §7.2):
    python -m scripts.dump_openapi ../web/src/api/openapi.json
"""

import json
import sys
from pathlib import Path

from app.main import app


def main() -> None:
    spec = json.dumps(app.openapi(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(spec, encoding="utf-8")
    else:
        sys.stdout.write(spec)


if __name__ == "__main__":
    main()
