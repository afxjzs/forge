"""How forge-bot runs the `claude` CLI: on this host's Max login, the same way forge workers do."""

import os

CLAUDE_BIN = os.getenv("CLAUDE_BIN", "/home/afxjzs/.local/bin/claude")


def claude_env() -> dict[str, str]:
    """Environment for a `claude` subprocess, with ANTHROPIC_API_KEY removed.

    The CLI prefers an API key over its OAuth login, so a key left in the bot's environment
    hijacks every call. On 2026-12-04 a dead key in the forge .env broke every AI path in the
    bot this way. scripts/forge-worker.sh unsets it for the same reason. bot.py warns at
    startup when the key is present, so the override is never silent.
    """
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    return env
