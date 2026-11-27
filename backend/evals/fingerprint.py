"""Config identity for evals (DECISIONS.md D8).

A config's id is a hash of everything that can change what the agent does:
the model, the settings sent with each API call, the system prompt, the tool
schemas, the code, the frozen world and the judge. Two runs share a config
id only when every part is identical. The git commit is deliberately NOT a
part: most commits don't change behavior, so it is stored on the run instead.
"""
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from app.agent.loop import MAX_TOKENS
from app.agent.prompt import build_system_prompt
from app.agent.tools import TOOL_CATALOG

BACKEND_ROOT = Path(__file__).resolve().parents[1]

# The date the model is told it is. Pinned so the prompt hash is stable.
PINNED_DATE = date(2026, 1, 15)

# Code that can change agent behavior. Routers, tests, docs and migrations
# are out. When unsure, include: too many files only creates extra configs
# (visible); too few silently merges different setups (invisible and wrong).
CODE_PATHS = (
    "app/agent",
    "app/services",
    "app/providers",
    "app/models",
    "app/schemas",
    "app/config.py",
)


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code_hash(root: Path = BACKEND_ROOT, paths: tuple[str, ...] = CODE_PATHS) -> str:
    """Hash of the contents (and relative paths) of the behavior-relevant files."""
    hasher = hashlib.sha256()
    for rel in paths:
        target = root / rel
        files = [target] if target.is_file() else sorted(target.rglob("*.py"))
        for file in files:
            if "__pycache__" in file.parts:
                continue
            hasher.update(str(file.relative_to(root)).encode("utf-8"))
            hasher.update(b"\0")
            hasher.update(file.read_bytes())
            hasher.update(b"\0")
    return hasher.hexdigest()


def prompt_hash() -> str:
    return sha256_text(build_system_prompt(PINNED_DATE))


def tools_hash() -> str:
    return sha256_text(canonical(TOOL_CATALOG))


def api_settings() -> dict:
    """Everything sent with each API call except the messages (and the
    prompt and tools, which have their own hashes)."""
    return {"max_tokens": MAX_TOKENS, "system_cache_control": "ephemeral"}


@dataclass(frozen=True)
class EvalSetup:
    model: str
    settings: dict
    prompt_hash: str
    tools_hash: str
    code_hash: str
    world_version: str
    judge_hash: str

    @property
    def config_id(self) -> str:
        return sha256_text(canonical(asdict(self)))


def build_setup(*, model: str, world_version: str, judge_hash: str) -> EvalSetup:
    return EvalSetup(
        model=model,
        settings=api_settings(),
        prompt_hash=prompt_hash(),
        tools_hash=tools_hash(),
        code_hash=code_hash(),
        world_version=world_version,
        judge_hash=judge_hash,
    )
