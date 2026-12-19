# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import json
import subprocess
import sys

from conftest import SpawnProvider
from schema_helpers import load_schema
from test_initialize import initialize_request

CREDENTIAL = "SENTINEL-CREDENTIAL-1234"
PROMPT = "SENTINEL-PROMPT-TEXT"


def assert_json_rpc(lines: list[bytes]) -> None:
    validator = load_schema("ProviderRpcMessage")
    for line in lines:
        validator.validate(json.loads(line))


def test_every_stdout_line_is_json_rpc(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()
    provider.send(initialize_request(1))
    provider.send({"jsonrpc": "2.0", "id": 2, "method": "nope"})
    provider.send_raw(b"{broken\n")
    provider.close_stdin()

    lines = provider.read_all_stdout()

    assert len(lines) >= 3
    assert_json_rpc(lines)


def test_sentinels_never_reach_stdout_or_stderr(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider(env={"GITHUB_TOKEN": CREDENTIAL})
    request = initialize_request(1)
    request["params"]["credential"] = CREDENTIAL
    request["params"]["prompt"] = PROMPT
    provider.send(request)
    provider.send({"jsonrpc": "2.0", "id": 2, "method": PROMPT})
    provider.send_raw(PROMPT.encode() + b"\n")
    provider.close_stdin()

    lines = provider.read_all_stdout()
    provider.process.wait(timeout=10)

    output = b"".join(lines) + provider.stderr_data
    assert PROMPT.encode() not in output
    assert CREDENTIAL.encode() not in output


def test_startup_failure_keeps_stdout_clean() -> None:
    code = (
        "import archon_copilot.server as s\n"
        "async def boom(*a, **k):\n"
        "    print('library noise')\n"
        "    raise RuntimeError('SENTINEL-PROMPT-TEXT')\n"
        "s.serve = boom\n"
        "import archon_copilot\n"
        "raise SystemExit(archon_copilot.main())\n"
    )

    result = subprocess.run(
        [sys.executable, "-c", code],
        input=b"",
        capture_output=True,
        timeout=30,
        check=False,
    )

    assert result.returncode != 0
    assert result.stdout == b""
    assert b"SENTINEL-PROMPT-TEXT" not in result.stderr
    assert result.stderr
