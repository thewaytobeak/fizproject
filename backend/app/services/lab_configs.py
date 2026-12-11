"""Lab YAML config loading (labs are config-driven — adding a lab requires no code changes)."""
from functools import lru_cache
from pathlib import Path

import yaml

from app.config import get_settings

LAB_KEYS_COLOR = {"measurement": "orange", "calc": "yellow", "text": "yellow", "image": "yellow"}


@lru_cache
def labs_dir() -> Path:
    p = Path(get_settings().labs_dir)
    if not p.exists():
        p = Path(__file__).resolve().parent.parent / "labs"
    return p


@lru_cache
def conclusions_requirements() -> dict:
    path = labs_dir() / "conclusions_requirements.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@lru_cache
def get_lab_config(lab_number: int) -> dict | None:
    path = labs_dir() / f"lab_{lab_number}.yaml"
    if not path.exists():
        return None
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@lru_cache
def get_lab_samples(lab_number: int) -> dict | None:
    path = labs_dir() / f"lab_{lab_number}_samples.yaml"
    if not path.exists():
        return None
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def lab_meta_for_db() -> list[dict]:
    """(number, title, is_active) triples for the `labs` table seed."""
    out = []
    for n in range(1, 10):
        cfg = get_lab_config(n)
        if cfg is None:
            continue
        out.append(
            {
                "number": n,
                "title": cfg["lab"]["title"],
                "slug": f"lab-{n}",
                "is_active": bool(cfg["lab"].get("enabled", False)),
                "config_path": f"labs/lab_{n}.yaml",
                "description": cfg["lab"].get("description"),
            }
        )
    return out


def fields_of(config: dict) -> list[dict]:
    return list(config.get("fields", []))


def field_map(config: dict) -> dict[str, dict]:
    return {f["key"]: f for f in fields_of(config)}
