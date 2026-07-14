"""结构模型直达 OfficeCLI DOCX 的公共 CLI。"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import BinaryIO, Iterator, Sequence, TextIO

from .adapter import OfficeCliAdapter
from .compatibility import CompatibilityError, create_officecli_adapter
from .models import DocumentModel, ModelError
from .planner import plan_document
from .profiles import ExportProfile, ProfileError, load_export_profile
from .qa import QaReport, run_qa
from .runner import OfficeCliError, OfficeCliProcess, locate_officecli
from .templates import TemplateError, resolve_template


REPO_ROOT = Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="使用 OfficeCLI 生成或检查中文公文 DOCX。")
    parser.add_argument("--doc-type", required=True, help="文种 id、中文名或 alias")
    parser.add_argument("--output", type=Path, help="生成模式的 DOCX 输出路径")
    parser.add_argument("--check", dest="check_path", type=Path, help="只检查已有 DOCX")
    parser.add_argument("--officecli-bin", type=Path, help="OfficeCLI 可执行文件")
    parser.add_argument("--base-dir", type=Path, default=Path.cwd(), help="本地素材允许根目录")
    parser.add_argument("--visual", action="store_true", help="在报告中要求后续视觉核验")
    parser.add_argument("--json", action="store_true", help="输出机器可解析 JSON 报告")
    return parser


def read_json_input(stream: BinaryIO) -> dict[str, object]:
    payload = json.loads(stream.read().decode("utf-8-sig"))
    if not isinstance(payload, dict):
        raise ModelError("stdin 顶层必须是 JSON 对象")
    return payload


@contextmanager
def transactional_output(output: Path) -> Iterator[Path]:
    output.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        prefix=f".{output.stem}.",
        suffix=".tmp.docx",
        dir=output.parent,
        delete=False,
    )
    temp_path = Path(handle.name)
    handle.close()
    temp_path.unlink()
    try:
        yield temp_path
    finally:
        if temp_path.exists():
            temp_path.unlink()


def generate_document(
    runner: OfficeCliAdapter,
    model: DocumentModel,
    profile: ExportProfile,
    output: Path,
    *,
    visual: bool,
) -> QaReport:
    if model.doc_type != profile.doc_type:
        raise ModelError(f"stdin 文种 {model.doc_type} 与 --doc-type {profile.doc_type} 不一致")
    with transactional_output(output) as temp_docx:
        if profile.template == "generic":
            runner.create(temp_docx, locale="zh-CN")
        else:
            template = resolve_template(profile.template, REPO_ROOT)
            shutil.copyfile(template.docx_path, temp_docx)
        runner.open(temp_docx)
        try:
            runner.batch(temp_docx, plan_document(model, profile))
        finally:
            runner.close(temp_docx)
        report = run_qa(runner, temp_docx, profile, visual=visual)
        report.require_pass()
        runner.close(temp_docx)
        os.replace(temp_docx, output)
    return report


def main(
    argv: Sequence[str] | None = None,
    *,
    stdin: BinaryIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    input_stream = stdin or sys.stdin.buffer
    output_stream = stdout or sys.stdout
    error_stream = stderr or sys.stderr
    try:
        args = build_parser().parse_args(argv)
        if bool(args.output) == bool(args.check_path):
            raise ModelError("必须且只能指定 --output 或 --check")
        executable = locate_officecli(args.officecli_bin)
        process = OfficeCliProcess(executable)
        runner = create_officecli_adapter(
            process,
            REPO_ROOT / "assets" / "officecli-compatibility.toml",
        )
        version = runner.version
        if args.check_path:
            profile = load_export_profile(args.doc_type, REPO_ROOT)
            report = run_qa(runner, args.check_path, profile, visual=args.visual)
            report.require_pass()
            delivered = args.check_path
        else:
            model = DocumentModel.from_mapping(read_json_input(input_stream), args.base_dir)
            profile = load_export_profile(
                args.doc_type,
                REPO_ROOT,
                font_profile=model.font_profile,
                layout_profile=model.layout_profile,
            )
            report = generate_document(
                runner,
                model,
                profile,
                args.output,
                visual=args.visual,
            )
            delivered = args.output
        if args.json:
            payload = report.to_mapping() | {
                "officecli_version": ".".join(str(part) for part in version),
                "path": str(delivered.resolve()),
            }
            output_stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        else:
            output_stream.write(f"[OK] OfficeCLI DOCX 已通过检查：{delivered}\n")
        return 0
    except (
        OfficeCliError,
        CompatibilityError,
        ModelError,
        ProfileError,
        TemplateError,
        json.JSONDecodeError,
        OSError,
        ValueError,
    ) as exc:
        error_stream.write(f"[ERROR] {exc}\n")
        return 2
