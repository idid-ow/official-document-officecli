"""临时公文结构模型及严格字段校验。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping


SCHEMA_VERSION = 1
BODY_KINDS = {"paragraph", "heading", "table", "image", "page_break", "note"}
SPECIAL_FIELDS: dict[str, frozenset[str]] = {
    "letter": frozenset({"letter_kind"}),
    "order": frozenset({"order_number", "signer_title", "signer_name"}),
    "minutes": frozenset({"meeting_name", "meeting_date", "attendees", "decisions"}),
}


class ModelError(ValueError):
    """结构模型不符合 schema v1。"""


@dataclass(frozen=True)
class Header:
    copy_number: str = ""
    secrecy: str = ""
    secrecy_period: str = ""
    urgency: str = ""
    agency: str = ""
    document_number: str = ""
    signer: str = ""


@dataclass(frozen=True)
class BodyBlock:
    kind: str
    text: str = ""
    level: int | None = None
    rows: tuple[tuple[str, ...], ...] = ()
    path: Path | None = None
    alt: str = ""


@dataclass(frozen=True)
class Attachment:
    title: str
    note: str = ""
    path: Path | None = None


@dataclass(frozen=True)
class Closing:
    agency: str = ""
    date: str = ""
    seal: str = "none"
    note: str = ""


@dataclass(frozen=True)
class Record:
    primary_recipient: str = ""
    copies: tuple[str, ...] = ()
    printing_agency: str = ""
    printing_date: str = ""


@dataclass(frozen=True)
class DocumentModel:
    schema_version: int
    doc_type: str
    title: str
    title_breaks: tuple[int, ...]
    header: Header
    recipient: str
    body: tuple[BodyBlock, ...]
    attachments: tuple[Attachment, ...]
    closing: Closing
    record: Record
    special: Mapping[str, object]
    font_profile: str | None = None
    layout_profile: str | None = None

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object], base_dir: Path) -> "DocumentModel":
        document_fields = {
            "schema_version",
            "doc_type",
            "title",
            "title_breaks",
            "header",
            "recipient",
            "body",
            "attachments",
            "closing",
            "record",
            "special",
            "font_profile",
            "layout_profile",
        }
        _reject_unknown(raw, document_fields, "公文")
        if raw.get("schema_version") != SCHEMA_VERSION:
            raise ModelError("schema_version 仅支持 1")

        doc_type = _required_string(raw, "doc_type", "公文")
        title = _required_string(raw, "title", "公文")
        resolved_base = base_dir.resolve()
        special = _mapping(raw.get("special", {}), "special")
        allowed_special = SPECIAL_FIELDS.get(doc_type, frozenset())
        if special and not allowed_special:
            raise ModelError(f"{doc_type} 不接受 special 字段")
        _reject_unknown(special, allowed_special, "special")

        return cls(
            schema_version=SCHEMA_VERSION,
            doc_type=doc_type,
            title=title,
            title_breaks=_integer_tuple(raw.get("title_breaks", []), "title_breaks", minimum=1),
            header=_build_header(_mapping(raw.get("header", {}), "header")),
            recipient=_optional_string(raw, "recipient", "公文"),
            body=tuple(_build_body_block(item, resolved_base) for item in _sequence(raw.get("body", []), "body")),
            attachments=tuple(
                _build_attachment(item, resolved_base)
                for item in _sequence(raw.get("attachments", []), "attachments")
            ),
            closing=_build_closing(_mapping(raw.get("closing", {}), "closing")),
            record=_build_record(_mapping(raw.get("record", {}), "record")),
            special=MappingProxyType(dict(special)),
            font_profile=_optional_nullable_string(raw, "font_profile", "公文"),
            layout_profile=_optional_nullable_string(raw, "layout_profile", "公文"),
        )


def _build_header(raw: Mapping[str, object]) -> Header:
    fields = {
        "copy_number",
        "secrecy",
        "secrecy_period",
        "urgency",
        "agency",
        "document_number",
        "signer",
    }
    _reject_unknown(raw, fields, "header")
    values = {field: _optional_string(raw, field, "header") for field in fields}
    if values["secrecy_period"] and not values["secrecy"]:
        raise ModelError("保密期限不得脱离密级单独使用")
    return Header(**values)


def _build_body_block(value: object, base_dir: Path) -> BodyBlock:
    raw = _mapping(value, "body[]")
    fields = {"kind", "text", "level", "rows", "path", "alt"}
    _reject_unknown(raw, fields, "body[]")
    kind = _required_string(raw, "kind", "body[]")
    if kind not in BODY_KINDS:
        raise ModelError(f"未知正文块类型：{kind}")
    text = _optional_string(raw, "text", "body[]")
    level = raw.get("level")
    if kind == "heading":
        if not isinstance(level, int) or isinstance(level, bool) or not 1 <= level <= 4:
            raise ModelError("标题 level 只允许 1–4")
        if not text:
            raise ModelError("标题正文不能为空")
    elif level is not None:
        raise ModelError(f"{kind} 不接受 level")

    rows: tuple[tuple[str, ...], ...] = ()
    if kind == "table":
        raw_rows = _sequence(raw.get("rows", []), "rows")
        rows = tuple(tuple(_string_cell(cell) for cell in _sequence(row, "row")) for row in raw_rows)
        if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
            raise ModelError("表格必须非空且每行列数一致")
    elif "rows" in raw:
        raise ModelError(f"{kind} 不接受 rows")

    path = None
    alt = _optional_string(raw, "alt", "body[]")
    if kind == "image":
        path = _safe_path(_required_string(raw, "path", "body[]"), base_dir)
        if not alt:
            raise ModelError("图片必须提供 alt")
    elif "path" in raw or "alt" in raw:
        raise ModelError(f"{kind} 不接受图片字段")
    return BodyBlock(kind=kind, text=text, level=level, rows=rows, path=path, alt=alt)


def _build_attachment(value: object, base_dir: Path) -> Attachment:
    raw = _mapping(value, "attachments[]")
    _reject_unknown(raw, {"title", "note", "path"}, "attachments[]")
    path = _safe_path(_required_string(raw, "path", "attachments[]"), base_dir) if raw.get("path") else None
    return Attachment(
        title=_required_string(raw, "title", "attachments[]"),
        note=_optional_string(raw, "note", "attachments[]"),
        path=path,
    )


def _build_closing(raw: Mapping[str, object]) -> Closing:
    fields = {"agency", "date", "seal", "note"}
    _reject_unknown(raw, fields, "closing")
    seal = _optional_string(raw, "seal", "closing") or "none"
    if seal not in {"none", "pending"}:
        raise ModelError("closing.seal 只允许 none 或 pending")
    return Closing(
        agency=_optional_string(raw, "agency", "closing"),
        date=_optional_string(raw, "date", "closing"),
        seal=seal,
        note=_optional_string(raw, "note", "closing"),
    )


def _build_record(raw: Mapping[str, object]) -> Record:
    fields = {"primary_recipient", "copies", "printing_agency", "printing_date"}
    _reject_unknown(raw, fields, "record")
    return Record(
        primary_recipient=_optional_string(raw, "primary_recipient", "record"),
        copies=tuple(_string_cell(item) for item in _sequence(raw.get("copies", []), "record.copies")),
        printing_agency=_optional_string(raw, "printing_agency", "record"),
        printing_date=_optional_string(raw, "printing_date", "record"),
    )


def _safe_path(value: str, base_dir: Path) -> Path:
    resolved = (base_dir / value).resolve()
    try:
        resolved.relative_to(base_dir)
    except ValueError as exc:
        raise ModelError(f"素材路径越出允许目录：{value}") from exc
    return resolved


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
        raise ModelError(f"{label} 必须是对象")
    return value


def _sequence(value: object, label: str) -> list[object] | tuple[object, ...]:
    if not isinstance(value, (list, tuple)):
        raise ModelError(f"{label} 必须是数组")
    return value


def _reject_unknown(raw: Mapping[str, object], allowed: set[str] | frozenset[str], label: str) -> None:
    unknown = sorted(set(raw) - set(allowed))
    if unknown:
        raise ModelError(f"{label} 包含未知字段：{', '.join(unknown)}")


def _required_string(raw: Mapping[str, object], key: str, label: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ModelError(f"{label}.{key} 必须是非空字符串")
    return value.strip()


def _optional_string(raw: Mapping[str, object], key: str, label: str) -> str:
    value = raw.get(key, "")
    if not isinstance(value, str):
        raise ModelError(f"{label}.{key} 必须是字符串")
    return value.strip()


def _optional_nullable_string(raw: Mapping[str, object], key: str, label: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ModelError(f"{label}.{key} 必须是非空字符串或 null")
    return value.strip()


def _integer_tuple(value: object, label: str, minimum: int) -> tuple[int, ...]:
    sequence = _sequence(value, label)
    if any(not isinstance(item, int) or isinstance(item, bool) or item < minimum for item in sequence):
        raise ModelError(f"{label} 必须是大于等于 {minimum} 的整数数组")
    return tuple(sequence)


def _string_cell(value: object) -> str:
    if not isinstance(value, str):
        raise ModelError("表格、列表内容必须是字符串")
    return value
