"""Eval cases. One JSON file per case in evals/cases/. Cases are immutable:
changing one means a new case id (optionally pointing back at the one it
replaces with `replaces`), so old runs always still make sense."""
import json
from dataclasses import dataclass, field
from pathlib import Path

CASES_DIR = Path(__file__).resolve().parent / "cases"


@dataclass(frozen=True)
class Case:
    id: str
    description: str
    user_text: str
    checks: list[dict]
    provider_mode: str = "normal"
    # Gate: {"min_pass_rate": 0.8} or {"max_failures": 0} (D8).
    gate: dict = field(default_factory=lambda: {"min_pass_rate": 0.8})
    replaces: str | None = None


def load_cases(directory: Path = CASES_DIR) -> list[Case]:
    cases = []
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text())
        if data["id"] != path.stem:
            raise ValueError(f"case id {data['id']!r} must match file name {path.name}")
        cases.append(Case(**data))
    return cases
