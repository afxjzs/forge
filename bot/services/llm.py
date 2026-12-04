"""One-shot Claude calls for forge-bot, through the `claude` CLI on the Max login. No fallbacks."""

import asyncio
import json
import logging

from config import LLM_MODEL
from services.claude_cli import CLAUDE_BIN, claude_env

logger = logging.getLogger("forge-bot.llm")


async def ask_claude(prompt: str, system: str = "", model: str = LLM_MODEL) -> str:
    """Send one prompt to Claude (no tools, no saved session) and return the reply text.

    Raises RuntimeError carrying the CLI's reason on any failure. NEVER silently fails.
    """
    cmd = [CLAUDE_BIN, "-p", "--output-format", "json", "--model", model, "--tools", "", "--no-session-persistence"]
    if system:
        cmd += ["--system-prompt", system]
    cmd.append(prompt)

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=claude_env(),
    )
    stdout, stderr = await proc.communicate()
    err = stderr.decode("utf-8", errors="replace").strip()

    try:
        result = json.loads(stdout)
    except json.JSONDecodeError:
        raise RuntimeError(
            f"claude exited {proc.returncode} without a JSON result. "
            f"stderr: {err or '(empty)'} | stdout: {stdout[:300]!r}"
        ) from None

    if result.get("is_error") or proc.returncode != 0:
        reason = result.get("result") or err or "no detail from the CLI"
        raise RuntimeError(f"Claude call failed (exit {proc.returncode}): {reason}")

    text = result.get("result") or ""
    if not text.strip():
        raise RuntimeError("Claude returned an empty response")
    return text


async def synthesize_specs(project_name: str, questions: list[str], answers: list[str]) -> dict:
    """Synthesize interview Q&A into spec files.

    Returns: {"mvp": "content", "backlog": "content", "context": "content"}
    """
    qa_text = "\n".join(f"Q: {q}\nA: {a}\n" for q, a in zip(questions, answers))

    prompt = f"""You are the forge PM. Based on this interview, write project spec files for "{project_name}".

Interview:
{qa_text}

Write three files. Return as JSON with three keys: "mvp", "backlog", "context".
Each value is the full markdown content for that file.

- mvp: spec/MVP.md — problem, current state, what remains, success criteria
- backlog: spec/BACKLOG.md — prioritized features (P1 active, P2 soon, P3 nice-to-have)
- context: .agent/CONTEXT.md — current project state for workers

Be concise. Reference existing docs rather than duplicating them."""

    text = await ask_claude(prompt, system="You are a technical PM. Output valid JSON only.")

    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        # The model sometimes wraps the JSON in a code fence: take the outermost object.
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
        raise RuntimeError(f"Could not parse specs from Claude response: {text[:200]}")
