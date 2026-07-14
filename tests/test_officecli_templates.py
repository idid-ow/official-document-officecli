"""OfficeCLI 专用模板清单与完整性测试。"""

from pathlib import Path

import pytest

from officecli_export.templates import (
    TemplateError,
    load_template_manifest,
    resolve_template,
    sha256,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_manifest_covers_special_routes_and_pins_artifacts() -> None:
    manifest = load_template_manifest(REPO_ROOT)

    assert set(manifest) == {"letter", "order", "minutes"}
    for item in manifest.values():
        assert item.officecli_version == "1.0.135"
        assert item.batch_path.is_file()
        assert item.docx_path.is_file()
        assert sha256(item.docx_path) == item.sha256


def test_unknown_template_is_rejected() -> None:
    with pytest.raises(TemplateError, match="未知 OfficeCLI 模板"):
        resolve_template("legacy-markdown", REPO_ROOT)
