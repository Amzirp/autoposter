from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

FREE_FALLBACKS = [
    "openai/gpt-oss-120b:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "qwen/qwen3-next-80b-a3b-instruct:free",
    "google/gemma-4-31b-it:free",
    "nousresearch/hermes-3-llama-3.1-405b:free",
    "openai/gpt-oss-20b:free",
]


@dataclass
class Config:
    bot_token: str
    channel_id: str
    admin_id: int
    api_key: str
    model: str
    projects_dir: str

    @classmethod
    def load(cls) -> "Config":
        model = os.getenv("MODEL", FREE_FALLBACKS[0])
        return cls(
            bot_token=os.getenv("BOT_TOKEN", ""),
            channel_id=os.getenv("CHANNEL_ID", ""),
            admin_id=int(os.getenv("ADMIN_ID", "0")),
            api_key=os.getenv("OPENROUTER_API_KEY", ""),
            model=model,
            projects_dir=os.getenv("PROJECTS_DIR", "."),
        )

    def models_to_try(self) -> list[str]:
        ordered = [self.model] + [m for m in FREE_FALLBACKS if m != self.model]
        return ordered
