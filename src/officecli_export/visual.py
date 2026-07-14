"""通过 OfficeCLI 适配器执行 Word 原生截图与 HTML 诊断。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile
from typing import Sequence, TextIO

from .adapter import OfficeCliAdapter, OfficeCliContractError
from .compatibility import CompatibilityError, create_officecli_adapter
from .runner import OfficeCliError, OfficeCliProcess, locate_officecli


REPO_ROOT = Path(__file__).resolve().parents[2]


class VisualVerificationError(RuntimeError):
    """未能完成 Word 原生分页核验。"""


@dataclass(frozen=True)
class VisualResult:
    backend: str
    output: Path


def render_visual(
    adapter: OfficeCliAdapter,
    source: Path,
    output: Path,
    *,
    page: int = 0,
) -> VisualResult:
    try:
        adapter.screenshot_native(source, output, page)
    except OfficeCliError as native_error:
        html = output.with_suffix(".html")
        try:
            adapter.render_html(source, html)
        except OfficeCliError as html_error:
            guidance = (
                f" {html_error}"
                if isinstance(html_error, OfficeCliContractError)
                else f" {native_error}"
                if isinstance(native_error, OfficeCliContractError)
                else ""
            )
            raise VisualVerificationError(
                "visual_backend=not_visual_verified: native screenshot and HTML diagnostics both failed."
                f"{guidance}"
            ) from html_error
        guidance = f" {native_error}" if isinstance(native_error, OfficeCliContractError) else ""
        raise VisualVerificationError(
            f"visual_backend=html: generated {html}, but native Word pagination was not verified."
            f"{guidance}"
        ) from native_error
    return VisualResult("word", output)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="使用 OfficeCLI 完成 Word 原生视觉核验。")
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--page", type=int, default=0)
    parser.add_argument("--officecli-bin", type=Path)
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    output_stream = stdout or sys.stdout
    error_stream = stderr or sys.stderr
    try:
        args = build_parser().parse_args(argv)
        if not args.file.is_file():
            raise VisualVerificationError(f"visual_backend=not_visual_verified: file not found: {args.file}")
        if args.page < 0:
            raise VisualVerificationError("visual_backend=not_visual_verified: page must be >= 0")
        output = args.output or (
            Path(tempfile.gettempdir()) / f"{args.file.stem}-contact-sheet.png"
        )
        process = OfficeCliProcess(locate_officecli(args.officecli_bin))
        adapter = create_officecli_adapter(
            process,
            REPO_ROOT / "assets" / "officecli-policy.toml",
        )
        result = render_visual(adapter, args.file, output, page=args.page)
        output_stream.write(f"[OK] visual_backend={result.backend} output={result.output}\n")
        return 0
    except VisualVerificationError as exc:
        error_stream.write(f"[ERROR] {exc}\n")
        return 3
    except (CompatibilityError, OfficeCliError, OSError, ValueError) as exc:
        error_stream.write(f"[ERROR] {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
