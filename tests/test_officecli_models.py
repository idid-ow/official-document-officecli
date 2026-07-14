"""OfficeCLI 公文结构模型测试。"""

from pathlib import Path

import pytest

from officecli_export.models import DocumentModel, ModelError


def valid_notice_payload() -> dict[str, object]:
    return {
        "schema_version": 1,
        "doc_type": "notice",
        "title": "关于开展安装测试工作的通知",
        "title_breaks": [],
        "header": {"agency": "测试机关", "document_number": "测试〔2026〕1号"},
        "recipient": "各有关单位：",
        "body": [
            {"kind": "heading", "level": 1, "text": "一、工作目标"},
            {"kind": "paragraph", "text": "按计划完成测试工作。"},
        ],
        "attachments": [],
        "closing": {"agency": "测试机关", "date": "2026年7月14日", "seal": "none"},
        "record": {},
        "special": {},
    }


def test_document_model_accepts_valid_notice(tmp_path: Path) -> None:
    model = DocumentModel.from_mapping(valid_notice_payload(), base_dir=tmp_path)
    assert model.doc_type == "notice"
    assert model.body[0].level == 1


def test_document_model_rejects_unknown_schema_version(tmp_path: Path) -> None:
    payload = valid_notice_payload() | {"schema_version": 2}
    with pytest.raises(ModelError, match="schema_version 仅支持 1"):
        DocumentModel.from_mapping(payload, base_dir=tmp_path)


def test_document_model_rejects_unknown_field(tmp_path: Path) -> None:
    payload = valid_notice_payload() | {"markdown": "# 不允许"}
    with pytest.raises(ModelError, match="未知字段.*markdown"):
        DocumentModel.from_mapping(payload, base_dir=tmp_path)


def test_image_must_stay_below_base_dir(tmp_path: Path) -> None:
    payload = valid_notice_payload()
    payload["body"] = [{"kind": "image", "path": "../outside.png", "alt": "现场图"}]
    with pytest.raises(ModelError, match="素材路径越出允许目录"):
        DocumentModel.from_mapping(payload, base_dir=tmp_path)


def test_special_fields_are_restricted_by_doc_type(tmp_path: Path) -> None:
    payload = valid_notice_payload()
    payload["special"] = {"order_number": "第1号"}
    with pytest.raises(ModelError, match="notice 不接受 special 字段"):
        DocumentModel.from_mapping(payload, base_dir=tmp_path)


def test_secrecy_period_requires_secrecy_level(tmp_path: Path) -> None:
    payload = valid_notice_payload()
    payload["header"] = {"secrecy_period": "10年"}

    with pytest.raises(ModelError, match="保密期限不得脱离密级"):
        DocumentModel.from_mapping(payload, base_dir=tmp_path)
