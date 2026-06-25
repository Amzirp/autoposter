from __future__ import annotations

import os
import zipfile

EXCLUDE_DIRS = {
    "node_modules", "target", "dist", "build", "release", "__pycache__",
    ".git", ".venv", "venv", ".vite", "obj", "bin", ".idea", ".vs",
}
EXCLUDE_FILES = {".env", "bot.db"}
EXCLUDE_EXT = {".pyc", ".pyo", ".exe", ".log"}


def zip_project(project_dir: str, out_dir: str) -> str:
    name = os.path.basename(os.path.normpath(project_dir))
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, f"{name}.zip")

    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(project_dir):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for f in files:
                if f in EXCLUDE_FILES or os.path.splitext(f)[1] in EXCLUDE_EXT:
                    continue
                full = os.path.join(base, f)
                rel = os.path.relpath(full, project_dir)
                zf.write(full, os.path.join(name, rel))
    return dest
