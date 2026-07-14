"""OfficeCLI 公文操作规划器测试。"""

import json
from dataclasses import replace
from pathlib import Path

from officecli_export.models import DocumentModel
from officecli_export.planner import plan_document
from officecli_export.profiles import load_export_profile


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_notice_model() -> DocumentModel:
    path = REPO_ROOT / "tests" / "fixtures" / "models" / "notice.json"
    return DocumentModel.from_mapping(json.loads(path.read_text(encoding="utf-8")), base_dir=path.parent)


def test_generic_plan_sets_a4_grid_styles_red_rule_and_live_page_fields() -> None:
    plan = plan_document(load_notice_model(), load_export_profile("通知", REPO_ROOT))
    assert plan[0] == {
        "command": "set",
        "path": "/",
        "props": {
            "pageWidth": "21cm",
            "pageHeight": "29.7cm",
            "marginTop": 2098,
            "marginBottom": 1984,
            "marginLeft": 1587,
            "marginRight": 1474,
            "docGrid.type": "linesAndChars",
            "docGrid.linePitch": 579,
            "evenAndOddHeaders": True,
            "updateFields": True,
        },
    }
    assert any(op.get("type") == "style" and op["props"]["id"] == "OfficialBody" for op in plan)
    heading_style = next(op for op in plan if op.get("type") == "style" and op["props"]["id"] == "OfficialHeading1")
    assert heading_style["props"]["outlineLvl"] == 0
    assert "outlineLevel" not in heading_style["props"]
    assert any(op.get("props", {}).get("pbdr.bottom") == "single;6;FF0000;0" for op in plan)
    fields = [
        op
        for op in plan
        if op.get("type") == "field" and op.get("props", {}).get("fieldType") == "page"
    ]
    assert len(fields) == 2


def test_plan_uses_named_styles_for_title_and_body() -> None:
    plan = plan_document(load_notice_model(), load_export_profile("通知", REPO_ROOT))
    paragraphs = [op for op in plan if op.get("type") == "paragraph"]
    assert any(op["props"].get("style") == "OfficialTitle" for op in paragraphs)
    assert any(op["props"].get("style") == "OfficialBody" for op in paragraphs)
    assert any(op["props"].get("style") == "OfficialHeading1" for op in paragraphs)


def test_plan_contains_first_odd_and_even_footers() -> None:
    plan = plan_document(load_notice_model(), load_export_profile("通知", REPO_ROOT))
    footers = [op for op in plan if op.get("type") == "footer"]
    assert [op["props"]["type"] for op in footers] == ["first", "default", "even"]
    assert footers[1]["props"]["align"] == "right"
    assert footers[2]["props"]["align"] == "left"


def test_plan_preserves_all_header_fields_and_pending_seal() -> None:
    raw = json.loads((REPO_ROOT / "tests" / "fixtures" / "models" / "notice.json").read_text(encoding="utf-8"))
    raw["header"] = {
        "copy_number": "000001",
        "secrecy": "秘密",
        "secrecy_period": "10年",
        "urgency": "特急",
        "agency": "测试机关",
        "document_number": "测试〔2026〕1号",
        "signer": "测试签发人",
    }
    raw["closing"]["seal"] = "pending"
    model = DocumentModel.from_mapping(raw, base_dir=REPO_ROOT)

    plan = plan_document(model, load_export_profile("通知", REPO_ROOT))
    texts = [str(op.get("props", {}).get("text", "")) for op in plan]

    assert "000001" in texts
    assert "秘密★10年" in texts
    assert "特急" in texts
    assert "签发人：测试签发人" in texts
    assert "（印章待加盖）" in texts


def test_title_style_uses_title_line_spacing_profile_value() -> None:
    profile = load_export_profile("通知", REPO_ROOT)
    layout = dict(profile.layout)
    layout["title_line_spacing_twips"] = 720
    profile = replace(profile, layout=layout)

    plan = plan_document(load_notice_model(), profile)
    styles = {op["props"]["id"]: op["props"] for op in plan if op.get("type") == "style"}

    assert styles["OfficialTitle"]["lineSpacing"] == "36pt"
    assert styles["OfficialBody"]["lineSpacing"] == "28.95pt"
