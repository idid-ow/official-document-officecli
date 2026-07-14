"""公文语义组件到 OfficeCLI batch 操作的纯函数。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


Operation = dict[str, object]

STYLE_IDS = {
    "meta": "OfficialMeta",
    "header": "OfficialHeader",
    "doc_number": "OfficialDocNumber",
    "title": "OfficialTitle",
    "recipient": "OfficialRecipient",
    "body": "OfficialBody",
    "heading1": "OfficialHeading1",
    "heading2": "OfficialHeading2",
    "heading3": "OfficialHeading3",
    "heading4": "OfficialHeading4",
    "closing": "OfficialClosing",
    "record": "OfficialRecord",
}


@dataclass
class PlanBuilder:
    """维护 top-level body 段落/表格的位置，生成稳定批操作。"""

    operations: list[Operation] = field(default_factory=list)
    paragraph_count: int = 0
    table_count: int = 0

    def add(self, operation: Operation) -> None:
        self.operations.append(operation)

    def add_paragraph(self, text: str, style: str, **props: object) -> str:
        self.paragraph_count += 1
        self.add(
            {
                "command": "add",
                "parent": "/body",
                "type": "paragraph",
                "props": {"text": text, "style": style, **props},
            }
        )
        return f"/body/p[{self.paragraph_count}]"

    def add_table(self, rows: tuple[tuple[str, ...], ...]) -> None:
        self.table_count += 1
        table_path = f"/body/tbl[{self.table_count}]"
        self.add(
            {
                "command": "add",
                "parent": "/body",
                "type": "table",
                "props": {"rows": len(rows), "cols": len(rows[0]), "width": "100%"},
            }
        )
        for index, row in enumerate(rows, start=1):
            props = {f"c{column}": value for column, value in enumerate(row, start=1)}
            self.add({"command": "set", "path": f"{table_path}/tr[{index}]", "props": props})

    def add_image(self, source: Path, alt: str) -> None:
        paragraph = self.add_paragraph("", STYLE_IDS["body"])
        self.add(
            {
                "command": "add",
                "parent": paragraph,
                "type": "picture",
                "props": {"src": str(source), "width": "15.6cm", "alt": alt},
            }
        )


def style_operations(
    fonts: Mapping[str, str],
    sizes: Mapping[str, int],
    body_line_spacing_twips: int,
    title_line_spacing_twips: int,
) -> list[Operation]:
    body_line_spacing = f"{body_line_spacing_twips / 20:g}pt"
    title_line_spacing = f"{title_line_spacing_twips / 20:g}pt"
    definitions = (
        (STYLE_IDS["meta"], "公文标识", fonts["body"], sizes["body"], "left", None),
        (STYLE_IDS["header"], "公文版头", fonts["header"], sizes["header"], "center", None),
        (STYLE_IDS["doc_number"], "发文字号", fonts["body"], sizes["body"], "center", None),
        (STYLE_IDS["title"], "公文标题", fonts["title"], sizes["title"], "center", 0),
        (STYLE_IDS["recipient"], "主送机关", fonts["body"], sizes["body"], "left", None),
        (STYLE_IDS["body"], "公文正文", fonts["body"], sizes["body"], "both", None),
        (STYLE_IDS["heading1"], "公文一级标题", fonts["heading"], sizes["heading"], "left", 0),
        (STYLE_IDS["heading2"], "公文二级标题", fonts["subheading"], sizes["heading"], "left", 1),
        (STYLE_IDS["heading3"], "公文三级标题", fonts["body"], sizes["heading"], "left", 2),
        (STYLE_IDS["heading4"], "公文四级标题", fonts["body"], sizes["heading"], "left", 3),
        (STYLE_IDS["closing"], "公文落款", fonts["body"], sizes["body"], "right", None),
        (STYLE_IDS["record"], "公文版记", fonts["body"], 14, "left", None),
    )
    operations: list[Operation] = []
    for style_id, name, font, size, align, outline_level in definitions:
        props: dict[str, object] = {
            "id": style_id,
            "name": name,
            "type": "paragraph",
            "basedOn": "Normal",
            "font": font,
            "font.ea": font,
            "font.cs": font,
            "size": f"{size}pt",
            "align": align,
            "lineSpacing": (
                title_line_spacing if style_id == STYLE_IDS["title"] else body_line_spacing
            ),
            "lineRule": "exact",
            "snapToGrid": True,
        }
        if outline_level is not None:
            props["outlineLvl"] = outline_level
        operations.append({"command": "add", "parent": "/styles", "type": "style", "props": props})
    return operations


def add_live_page_footers(builder: PlanBuilder, body_font: str) -> None:
    builder.add(
        {
            "command": "add",
            "parent": "/",
            "type": "footer",
            "props": {"type": "first", "text": ""},
        }
    )
    builder.add(
        {
            "command": "add",
            "parent": "/",
            "type": "footer",
            "props": {"type": "default", "text": "— ", "align": "right", "font": body_font, "size": "14pt"},
        }
    )
    builder.add(
        {
            "command": "add",
            "parent": "/footer[2]/p[1]",
            "type": "field",
            "props": {"fieldType": "page"},
        }
    )
    builder.add(
        {
            "command": "add",
            "parent": "/footer[2]/p[1]",
            "type": "run",
            "props": {"text": " —"},
        }
    )
    builder.add({"command": "set", "path": "/footer[2]/p[1]", "props": {"rightIndent": "0.56cm"}})
    builder.add(
        {
            "command": "add",
            "parent": "/",
            "type": "footer",
            "props": {"type": "even", "text": "— ", "align": "left", "font": body_font, "size": "14pt"},
        }
    )
    builder.add(
        {
            "command": "add",
            "parent": "/footer[3]/p[1]",
            "type": "field",
            "props": {"fieldType": "page"},
        }
    )
    builder.add(
        {
            "command": "add",
            "parent": "/footer[3]/p[1]",
            "type": "run",
            "props": {"text": " —"},
        }
    )
    builder.add({"command": "set", "path": "/footer[3]/p[1]", "props": {"indent": "0.56cm"}})
