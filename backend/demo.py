"""Terminal demo of the logging agent:  python demo.py

Plays the part the app will play: it owns the conversation, shows the cards,
and calls approve/reject when the user (never the model) says so.

One-time setup:  createdb calorie_tracker_demo
Needs ANTHROPIC_API_KEY and USDA_API_KEY (environment or .env). Uses its own
local database, never DATABASE_URL. Today's diary is cleared at launch so
every take starts empty.
"""
import asyncio
import logging
import os
import re
import shutil
import tempfile
import textwrap
import uuid
from datetime import date

try:
    import readline  # noqa: F401  (arrow keys and history in input())
except ImportError:
    pass

from anthropic import AsyncAnthropic
from sqlalchemy import delete
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.agent.loop import run_agent_turn
from app.agent.prompt import build_system_prompt
from app.agent.tools import ToolContext
from app.config import settings
from app.database import Base
from app.models import DailyLogEntry, User
from app.services.daily_log_service import DailyLogService
from app.services.preview_service import PreviewError, PreviewService

DEMO_DATABASE_URL = os.environ.get(
    "DEMO_DATABASE_URL", "postgresql+asyncpg://localhost/calorie_tracker_demo"
)
LOG_FILE = os.path.join(tempfile.gettempdir(), "nutritrack_demo.log")
HELP = "Tell me what you ate. Commands: approve 1 2 3 | reject 4 | diary | quit"

# A command is approve/reject followed by card numbers and nothing else.
# "reject the oatmeal, it was a packet" is chat and goes to the model.
COMMAND = re.compile(r"(approve|reject)((?:[\s,]+\d+)+)", re.IGNORECASE)


class RedactingFormatter(logging.Formatter):
    """HTTP errors can include the request URL, and USDA's URL has the key."""

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        for secret in (settings.usda_api_key, settings.anthropic_api_key):
            if secret:
                text = text.replace(secret, "[key]")
        return text


def check_setup() -> None:
    url = make_url(DEMO_DATABASE_URL)
    if url.host not in ("localhost", "127.0.0.1", "::1") or not (
        url.database or ""
    ).endswith("_demo"):
        raise SystemExit(
            "DEMO_DATABASE_URL must be a local database whose name ends in '_demo'."
        )
    for name in ("anthropic_api_key", "usda_api_key"):
        if not getattr(settings, name):
            raise SystemExit(f"{name.upper()} is not set.")
    handler = logging.FileHandler(LOG_FILE)  # keeps tracebacks off the screen
    handler.setFormatter(RedactingFormatter("%(levelname)s %(message)s"))
    logging.basicConfig(level=logging.WARNING, handlers=[handler])


async def prepare_database(engine, sessions, today: date) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with sessions() as db:
        if await db.get(User, settings.default_user_id) is None:
            db.add(User(id=settings.default_user_id))
        await db.execute(
            delete(DailyLogEntry).where(
                DailyLogEntry.user_id == settings.default_user_id,
                DailyLogEntry.date == today,
            )
        )
        await db.commit()


def repair_history(messages: list[dict]) -> None:
    """Keep the history valid for the next API call.

    A reply cut off mid tool request leaves a request with no result, and an
    empty final reply leaves a message with no content. The API rejects both.
    """
    if not messages or messages[-1]["role"] != "assistant":
        return
    content = messages[-1]["content"]
    if not content:
        messages.pop()
        return
    unanswered = [b["id"] for b in content if b["type"] == "tool_use"]
    if unanswered:
        messages.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": '{"error": "Cut off before this tool ran."}',
                        "is_error": True,
                    }
                    for tool_id in unanswered
                ],
            }
        )


def wrap(text: str, indent: str = "") -> str:
    """Wrap at word boundaries and drop the bold marks a terminal can't show."""
    width = shutil.get_terminal_size().columns - 1
    return "\n".join(
        textwrap.fill(line, width, subsequent_indent=indent)
        for line in text.replace("**", "").split("\n")
    )


def print_card(number: int, card) -> None:
    amount = f"{card.amount_g:g} g"
    if card.portion_label:
        amount = f"{card.portion_quantity:g} x {card.portion_label} ({amount})"
    print("\n" + wrap(f"  [{number}] {card.food_name}", indent=" " * 6))
    print(f"      Brand:    {card.brand or '-'}")
    print(f"      Amount:   {amount}")
    print(f"      Meal:     {card.meal_type}, {card.date}")
    print(f"      Calories: {card.nutrition['calories']:.0f} kcal")


async def decide(sessions, cards: list[str], action: str, numbers: list[int]) -> None:
    for number in numbers:
        if not 1 <= number <= len(cards):
            print(f"  There is no card {number}.")
            continue
        async with sessions() as db:
            service = PreviewService(db)
            try:
                if action == "approve":
                    outcome = await service.approve(cards[number - 1])
                    done = "was already logged" if outcome.already_completed else "logged"
                else:
                    await service.reject(cards[number - 1])
                    done = "rejected"
            except PreviewError as e:
                print(f"  Card {number}: {e.message}")
            else:
                print(f"  Card {number} {done}.")


async def print_diary(sessions, today: date) -> None:
    # A new session, so this is what Postgres has saved and not a cached copy.
    async with sessions() as db:
        day = await DailyLogService(db).get_day(today)
    print(f"\n  Diary for {today.isoformat()} (read from Postgres)")
    for block in day.blocks:
        print(f"  {block.meal_type.value.capitalize()}")
        for i in block.ingredients:
            print(f"    #{i.id:<4} {i.food_name}  {i.amount_g:g} g  {i.calories or 0:.0f} kcal")
        if not block.ingredients:
            print("    (empty)")
    print(f"  Total: {day.totals.calories:.0f} kcal")


async def run(client, sessions, today: date) -> list[dict]:
    # What stays alive across turns.
    conversation_id = str(uuid.uuid4())  # get_preview only finds this conversation's cards
    messages: list[dict] = []  # holds every preview_id, inside the tool results
    cards: list[str] = []  # card N is cards[N - 1]; numbers are never reused

    print(HELP)
    while True:
        try:
            line = input("\nyou> ").strip()
        except EOFError:
            break
        if not line:
            continue
        if line.lower() in ("quit", "exit"):
            break
        if line.lower() == "diary":
            await print_diary(sessions, today)
            continue
        if command := COMMAND.fullmatch(line):
            numbers = [int(n) for n in re.findall(r"\d+", command[2])]
            await decide(sessions, cards, command[1].lower(), numbers)
            continue

        try:
            async with sessions() as db:
                response = await run_agent_turn(
                    client=client,
                    model=settings.claude_model,
                    ctx=ToolContext(db=db, conversation_id=conversation_id),
                    messages=messages,
                    user_text=line,
                    system_prompt=build_system_prompt(today),
                )
        except Exception as e:
            # Name only: the message could contain a URL or a key.
            print(f"\nagent> That turn failed ({type(e).__name__}). Please try again.")
            print(f"       Details are in {LOG_FILE}")
            logging.error("turn failed", exc_info=True)
            continue
        finally:
            repair_history(messages)

        print("\n" + wrap(f"agent> {response.error or response.text}"))
        for block in response.blocks:
            cards.append(block.data.preview_id)
            print_card(len(cards), block.data)
    return messages


async def main() -> None:
    check_setup()
    today = date.today()
    engine = create_async_engine(DEMO_DATABASE_URL)
    sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    try:
        await prepare_database(engine, sessions, today)
        await run(AsyncAnthropic(api_key=settings.anthropic_api_key), sessions, today)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print()
