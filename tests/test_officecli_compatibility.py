"""OfficeCLI 精确版本锁的解析与选择测试。"""

from pathlib import Path

import pytest

from officecli_export.compatibility import CompatibilityError, load_compatibility_lock


def write_lock(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "officecli-compatibility.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_lock_maps_exact_version_to_adapter(tmp_path: Path) -> None:
    path = write_lock(
        tmp_path,
        'schema_version = 1\n[[versions]]\nversion = "1.0.135"\nadapter = "v1_0_135"\n',
    )

    lock = load_compatibility_lock(path, {"v1_0_135"})

    assert lock.adapters == {(1, 0, 135): "v1_0_135"}
    assert lock.supported_text() == "1.0.135"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('schema_version = 2\n', "schema_version"),
        (
            'schema_version = 1\n[[versions]]\nversion = "1.0"\nadapter = "v1_0_135"\n',
            "version",
        ),
        (
            'schema_version = 1\n[[versions]]\nversion = "1.0.135"\nadapter = "missing"\n',
            "未注册",
        ),
        (
            'schema_version = 1\n[[versions]]\nversion = "1.0.135"\nadapter = "v1_0_135"\n'
            '[[versions]]\nversion = "1.0.135"\nadapter = "v1_0_135"\n',
            "重复",
        ),
    ],
)
def test_lock_rejects_invalid_config(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(CompatibilityError, match=message):
        load_compatibility_lock(write_lock(tmp_path, text), {"v1_0_135"})
