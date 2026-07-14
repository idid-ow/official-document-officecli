#!/usr/bin/env python3
"""在线 skill 产物构建脚本。

功能说明：
- 从 `prompts/` 主源生成在线 skill 场景所需的正式产物。
- 同步更新仓库根目录的 `SKILL.md`、`dist/skill/agents/openai.yaml`，以及 `dist/skill/` 下的构建产物。
- 可通过 `--check` 检查当前产物是否与主源规则保持同步。

主要产物：
- `SKILL.md`
- `dist/skill/agents/openai.yaml`
- `dist/skill/SKILL.md`
- `dist/skill/agents/openai.yaml`

适用场景：
- Codex
- agents
- Claude Code 等兼容 skill / agent 入口的在线宿主

Author: official-document-drafting maintainers
"""

from __future__ import annotations

import argparse
import pathlib
import sys


__author__ = "official-document-drafting maintainers"
__maintainer__ = "official-document-drafting maintainers"


REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adapters.shared import (  # noqa: E402
    DIST_DIR,
    ROOT_SKILL_PATH,
    REPO_ROOT,
    BuildContent,
    Profile,
    DocType,
    build_skill_references,
    build_template_outputs,
    load_doc_types,
    load_profile,
    render_agent_yaml,
    render_skill_markdown,
    render_skill_markdown_reference_mode,
    read_build_content,
    write_build_content,
)


DIST_SKILL_DIR = DIST_DIR / "skill"
DIST_SKILL_PATH = DIST_SKILL_DIR / "SKILL.md"
DIST_AGENT_PATH = DIST_SKILL_DIR / "agents" / "openai.yaml"


def _runtime_resources() -> list[pathlib.Path]:
    patterns = (
        "src/officecli_export/*.py",
        "prompts/doc-types/*/meta.toml",
        "prompts/font-profiles/*.toml",
        "prompts/layout-profiles/*.toml",
        "prompts/qa-profiles/*.toml",
        "assets/officecli-templates/*",
    )
    resources = [path for pattern in patterns for path in REPO_ROOT.glob(pattern) if path.is_file()]
    resources.extend(
        [
            REPO_ROOT / "assets" / "fonts" / "catalog.toml",
            REPO_ROOT / "prompts" / "core" / "fallback-template.md",
            REPO_ROOT / "scripts" / "verify_officecli_visual.ps1",
        ]
    )
    return sorted(set(resources))


def build_targets(profile: Profile, doc_types: list[DocType]) -> dict[pathlib.Path, BuildContent]:
    """构建本 profile 下所有由 prompts/ 主源生成的产物（路径 -> 期望内容）。

    既用于写盘，也用于 `--check` 和同步测试。覆盖：
    - 仓库根 SKILL.md（指向 prompts/ 的开发入口，配合整 repo 安装）；
    - dist/skill/ 自包含 references 模式 skill 包（SKILL.md 指向 references/、references/* 由主源编译、agent 接口）；
    - assets/templates/ 下所有模板。
    确保它们都不会脱离主源悄悄漂移。
    """
    targets: dict[pathlib.Path, BuildContent] = {
        ROOT_SKILL_PATH: render_skill_markdown(profile, doc_types),
        DIST_SKILL_PATH: render_skill_markdown_reference_mode(profile, doc_types),
        DIST_AGENT_PATH: render_agent_yaml(profile),
    }
    for rel_path, content in build_skill_references(profile, doc_types).items():
        targets[DIST_SKILL_DIR / rel_path] = content
    for source in _runtime_resources():
        targets[DIST_SKILL_DIR / source.relative_to(REPO_ROOT)] = read_build_content(source)
    targets.update(build_template_outputs(doc_types, profile.default_template))
    return targets


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="从 prompts/ 主源生成 skill 产物。")
    parser.add_argument("--profile", default="default", help="profile 名称，默认 default")
    parser.add_argument("--check", action="store_true", help="只检查产物是否与当前主源同步")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    profile = load_profile(args.profile)
    doc_types = load_doc_types()
    targets = build_targets(profile, doc_types)

    if args.check:
        mismatched: list[pathlib.Path] = []
        for path, expected in targets.items():
            actual = path.read_bytes() if isinstance(expected, bytes) and path.exists() else None
            if isinstance(expected, str) and path.exists():
                actual = path.read_text(encoding="utf-8")
            if actual != expected:
                mismatched.append(path)
        if mismatched:
            print("[ERROR] 以下文件未与 prompts/ 主源同步：", file=sys.stderr)
            for path in mismatched:
                print(f"- {path}", file=sys.stderr)
            return 1
        print(f"[OK] skill 产物已与 prompts/ 主源同步（共 {len(targets)} 个文件）。")
        return 0

    for path, content in targets.items():
        write_build_content(path, content)

    print(f"[OK] 已生成 {len(targets)} 个产物，包含 SKILL.md、agent 接口、dist 副本和 assets/templates/。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
