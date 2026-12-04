"""Live end-to-end tests: forge-bot's AI paths against the real `claude` CLI.

Requirements under test:
- A /plan or /review turn gets Claude's real answer, and follow-ups keep the conversation.
- The /newproject interview turns its Q&A into the three spec files.
- Both paths run on this host's Max login. A stale ANTHROPIC_API_KEY left in the
  environment must not hijack auth (2026-12-04: the bot's dead key broke every AI path).
- When Claude fails, the caller gets an exception carrying the CLI's reason, never
  "(no response)" or an error string dressed up as a normal reply.

These need the Max login on this host and spend a few cents, so they are deselected by
default (pytest reports them as "deselected"). Run them with:

    uv run pytest -m live -v
"""

import pytest

from services import llm
from services.claude_relay import ClaudeCodeRelay

pytestmark = pytest.mark.live

MODEL = "claude-sonnet-4-6"
NO_SUCH_MODEL = "claude-no-such-model"


@pytest.fixture(autouse=True)
def stale_api_key(monkeypatch):
    """Every test runs with a dead API key in the environment, as the bot's .env had."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-api03-dead-key-left-in-env")


async def test_relay_turn_returns_claudes_answer(tmp_path):
    relay = ClaudeCodeRelay(str(tmp_path), "planning", model=MODEL)
    reply = await relay.send_message("Reply with exactly the word PONG and nothing else.")
    assert "PONG" in reply


async def test_relay_follow_up_remembers_the_conversation(tmp_path):
    relay = ClaudeCodeRelay(str(tmp_path), "review", model=MODEL)
    await relay.send_message("Remember this code word: BANANA. Reply with exactly: noted")
    reply = await relay.send_message("What was the code word? Reply with just the word.")
    assert "BANANA" in reply.upper()


async def test_relay_failure_raises_with_the_cli_reason(tmp_path):
    relay = ClaudeCodeRelay(str(tmp_path), "planning", model=NO_SUCH_MODEL)
    with pytest.raises(RuntimeError, match=NO_SUCH_MODEL):
        await relay.send_message("hello")


async def test_spec_synthesis_writes_all_three_specs():
    specs = await llm.synthesize_specs(
        "todo-cli",
        ["What problem does this solve, and who is it for?", "What stack?"],
        ["Tracking my own todos from the terminal.", "Python, no database, one JSON file."],
    )
    for name in ("mvp", "backlog", "context"):
        assert isinstance(specs.get(name), str) and specs[name].strip(), f"{name} spec missing or empty"


async def test_llm_failure_raises_with_the_cli_reason():
    with pytest.raises(RuntimeError, match=NO_SUCH_MODEL):
        await llm.ask_claude("hello", model=NO_SUCH_MODEL)
