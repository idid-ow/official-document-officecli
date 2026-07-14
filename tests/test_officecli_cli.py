"""OfficeCLI 导出 CLI 的事务与编码测试。"""

from io import BytesIO, StringIO
import json
from pathlib import Path

import pytest

from officecli_export import cli
from officecli_export.qa import PLACEHOLDER_RE, QaIssue, QaReport, _extract_text
from officecli_export.runner import OfficeCliError


REPO_ROOT = Path(__file__).resolve().parents[1]
NOTICE = REPO_ROOT / "tests" / "fixtures" / "models" / "notice.json"


def notice_bytes(*, bom: bool = False) -> bytes:
    encoding = "utf-8-sig" if bom else "utf-8"
    return NOTICE.read_text(encoding="utf-8").encode(encoding)


def test_read_model_accepts_utf8_bom() -> None:
    raw = cli.read_json_input(BytesIO(notice_bytes(bom=True)))
    assert raw["title"] == "关于开展安装测试工作的通知"


def test_missing_officecli_does_not_touch_existing_output(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    output = tmp_path / "成稿.docx"
    output.write_bytes(b"original")

    def missing(*args: object, **kwargs: object) -> Path:
        raise OfficeCliError("未找到 OfficeCLI")

    monkeypatch.setattr(cli, "locate_officecli", missing)
    stderr = StringIO()
    result = cli.main(
        ["--doc-type", "通知", "--output", str(output)],
        stdin=BytesIO(notice_bytes()),
        stdout=StringIO(),
        stderr=stderr,
    )
    assert result != 0
    assert output.read_bytes() == b"original"
    assert list(tmp_path.glob("*.tmp.docx")) == []
    assert "未找到 OfficeCLI" in stderr.getvalue()


def test_current_version_reaches_input_validation_without_version_recommendation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    output = tmp_path / "成稿.docx"
    output.write_bytes(b"original")

    class FakeVersionProcess:
        def __init__(self, executable: Path) -> None:
            assert executable == Path("officecli")

        def version(self) -> tuple[int, int, int]:
            return (1, 0, 136)

    monkeypatch.setattr(cli, "locate_officecli", lambda *_: Path("officecli"))
    monkeypatch.setattr(cli, "OfficeCliProcess", FakeVersionProcess)
    stderr = StringIO()

    result = cli.main(
        ["--doc-type", "通知", "--output", str(output)],
        stdin=BytesIO(b"not-json"),
        stdout=StringIO(),
        stderr=stderr,
    )

    assert result == 2
    assert "Expecting value" in stderr.getvalue()
    assert "推荐版本" not in stderr.getvalue()
    assert output.read_bytes() == b"original"
    assert list(tmp_path.glob("*.tmp.docx")) == []


def test_transactional_output_cleans_failed_temp(tmp_path: Path) -> None:
    output = tmp_path / "成稿.docx"
    with pytest.raises(RuntimeError, match="boom"):
        with cli.transactional_output(output) as temp:
            temp.write_bytes(b"partial")
            raise RuntimeError("boom")
    assert not output.exists()
    assert list(tmp_path.glob("*.tmp.docx")) == []


def test_qa_report_raises_for_failures() -> None:
    report = QaReport((QaIssue("schema", "无效结构"),), ())
    with pytest.raises(OfficeCliError, match="schema") as caught:
        report.require_pass()
    assert "推荐版本" not in str(caught.value)


def test_json_report_uses_chinese_without_ascii_escape() -> None:
    report = QaReport((), (QaIssue("font", "字体提醒"),))
    text = json.dumps(report.to_mapping(), ensure_ascii=False)
    assert "字体提醒" in text


def test_text_extraction_ignores_semantic_paths() -> None:
    raw = json.dumps(
        {
            "success": True,
            "data": {
                "elements": [
                    {"path": "/body/p[@paraId=00100000]", "type": "paragraph", "text": "正文内容"}
                ]
            },
        },
        ensure_ascii=False,
    )
    text = _extract_text(raw)
    assert text == "正文内容"
    assert PLACEHOLDER_RE.search(text) is None


def test_main_applies_model_profile_overrides(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    raw = json.loads(NOTICE.read_text(encoding="utf-8"))
    raw["font_profile"] = "internal-readable"
    raw["layout_profile"] = "internal-readable"
    captured: dict[str, object] = {}

    class FakeProcess:
        def __init__(self, executable: Path) -> None:
            captured["executable"] = executable

    class FakeAdapter:
        version = (1, 0, 135)

    def fake_generate(runner, model, profile, output, *, visual):
        captured["profile"] = profile
        output.write_bytes(b"docx")
        return QaReport((), ())

    monkeypatch.setattr(cli, "locate_officecli", lambda *args: Path("officecli"))
    monkeypatch.setattr(cli, "OfficeCliProcess", FakeProcess)
    monkeypatch.setattr(
        cli,
        "create_officecli_adapter",
        lambda process, lock_path: FakeAdapter(),
    )
    monkeypatch.setattr(cli, "generate_document", fake_generate)
    output = tmp_path / "成稿.docx"

    result = cli.main(
        ["--doc-type", "通知", "--output", str(output)],
        stdin=BytesIO(json.dumps(raw, ensure_ascii=False).encode("utf-8")),
        stdout=StringIO(),
        stderr=StringIO(),
    )

    assert result == 0
    profile = captured["profile"]
    assert profile.font_profile == "internal-readable"
    assert profile.layout_profile == "internal-readable"
