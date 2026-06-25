from __future__ import annotations

import os

EXCLUDE_DIRS = {
    "node_modules", "target", "dist", "build", "release", "__pycache__",
    ".git", ".venv", "venv", ".vite", "obj", "bin", ".idea", ".vs", "images",
}
SOURCE_EXT = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".cs",
    ".html", ".css", ".vue", ".rb", ".php", ".c", ".cpp", ".h",
}
README_MAX = 4000
FILE_MAX = 1400
MAX_SOURCE_FILES = 3


def read_readme(project_dir: str) -> str:
    for name in os.listdir(project_dir):
        if name.lower() in ("readme.md", "readme.txt", "readme"):
            with open(os.path.join(project_dir, name), encoding="utf-8", errors="ignore") as f:
                return f.read()[:README_MAX]
    return ""


def file_tree(project_dir: str, limit: int = 40) -> list[str]:
    paths = []
    for base, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in files:
            rel = os.path.relpath(os.path.join(base, f), project_dir)
            paths.append(rel.replace("\\", "/"))
            if len(paths) >= limit:
                return paths
    return paths


def sample_sources(project_dir: str) -> list[tuple[str, str]]:
    candidates: list[str] = []
    for base, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in files:
            if os.path.splitext(f)[1] in SOURCE_EXT:
                candidates.append(os.path.join(base, f))

    def score(path: str) -> int:
        name = os.path.basename(path).lower()
        if name.startswith(("main.", "index.", "app.")):
            return 0
        return 1

    candidates.sort(key=score)
    out = []
    for path in candidates[:MAX_SOURCE_FILES]:
        with open(path, encoding="utf-8", errors="ignore") as f:
            out.append((os.path.relpath(path, project_dir), f.read()[:FILE_MAX]))
    return out


def build_context(project_dir: str) -> str:
    name = os.path.basename(os.path.normpath(project_dir))
    readme = read_readme(project_dir)
    tree = file_tree(project_dir)
    sources = sample_sources(project_dir)

    parts = [f"PROJECT NAME: {name}", ""]
    if readme:
        parts += ["README:", readme, ""]
    parts += ["FILE TREE:", "\n".join(tree), ""]
    for rel, code in sources:
        parts += [f"FILE {rel}:", code, ""]
    return "\n".join(parts)
