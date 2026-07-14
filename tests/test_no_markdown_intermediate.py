"""破坏性迁移守卫：旧 Markdown 公文成稿链不得复活。"""

from pathlib import Path
import subprocess


REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PATHS = (
    "src/docgen",
    "src/scripts/generate_docx.py",
    "src/scripts/check_sections.py",
    "src/renderers/docx.py",
    "src/renderers/validate.py",
    "skills/docx-export",
    "assets/templates",
)
FORBIDDEN_TEXT = (
    "generate_docx.py",
    "src/docgen",
    "Markdown→DOCX",
    "先形成结构正确的 Markdown 成稿",
    "official-document-drafting",
)
PENDING_DOCUMENTATION = {
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "SUPPORT.md",
    "CLAUDE.md",
    "skills/README.md",
    "skills/document-qa/SKILL.md",
    "skills/ministry-news-daily/SKILL.md",
    "skills/policy-keyword-tracker/SKILL.md",
    "src/adapters/offline/README.md",
    "dist/README.md",
}


def test_old_entrypoints_are_absent() -> None:
    assert [path for path in FORBIDDEN_PATHS if (REPO_ROOT / path).exists()] == []


def test_examples_do_not_ship_official_markdown_drafts() -> None:
    drafts = []
    for path in (REPO_ROOT / "样例").rglob("*.md"):
        if path.name in {"README.md", "task.md", "materials.md"}:
            continue
        if path.name.endswith("-提示词.md") or "raw-materials" in path.parts:
            continue
        drafts.append(path.relative_to(REPO_ROOT).as_posix())
    assert drafts == []


def test_tracked_runtime_text_does_not_reference_old_pipeline() -> None:
    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.splitlines()
    violations: list[str] = []
    for rel in tracked:
        path = REPO_ROOT / rel
        if rel.startswith("docs/superpowers/") or rel == "tests/test_no_markdown_intermediate.py":
            continue
        if rel in PENDING_DOCUMENTATION or rel.startswith("docs/references/"):
            continue
        if path.suffix.lower() in {".docx", ".png", ".jpg", ".jpeg", ".ttf"} or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for marker in FORBIDDEN_TEXT:
            if marker in text:
                violations.append(f"{rel}: {marker}")
    assert violations == []
