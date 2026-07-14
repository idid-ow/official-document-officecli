"""OfficeCLI 文种、字体与版式 profile 测试。"""

from pathlib import Path

import pytest

from officecli_export.profiles import ProfileError, load_export_profile


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_notice_profile_resolves_alias_and_layout() -> None:
    profile = load_export_profile("通知", REPO_ROOT)
    assert profile.doc_type == "notice"
    assert profile.template == "generic"
    assert profile.required_sections == ("标题", "主送单位", "正文", "落款")
    assert profile.layout["margin_top_twips"] == 2098
    assert profile.fonts["body"] == "仿宋_GB2312"
    assert profile.missing_font_policy == "error"


def test_special_doc_types_route_to_templates() -> None:
    assert load_export_profile("函", REPO_ROOT).template == "letter"
    assert load_export_profile("命令", REPO_ROOT).template == "order"
    assert load_export_profile("会议纪要", REPO_ROOT).template == "minutes"


def test_unknown_doc_type_fails() -> None:
    with pytest.raises(ProfileError, match="未识别文种"):
        load_export_profile("不存在文种", REPO_ROOT)


def test_explicit_font_and_layout_profile_overrides_are_applied() -> None:
    profile = load_export_profile(
        "通知",
        REPO_ROOT,
        font_profile="internal-readable",
        layout_profile="internal-readable",
    )

    assert profile.font_profile == "internal-readable"
    assert profile.layout_profile == "internal-readable"
    assert profile.fonts["title"] == "黑体"
    assert profile.layout["body_line_spacing_twips"] == 600
    assert profile.missing_font_policy == "warn"


def test_unknown_explicit_profile_fails_before_document_creation() -> None:
    with pytest.raises(ProfileError, match="缺少 profile 文件"):
        load_export_profile("通知", REPO_ROOT, font_profile="missing-font-profile")
