# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import json
import logging

import pytest

from fakes import FakeSession, Harness, delta, idle, prompt_params

PROMPT = "SENTINEL-PROMPT-TEXT"


async def test_second_turn_resumes_the_first_turns_conversation() -> None:
    session = FakeSession(script=[delta("noted"), idle()])
    harness = Harness(session)
    first_id = await harness.new_session()
    await harness.call("session/prompt", prompt_params(first_id, "remember 42"))
    harness.client.known_sessions[first_id] = session

    second_id = await harness.new_session(resumeSessionId=first_id)
    await harness.call("session/prompt", prompt_params(second_id, "what number?"))

    assert second_id == first_id
    assert session.prompts == ["remember 42", "what number?"]
    results = [c for c in harness.writer.chunks() if c["type"] == "result"]
    assert "resumed" not in results[0]
    assert results[1]["resumed"] is True
    assert results[1]["sessionId"] == first_id


async def test_unknown_id_then_fresh_session_works() -> None:
    harness = Harness()
    stub_id = await harness.new_session(resumeSessionId="does-not-exist")

    await harness.call("session/prompt", prompt_params(stub_id))
    fresh_id = await harness.new_session()
    await harness.call("session/prompt", prompt_params(fresh_id))

    results = [c for c in harness.writer.chunks() if c["type"] == "result"]
    assert results[0]["sessionNotFound"] is True
    assert harness.client.session.prompts == ["do it"]
    assert "sessionNotFound" not in results[1]
    assert results[1]["sessionId"] == fresh_id


async def test_resume_flows_keep_prompts_out_of_output_and_logs(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    harness = Harness(FakeSession(script=[idle()]))
    harness.client.known_sessions["old-1"] = harness.client.session
    resumed_id = await harness.new_session(resumeSessionId="old-1")
    stub_id = await harness.new_session(resumeSessionId="gone")

    await harness.call("session/prompt", prompt_params(resumed_id, PROMPT))
    await harness.call("session/prompt", prompt_params(stub_id, PROMPT))

    captured = capsys.readouterr()
    assert PROMPT not in captured.out + captured.err + caplog.text
    assert PROMPT not in json.dumps(harness.writer.messages)
