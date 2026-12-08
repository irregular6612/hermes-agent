"""``agent.codex_turn_timeout`` sets the wall-clock deadline of one codex app-server turn.

A kanban worker on ``openai_runtime: codex_app_server`` is a single turn, so the 600 s default was
its whole run budget (#118486).
"""

from types import SimpleNamespace

import pytest

import hermes_cli.config as config_mod
from agent import codex_runtime
from agent.transports import codex_app_server_session as sess_mod


@pytest.mark.parametrize(
    ("agent_cfg", "expected"),
    [
        ({"codex_turn_timeout": 604800}, 604800.0),
        ({"codex_turn_timeout": 90.5}, 90.5),
        ({}, 600.0),
        ({"codex_turn_timeout": 0}, 600.0),
        ({"codex_turn_timeout": -5}, 600.0),
        ({"codex_turn_timeout": True}, 600.0),
        ({"codex_turn_timeout": "7d"}, 600.0),
        (None, 600.0),
    ],
)
def test_turn_timeout_reads_config_and_falls_back(monkeypatch, agent_cfg, expected):
    monkeypatch.setattr(config_mod, "load_config_readonly", lambda: {"agent": agent_cfg})
    assert codex_runtime._codex_turn_timeout() == expected


def test_unreadable_config_keeps_the_default(monkeypatch):
    def boom():
        raise OSError("config.yaml unreadable")

    monkeypatch.setattr(config_mod, "load_config_readonly", boom)
    assert codex_runtime._codex_turn_timeout() == 600.0


def test_each_turn_passes_the_configured_deadline(monkeypatch):
    seen = []

    class _Session:
        def __init__(self, **_kw):
            pass

        def ensure_started(self):
            return "t1"

        def run_turn(self, **kw):
            seen.append(kw.get("turn_timeout"))
            raise RuntimeError("stop after turn/start")

        def close(self):
            pass

    monkeypatch.setattr(sess_mod, "CodexAppServerSession", _Session)
    monkeypatch.setattr(config_mod, "load_config_readonly", lambda: {"agent": {"codex_turn_timeout": 604800}})
    agent = SimpleNamespace(_codex_session=None, session_cwd="/tmp", tool_progress_callback=None,
                            _cached_system_prompt=None, ephemeral_system_prompt=None, model="gpt-5.5",
                            _interrupt_requested=False, _interrupt_message=None)
    codex_runtime.run_codex_app_server_turn(agent, user_message="hi", original_user_message="hi",
                                            messages=[], effective_task_id="t")
    assert seen == [604800.0]
