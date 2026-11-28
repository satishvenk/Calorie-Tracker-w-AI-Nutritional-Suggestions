"""The agent loop (AGENT_PSEUDOCODE.md section 1), hand-written, no framework.

One user message can mean several model calls: the model asks for tools,
our code runs them and sends the results back, and the model decides
whether it needs more tools or is ready to answer. The loop ends when a
response contains no tool requests.

The reply shown to the user is the text from EVERY response in the turn,
not only the last one. The model often writes what the user needs (e.g. a
disclosure about odd provider text) in the same response as a tool call,
and may then end with an empty final response; keeping only the last
response's text dropped that and could leave the user with no reply.

`messages` is the conversation history in Anthropic's format. The caller
owns it (and, once D5 is built, persists it on the backend); this function
appends to it in place.
"""
import logging
import time
from typing import Any

from app.agent.tools import TOOL_CATALOG, TOOLS, ToolContext, ToolResult
from app.schemas.agent import AgentBlock, AgentTurnResponse, AgentTurnUsage

logger = logging.getLogger(__name__)

# Cap on model calls per user message. A confused model could otherwise
# keep requesting tools, and every call costs money.
MAX_STEPS = 8
MAX_TOKENS = 1024

MAX_STEPS_MESSAGE = "I couldn't finish that in one go. Try a simpler request."
TRUNCATED_MESSAGE = "My reply got cut off. Please try again."
TOOL_FAILED_MESSAGE = "That tool failed. Try once more, or tell the user it isn't working."


async def run_agent_turn(
    *,
    client: Any,
    model: str,
    ctx: ToolContext,
    messages: list[dict[str, Any]],
    user_text: str,
    system_prompt: str,
    max_steps: int = MAX_STEPS,
) -> AgentTurnResponse:
    """Run one user message to completion.

    `client` is an AsyncAnthropic-compatible object (tests pass a fake).
    Returns the model's text from every response in this turn, joined, plus
    the UI blocks collected from tool results. The message history is not
    returned; callers keep it.
    """
    started = time.perf_counter()
    usage = AgentTurnUsage()
    blocks: list[AgentBlock] = []
    reply_parts: list[str] = []

    messages.append({"role": "user", "content": user_text})

    for _ in range(max_steps):
        response = await client.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=[
                {
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            # Stateless API: every call carries the full history plus the
            # tool menu (the definitions of what the model may request).
            messages=messages,
            tools=TOOL_CATALOG,
        )
        usage.steps += 1
        _add_usage(usage, response)

        content = _clean_content(response)
        messages.append({"role": "assistant", "content": content})

        if response.stop_reason == "max_tokens":
            return _finish(usage, started, ctx, "", blocks, error=TRUNCATED_MESSAGE)

        # Text written alongside tool requests is part of the reply too.
        step_text = "".join(b["text"] for b in content if b["type"] == "text").strip()
        if step_text:
            reply_parts.append(step_text)

        tool_requests = [b for b in content if b["type"] == "tool_use"]
        if not tool_requests:
            # No tool requests: the model is done.
            return _finish(usage, started, ctx, "\n\n".join(reply_parts), blocks)

        # Run every tool the model asked for this round (sequentially: the
        # tools share one database session), then send all the results back
        # in ONE user message, each tagged with its tool_use_id.
        results = []
        for request in tool_requests:
            usage.tool_calls += 1
            result = await _run_tool(ctx, request["name"], request["input"])
            _collect_blocks(blocks, result)
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": request["id"],
                    "content": result.content,
                    "is_error": result.is_error,
                }
            )
        messages.append({"role": "user", "content": results})

    # Loop ran out of steps without the model finishing.
    return _finish(usage, started, ctx, "", blocks, error=MAX_STEPS_MESSAGE)


async def _run_tool(ctx: ToolContext, name: str, tool_input: dict[str, Any]) -> ToolResult:
    spec = TOOLS.get(name)
    if spec is None:
        return ToolResult(
            content=f'{{"error": "Unknown tool: {name}"}}', is_error=True
        )
    try:
        return await spec.handler(ctx, tool_input or {})
    except Exception:
        # Unexpected failure (provider down, bug). Keep the session usable
        # and tell the model generically; details go to the logs.
        logger.exception("agent tool %s failed", name)
        try:
            await ctx.db.rollback()
        except Exception:
            logger.exception("rollback after tool failure failed")
        return ToolResult(content=f'{{"error": "{TOOL_FAILED_MESSAGE}"}}', is_error=True)


def _collect_blocks(blocks: list[AgentBlock], result: ToolResult) -> None:
    # A card created earlier in this same turn and then replaced is dead:
    # don't send it to the app.
    if result.replaced_preview_id:
        blocks[:] = [
            b for b in blocks if b.data.preview_id != result.replaced_preview_id
        ]
    blocks.extend(result.blocks)


def _clean_content(response: Any) -> list[dict[str, Any]]:
    """Convert the response's content blocks to plain dicts with only the
    fields the API accepts back, so history is storable and re-sendable."""
    cleaned = []
    for block in response.content:
        if block.type == "text":
            cleaned.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            cleaned.append(
                {
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                }
            )
    return cleaned


def _add_usage(usage: AgentTurnUsage, response: Any) -> None:
    u = getattr(response, "usage", None)
    if u is None:
        return
    usage.input_tokens += getattr(u, "input_tokens", 0) or 0
    usage.output_tokens += getattr(u, "output_tokens", 0) or 0
    usage.cache_read_tokens += getattr(u, "cache_read_input_tokens", 0) or 0
    usage.cache_creation_tokens += getattr(u, "cache_creation_input_tokens", 0) or 0


def _finish(
    usage: AgentTurnUsage,
    started: float,
    ctx: ToolContext,
    text: str,
    blocks: list[AgentBlock],
    error: str | None = None,
) -> AgentTurnResponse:
    usage.latency_ms = round((time.perf_counter() - started) * 1000, 1)
    logger.info(
        "agent_turn conversation=%s steps=%d tool_calls=%d in_tokens=%d out_tokens=%d "
        "cache_read=%d latency_ms=%.0f error=%s",
        ctx.conversation_id,
        usage.steps,
        usage.tool_calls,
        usage.input_tokens,
        usage.output_tokens,
        usage.cache_read_tokens,
        usage.latency_ms,
        error,
    )
    return AgentTurnResponse(text=text, blocks=blocks, error=error, usage=usage)
