"""The Claude Code backend retries a transient failure and gives up at once on anything else."""

import json
import types

import pytest

from fedcast.llm import backend as B

SCHEMA = {"type": "object", "properties": {"x": {"type": "number"}}}


def _patch(monkeypatch, envelopes):
    calls = []

    def run(cmd, **kw):
        calls.append(kw.get("input"))
        env = envelopes[min(len(calls), len(envelopes)) - 1]
        return types.SimpleNamespace(returncode=0, stdout=json.dumps(env), stderr="")

    monkeypatch.setattr(B.subprocess, "run", run)
    monkeypatch.setattr(B.time, "sleep", lambda s: None)
    return calls


def test_an_empty_error_is_retried_and_the_next_answer_is_used(monkeypatch):
    calls = _patch(monkeypatch, [{"is_error": True, "result": None}, {"is_error": False, "structured_output": {"x": 1}}])
    c = B.ClaudeCodeBackend().complete("system", "prompt", SCHEMA)
    assert c.output == {"x": 1}
    assert calls == ["prompt", "prompt"]  # the same question, asked twice


def test_an_overloaded_error_is_retried(monkeypatch):
    calls = _patch(monkeypatch, [{"is_error": True, "result": "API Error: 529 Overloaded"},
                                 {"is_error": False, "structured_output": {"x": 2}}])
    assert B.ClaudeCodeBackend().complete("system", "prompt", SCHEMA).output == {"x": 2}
    assert len(calls) == 2


def test_it_gives_up_after_the_allowed_attempts_and_says_so(monkeypatch):
    calls = _patch(monkeypatch, [{"is_error": True, "result": None, "subtype": "error_during_execution"}])
    with pytest.raises(RuntimeError, match=r"no message \(subtype error_during_execution\) \(after 3 attempts\)"):
        B.ClaudeCodeBackend().complete("system", "prompt", SCHEMA)
    assert len(calls) == 3


def test_an_authentication_error_is_not_retried(monkeypatch):
    calls = _patch(monkeypatch, [{"is_error": True, "result": "Failed to authenticate. API Error: 401 OAuth access token has expired."}])
    with pytest.raises(RuntimeError, match="Failed to authenticate"):
        B.ClaudeCodeBackend().complete("system", "prompt", SCHEMA)
    assert len(calls) == 1
