from __future__ import annotations

import json
import os
import tempfile

from .config import Config
from .extractor import build_context
from .llm import generate_post
from . import packer, telegram

STATE_FILE = "posted.json"

SKIP_DIRS = {"autoposter", "zips", "__pycache__", ".git"}


def load_state(path: str = STATE_FILE) -> set[str]:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_state(posted: set[str], path: str = STATE_FILE) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sorted(posted), f, ensure_ascii=False, indent=2)


def is_project(path: str) -> bool:
    if not os.path.isdir(path):
        return False
    name = os.path.basename(path)
    if name.startswith(".") or name in SKIP_DIRS:
        return False
    return True


def list_projects(projects_dir: str) -> list[str]:
    return [
        os.path.join(projects_dir, n)
        for n in sorted(os.listdir(projects_dir))
        if is_project(os.path.join(projects_dir, n))
    ]


def make_post_text(cfg: Config, project_dir: str) -> tuple[str, str]:
    context = build_context(project_dir)
    return generate_post(cfg.api_key, cfg.models_to_try(), context)


def publish_project(cfg: Config, project_dir: str, text: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = packer.zip_project(project_dir, tmp)
        return telegram.send_document(cfg.bot_token, cfg.channel_id, text, zip_path)
