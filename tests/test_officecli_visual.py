"""适配器驱动的 Word 原生视觉核验测试。"""

from pathlib import Path

import pytest

from officecli_export.adapter import OfficeCliContractError
from officecli_export.runner import Completed, OfficeCliError
from officecli_export.visual import VisualResult, VisualVerificationError, render_visual


class FakeAdapter:
    version = (1, 0, 135)

    def __init__(self, *, native_ok: bool = True, html_ok: bool = True) -> None:
        self.native_ok = native_ok
        self.html_ok = html_ok
        self.calls: list[tuple[object, ...]] = []

    def screenshot_native(self, path: Path, output: Path, page: int = 0) -> Completed:
        self.calls.append(("screenshot", path, output, page))
        if not self.native_ok:
            raise OfficeCliError("native failed")
        return Completed("", "")

    def render_html(self, path: Path, output: Path) -> Completed:
        self.calls.append(("html", path, output))
        if not self.html_ok:
            raise OfficeCliError("html failed")
        return Completed("", "")


def test_visual_native_success_reports_word_backend(tmp_path: Path) -> None:
    source = tmp_path / "a.docx"
    output = tmp_path / "sheet.png"
    adapter = FakeAdapter(native_ok=True)

    result = render_visual(adapter, source, output, page=0)

    assert result == VisualResult("word", output)
    assert adapter.calls == [("screenshot", source, output, 0)]


def test_visual_html_is_diagnostic_not_success(tmp_path: Path) -> None:
    source = tmp_path / "a.docx"
    output = tmp_path / "sheet.png"
    adapter = FakeAdapter(native_ok=False, html_ok=True)

    with pytest.raises(VisualVerificationError, match="visual_backend=html"):
        render_visual(adapter, source, output, page=0)

    assert adapter.calls == [
        ("screenshot", source, output, 0),
        ("html", source, output.with_suffix(".html")),
    ]


def test_visual_reports_no_verified_backend_when_both_fail(tmp_path: Path) -> None:
    adapter = FakeAdapter(native_ok=False, html_ok=False)

    with pytest.raises(VisualVerificationError, match="not_visual_verified"):
        render_visual(adapter, tmp_path / "a.docx", tmp_path / "sheet.png", page=1)


def test_visual_preserves_recommended_version_guidance(tmp_path: Path) -> None:
    class ContractFailingAdapter(FakeAdapter):
        def screenshot_native(self, path: Path, output: Path, page: int = 0) -> Completed:
            raise OfficeCliContractError(
                "OfficeCLI 1.0.136 执行 view screenshot 失败；推荐版本为 1.0.135。"
            )

    with pytest.raises(VisualVerificationError, match="推荐版本为 1.0.135"):
        render_visual(
            ContractFailingAdapter(native_ok=False, html_ok=True),
            tmp_path / "a.docx",
            tmp_path / "sheet.png",
        )
