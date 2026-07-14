"""OfficeCLI 推荐版本策略的解析与适配器选择测试。"""

from pathlib import Path

import pytest

from officecli_export.adapter import OfficeCliAdapterV1
from officecli_export.compatibility import (
    CompatibilityError,
    create_officecli_adapter,
    load_officecli_policy,
)


class FakeVersionProcess:
    def __init__(self, version: tuple[int, int, int]) -> None:
        self.actual = version

    def version(self) -> tuple[int, int, int]:
        return self.actual


def write_policy(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "officecli-policy.toml"
    path.write_text(text, encoding="utf-8")
    return path


def valid_policy(tmp_path: Path) -> Path:
    return write_policy(
        tmp_path,
        'schema_version = 1\nrecommended_version = "1.0.135"\nadapter = "v1"\n',
    )


def test_policy_parses_recommended_version_and_adapter(tmp_path: Path) -> None:
    policy = load_officecli_policy(valid_policy(tmp_path), {"v1"})

    assert policy.recommended_version == (1, 0, 135)
    assert policy.adapter == "v1"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('schema_version = 2\nrecommended_version = "1.0.135"\nadapter = "v1"\n', "schema_version"),
        (
            'schema_version = 1\nrecommended_version = "1.0"\nadapter = "v1"\n',
            "recommended_version",
        ),
        (
            'schema_version = 1\nrecommended_version = "1.0.135"\nadapter = "missing"\n',
            "未注册",
        ),
        (
            'schema_version = 1\nrecommended_version = "1.0.135"\nadapter = "v1"\nextra = true\n',
            "未知字段",
        ),
    ],
)
def test_policy_rejects_invalid_config(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(CompatibilityError, match=message):
        load_officecli_policy(write_policy(tmp_path, text), {"v1"})


@pytest.mark.parametrize("actual", [(1, 0, 135), (1, 0, 136), (1, 1, 0)])
def test_factory_accepts_any_parseable_version(
    tmp_path: Path, actual: tuple[int, int, int]
) -> None:
    adapter = create_officecli_adapter(FakeVersionProcess(actual), valid_policy(tmp_path))

    assert isinstance(adapter, OfficeCliAdapterV1)
    assert adapter.version == actual
    assert adapter.recommended_version == (1, 0, 135)
