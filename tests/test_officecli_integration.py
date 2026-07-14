"""依赖真实 OfficeCLI 的 DOCX 集成测试。"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "models"


@pytest.fixture(scope="session")
def officecli_bin() -> Path:
    found = shutil.which("officecli")
    if found:
        return Path(found)
    local = os.environ.get("LOCALAPPDATA")
    fallback = Path(local) / "OfficeCLI" / "officecli.exe" if local else None
    if fallback is None or not fallback.is_file():
        pytest.skip("OfficeCLI 未安装")
    return fallback


def run_officecli(officecli_bin: Path, *args: object) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(officecli_bin), *[str(arg) for arg in args]],
        cwd=REPO_ROOT,
        capture_output=True,
        check=False,
    )


@pytest.mark.officecli
@pytest.mark.parametrize(
    ("fixture_name", "doc_type", "expected_special"),
    [
        ("notice.json", "通知", None),
        ("request.json", "请示", None),
        ("report.json", "报告", None),
        ("letter.json", "函", "商洽函"),
        ("order.json", "令", "测试签发人"),
        ("minutes.json", "纪要", "完成结构核验"),
    ],
)
def test_generic_document_delivery_gate(
    fixture_name: str,
    doc_type: str,
    expected_special: str | None,
    tmp_path: Path,
    officecli_bin: Path,
) -> None:
    output = tmp_path / f"{doc_type}.docx"
    fixture = FIXTURES / fixture_name
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.officecli_export",
            "--doc-type",
            doc_type,
            "--output",
            str(output),
            "--officecli-bin",
            str(officecli_bin),
            "--base-dir",
            str(fixture.parent),
            "--json",
        ],
        input=fixture.read_bytes(),
        cwd=REPO_ROOT,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8-sig")
    assert output.exists()
    assert run_officecli(officecli_bin, "validate", output).returncode == 0

    fields_result = run_officecli(
        officecli_bin,
        "query",
        output,
        "field[fieldType=page]",
        "--json",
    )
    fields = json.loads(fields_result.stdout.decode("utf-8-sig"))
    results = fields.get("data", {}).get("results", fields.get("data", {}).get("Results", []))
    assert len(results) == 2

    text = run_officecli(officecli_bin, "view", output, "text").stdout.decode("utf-8-sig")
    expected_title = json.loads(fixture.read_text(encoding="utf-8"))["title"]
    assert expected_title in text
    if expected_special is not None:
        assert expected_special in text
