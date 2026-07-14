"""OfficeCLI 专用 DOCX 模板的清单、完整性校验与重建入口。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile
import tomllib
from typing import Mapping, Sequence

from .adapter import OfficeCliAdapter
from .compatibility import CompatibilityError, create_officecli_adapter
from .runner import OfficeCliError, OfficeCliProcess, locate_officecli


TEMPLATE_KINDS = ("letter", "order", "minutes")


class TemplateError(ValueError):
    """专用模板缺失、清单无效或内容被篡改。"""


@dataclass(frozen=True)
class TemplateInfo:
    kind: str
    batch_path: Path
    docx_path: Path
    officecli_version: str
    sha256: str


def template_dir(repo_root: Path | None = None) -> Path:
    root = repo_root or Path(__file__).resolve().parents[2]
    return root / "assets" / "officecli-templates"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_template_manifest(repo_root: Path | None = None) -> dict[str, TemplateInfo]:
    directory = template_dir(repo_root)
    manifest_path = directory / "manifest.toml"
    if not manifest_path.is_file():
        raise TemplateError(f"缺少 OfficeCLI 模板清单：{manifest_path}")
    with manifest_path.open("rb") as handle:
        raw = tomllib.load(handle)
    templates = raw.get("templates")
    if not isinstance(templates, Mapping):
        raise TemplateError("OfficeCLI 模板清单缺少 templates")

    result: dict[str, TemplateInfo] = {}
    for kind, value in templates.items():
        if kind not in TEMPLATE_KINDS or not isinstance(value, Mapping):
            raise TemplateError(f"未知 OfficeCLI 模板：{kind}")
        batch_path = _manifest_path(directory, value, "batch")
        docx_path = _manifest_path(directory, value, "docx")
        version = _manifest_string(value, "officecli_version")
        digest = _manifest_string(value, "sha256")
        result[kind] = TemplateInfo(kind, batch_path, docx_path, version, digest)
    return result


def resolve_template(kind: str, repo_root: Path | None = None) -> TemplateInfo:
    if kind not in TEMPLATE_KINDS:
        raise TemplateError(f"未知 OfficeCLI 模板：{kind}")
    manifest = load_template_manifest(repo_root)
    item = manifest.get(kind)
    if item is None:
        raise TemplateError(f"模板清单缺少 OfficeCLI 模板：{kind}")
    if not item.batch_path.is_file() or not item.docx_path.is_file():
        raise TemplateError(f"OfficeCLI 模板文件缺失：{kind}")
    actual = sha256(item.docx_path)
    if actual != item.sha256:
        raise TemplateError(f"OfficeCLI 模板校验和不匹配：{kind}")
    return item


def rebuild_templates(runner: OfficeCliAdapter, repo_root: Path | None = None) -> dict[str, TemplateInfo]:
    directory = template_dir(repo_root)
    directory.mkdir(parents=True, exist_ok=True)
    version = ".".join(str(part) for part in runner.version)
    entries: dict[str, TemplateInfo] = {}
    for kind in TEMPLATE_KINDS:
        batch_path = directory / f"{kind}.batch.json"
        operations = _load_batch(batch_path)
        target = directory / f"{kind}.docx"
        handle = tempfile.NamedTemporaryFile(
            prefix=f".{kind}.", suffix=".tmp.docx", dir=directory, delete=False
        )
        temporary = Path(handle.name)
        handle.close()
        temporary.unlink()
        try:
            runner.create(temporary, locale="zh-CN")
            runner.open(temporary)
            try:
                runner.batch(temporary, operations)
            finally:
                runner.close(temporary)
            runner.validate(temporary)
            runner.close(temporary)
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()
        entries[kind] = TemplateInfo(kind, batch_path, target, version, sha256(target))
    _write_manifest(directory / "manifest.toml", entries)
    return entries


def _load_batch(path: Path) -> list[Mapping[str, object]]:
    if not path.is_file():
        raise TemplateError(f"缺少 OfficeCLI 模板 batch：{path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or any(not isinstance(item, Mapping) for item in raw):
        raise TemplateError(f"OfficeCLI 模板 batch 必须是操作数组：{path}")
    return raw


def _manifest_path(directory: Path, raw: Mapping[str, object], key: str) -> Path:
    relative = Path(_manifest_string(raw, key))
    if relative.is_absolute() or ".." in relative.parts:
        raise TemplateError(f"模板清单字段 {key} 必须是目录内相对路径")
    resolved = (directory / relative).resolve()
    try:
        resolved.relative_to(directory.resolve())
    except ValueError as exc:
        raise TemplateError(f"模板清单字段 {key} 越出模板目录") from exc
    return resolved


def _manifest_string(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value:
        raise TemplateError(f"模板清单字段 {key} 必须是非空字符串")
    return value


def _write_manifest(path: Path, entries: Mapping[str, TemplateInfo]) -> None:
    lines = ["# 由 python -m src.officecli_export.templates --rebuild 生成，请勿手工改哈希。", ""]
    for kind in TEMPLATE_KINDS:
        item = entries[kind]
        lines.extend(
            [
                f"[templates.{kind}]",
                f'batch = "{item.batch_path.name}"',
                f'docx = "{item.docx_path.name}"',
                f'officecli_version = "{item.officecli_version}"',
                f'sha256 = "{item.sha256}"',
                "",
            ]
        )
    temporary = path.with_suffix(".tmp")
    temporary.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="重建 OfficeCLI 专用 DOCX 模板。")
    parser.add_argument("--rebuild", action="store_true", required=True)
    parser.add_argument("--officecli-bin", type=Path)
    args = parser.parse_args(argv)
    try:
        root = Path(__file__).resolve().parents[2]
        process = OfficeCliProcess(locate_officecli(args.officecli_bin))
        runner = create_officecli_adapter(
            process,
            root / "assets" / "officecli-compatibility.toml",
        )
        entries = rebuild_templates(runner)
        for kind, item in entries.items():
            print(f"[OK] {kind}: {item.docx_path} ({item.sha256})")
        return 0
    except (
        CompatibilityError,
        OfficeCliError,
        TemplateError,
        OSError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"[ERROR] {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
