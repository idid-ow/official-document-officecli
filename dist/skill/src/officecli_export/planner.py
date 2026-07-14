"""公文结构模型到 OfficeCLI batch 的规划器。"""

from __future__ import annotations

from .components import (
    STYLE_IDS,
    Operation,
    PlanBuilder,
    add_live_page_footers,
    style_operations,
)
from .models import DocumentModel
from .profiles import ExportProfile


def plan_document(model: DocumentModel, profile: ExportProfile) -> list[Operation]:
    if model.doc_type != profile.doc_type:
        raise ValueError(f"模型文种 {model.doc_type} 与 profile {profile.doc_type} 不一致")
    layout = profile.layout
    builder = PlanBuilder()
    builder.add(
        {
            "command": "set",
            "path": "/",
            "props": {
                "pageWidth": "21cm",
                "pageHeight": "29.7cm",
                "marginTop": layout["margin_top_twips"],
                "marginBottom": layout["margin_bottom_twips"],
                "marginLeft": layout["margin_left_twips"],
                "marginRight": layout["margin_right_twips"],
                "docGrid.type": "linesAndChars",
                "docGrid.linePitch": layout["body_line_spacing_twips"],
                "evenAndOddHeaders": True,
                "updateFields": True,
            },
        }
    )
    builder.operations.extend(
        style_operations(
            profile.fonts,
            profile.sizes,
            layout["body_line_spacing_twips"],
            layout["title_line_spacing_twips"],
        )
    )
    _add_header(builder, model, layout)
    _add_special_before_title(builder, model)
    builder.add_paragraph(_balanced_title(model), STYLE_IDS["title"], spaceAfter=layout["title_after_twips"])
    _add_special_after_title(builder, model)
    if model.recipient:
        builder.add_paragraph(model.recipient, STYLE_IDS["recipient"], spaceAfter=layout["recipient_after_twips"])
    _add_body(builder, model, layout["body_first_line_chars"])
    _add_special_after_body(builder, model)
    _add_attachments(builder, model)
    _add_special_before_closing(builder, model)
    _add_closing(builder, model, layout["signing_before_twips"])
    _add_record(builder, model)
    add_live_page_footers(builder, profile.fonts["body"])
    return builder.operations


def _special_string(model: DocumentModel, key: str) -> str:
    value = model.special.get(key, "")
    if not isinstance(value, str):
        raise ValueError(f"special.{key} 必须是字符串")
    return value.strip()


def _special_strings(model: DocumentModel, key: str) -> tuple[str, ...]:
    value = model.special.get(key, [])
    if not isinstance(value, (list, tuple)) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"special.{key} 必须是字符串数组")
    return tuple(item.strip() for item in value if item.strip())


def _add_special_before_title(builder: PlanBuilder, model: DocumentModel) -> None:
    if model.doc_type == "letter":
        value = _special_string(model, "letter_kind")
        if value:
            builder.add_paragraph(f"函件类型：{value}", STYLE_IDS["doc_number"])


def _add_special_after_title(builder: PlanBuilder, model: DocumentModel) -> None:
    if model.doc_type == "order":
        value = _special_string(model, "order_number")
        if value:
            builder.add_paragraph(value, STYLE_IDS["doc_number"])
    elif model.doc_type == "minutes":
        meeting_name = _special_string(model, "meeting_name")
        meeting_date = _special_string(model, "meeting_date")
        attendees = _special_strings(model, "attendees")
        if meeting_name:
            builder.add_paragraph(f"会议名称：{meeting_name}", STYLE_IDS["body"])
        if meeting_date:
            builder.add_paragraph(f"会议日期：{meeting_date}", STYLE_IDS["body"])
        if attendees:
            builder.add_paragraph(f"参会人员：{'、'.join(attendees)}", STYLE_IDS["body"])


def _add_special_after_body(builder: PlanBuilder, model: DocumentModel) -> None:
    if model.doc_type != "minutes":
        return
    decisions = _special_strings(model, "decisions")
    if decisions:
        builder.add_paragraph("议定事项", STYLE_IDS["heading1"])
        for index, decision in enumerate(decisions, start=1):
            builder.add_paragraph(f"{index}. {decision}", STYLE_IDS["body"])


def _add_special_before_closing(builder: PlanBuilder, model: DocumentModel) -> None:
    if model.doc_type != "order":
        return
    title = _special_string(model, "signer_title")
    name = _special_string(model, "signer_name")
    if title or name:
        builder.add_paragraph("　".join(part for part in (title, name) if part), STYLE_IDS["closing"])


def _add_header(builder: PlanBuilder, model: DocumentModel, layout: dict[str, int] | object) -> None:
    layout_values = layout if isinstance(layout, dict) else dict(layout)
    if model.header.copy_number:
        builder.add_paragraph(model.header.copy_number, STYLE_IDS["meta"])
    if model.header.secrecy:
        secrecy = model.header.secrecy
        if model.header.secrecy_period:
            secrecy = f"{secrecy}★{model.header.secrecy_period}"
        builder.add_paragraph(secrecy, STYLE_IDS["meta"])
    if model.header.urgency:
        builder.add_paragraph(model.header.urgency, STYLE_IDS["meta"])
    if model.header.agency:
        builder.add_paragraph(
            model.header.agency,
            STYLE_IDS["header"],
            color="FF0000",
            spaceAfter=layout_values["header_after_twips"],
        )
    if model.header.document_number:
        path = builder.add_paragraph(
            model.header.document_number,
            STYLE_IDS["doc_number"],
            spaceAfter=layout_values["doc_number_after_twips"],
        )
        builder.add(
            {
                "command": "set",
                "path": path,
                "props": {"pbdr.bottom": "single;6;FF0000;0"},
            }
        )
    if model.header.signer:
        builder.add_paragraph(
            f"签发人：{model.header.signer}",
            STYLE_IDS["meta"],
            align="right",
        )


def _balanced_title(model: DocumentModel) -> str:
    if not model.title_breaks:
        return model.title
    text = model.title
    for index in sorted(model.title_breaks, reverse=True):
        if index >= len(text):
            raise ValueError("title_breaks 超出标题长度")
        text = f"{text[:index]}\n{text[index:]}"
    return text


def _add_body(builder: PlanBuilder, model: DocumentModel, first_line_chars: int) -> None:
    for block in model.body:
        if block.kind == "paragraph":
            path = builder.add_paragraph(block.text, STYLE_IDS["body"])
            builder.add({"command": "set", "path": path, "props": {"firstLineChars": first_line_chars}})
        elif block.kind == "heading":
            builder.add_paragraph(block.text, STYLE_IDS[f"heading{block.level}"])
        elif block.kind == "table":
            builder.add_table(block.rows)
        elif block.kind == "image" and block.path is not None:
            builder.add_image(block.path, block.alt)
        elif block.kind == "page_break":
            builder.add({"command": "add", "parent": "/body", "type": "pagebreak", "props": {}})
        elif block.kind == "note":
            builder.add_paragraph(block.text, STYLE_IDS["body"], italic=True)


def _add_attachments(builder: PlanBuilder, model: DocumentModel) -> None:
    for index, attachment in enumerate(model.attachments, start=1):
        builder.add_paragraph(f"附件{index}：{attachment.title}", STYLE_IDS["body"])
        if attachment.note:
            builder.add_paragraph(attachment.note, STYLE_IDS["body"])
        if attachment.path is not None:
            builder.add_image(attachment.path, attachment.title)


def _add_closing(builder: PlanBuilder, model: DocumentModel, space_before: int) -> None:
    if model.closing.agency:
        builder.add_paragraph(
            model.closing.agency,
            STYLE_IDS["closing"],
            spaceBefore=space_before,
        )
    if model.closing.seal == "pending":
        builder.add_paragraph("（印章待加盖）", STYLE_IDS["closing"])
    if model.closing.date:
        builder.add_paragraph(model.closing.date, STYLE_IDS["closing"])
    if model.closing.note:
        builder.add_paragraph(f"（{model.closing.note}）", STYLE_IDS["body"])


def _add_record(builder: PlanBuilder, model: DocumentModel) -> None:
    if model.record.primary_recipient:
        builder.add_paragraph(f"主送：{model.record.primary_recipient}", STYLE_IDS["record"])
    if model.record.copies:
        builder.add_paragraph(f"抄送：{'、'.join(model.record.copies)}", STYLE_IDS["record"])
    if model.record.printing_agency or model.record.printing_date:
        text = "　".join(part for part in (model.record.printing_agency, model.record.printing_date) if part)
        builder.add_paragraph(text, STYLE_IDS["record"])
