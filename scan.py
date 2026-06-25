import argparse
import os
import sys
import time

from src.config import Config
from src.poster import (
    list_projects,
    load_state,
    make_post_text,
    publish_project,
    save_state,
)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a folder and auto-post new projects")
    parser.add_argument("--dir", default=None, help="projects directory (default from .env)")
    parser.add_argument("--delay", type=float, default=4.0)
    parser.add_argument("--dry-run", action="store_true", help="generate posts but do not publish")
    parser.add_argument("--force", action="store_true", help="ignore the posted-state file")
    args = parser.parse_args()

    cfg = Config.load()
    projects_dir = args.dir or cfg.projects_dir

    if not args.dry_run and (not cfg.bot_token or not cfg.channel_id):
        print("error: BOT_TOKEN and CHANNEL_ID must be set in .env", file=sys.stderr)
        return 1

    posted = set() if args.force else load_state()
    projects = list_projects(projects_dir)
    new = [p for p in projects if os.path.basename(p) not in posted]

    if not new:
        print("nothing new to post")
        return 0

    print(f"found {len(new)} new project(s) in {projects_dir}")

    for project in new:
        name = os.path.basename(project)
        print(f"\n=== {name} ===")
        try:
            text, model = make_post_text(cfg, project)
        except Exception as e:  # noqa: BLE001
            print(f"  skip — LLM failed: {e}")
            continue

        print(f"  generated via {model}:\n")
        print(text)

        if args.dry_run:
            continue

        try:
            res = publish_project(cfg, project, text)
            if res.get("ok"):
                print("  ✓ published")
                posted.add(name)
                save_state(posted)
            else:
                print(f"  ✗ telegram error: {res}")
        except Exception as e:  # noqa: BLE001
            print(f"  ✗ publish failed: {e}")

        time.sleep(args.delay)

    print("\ndone")
    return 0


if __name__ == "__main__":
    sys.exit(main())
