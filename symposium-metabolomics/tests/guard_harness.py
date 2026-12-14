"""Run scripts/run_limited.py with some of its readers replaced, for tests/test_run_limited.py.

    guard_harness.py '<json>' <script.py> [script args...]

The JSON says what to replace, each key optional:

  free_percent   a number the free-memory reader returns; null makes it fail
  size_bytes     a number the size reader returns
  limit_bytes    a number script_limit_bytes() returns
  unsupported    true makes the platform check fail
  when           a path: free_percent and size_bytes take effect only once it exists; before
                 that the readings are a safe 50% free and 0 bytes
  runtime_fail   true makes preparing the skill's Python environment fail

The skill's Python environment is stood in for by this harness's own Python, so no case builds one.

It runs as a process of its own, so a stop (on Windows, TerminateJobObject) never reaches the
test runner. run_limited.py itself takes no such options.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import run_limited as g  # noqa: E402


def fail(*_):
    raise OSError("reading replaced to fail")


spec = json.loads(sys.argv[1])
when = spec.get("when")


def due():
    return when is None or os.path.exists(when)


if "free_percent" in spec:
    v = spec["free_percent"]
    g.free_percent = fail if v is None else (lambda: float(v) if due() else 50.0)
if "size_bytes" in spec:
    g.script_size_bytes = lambda holder: int(spec["size_bytes"]) if due() else 0
if "limit_bytes" in spec:
    g.script_limit_bytes = lambda: int(spec["limit_bytes"])
if spec.get("runtime_fail"):
    def runtime_fails():
        raise g.runtime.RuntimeUnavailable("prepare its Python environment", "replaced to fail")
    g.runtime_python = runtime_fails
else:
    g.runtime_python = lambda: sys.executable
if spec.get("unsupported"):
    g._platform = fail
sys.exit(g.main(sys.argv[2:]))
