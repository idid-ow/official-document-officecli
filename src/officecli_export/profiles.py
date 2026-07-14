"""从 prompts 主源加载 OfficeCLI 导出 profile。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import Mapping


class ProfileError(ValueError):
    """文种或 profile 配置无效。"""


@dataclass(frozen=True)
class ExportProfile:
    doc_type: str
    font_profile: str
    layout_profile: str
    template: str
    required_sections: tuple[str, ...]
    fonts: Mapping[str, str]
    sizes: Mapping[str, int]
    layout: Mapping[str, int]
    missing_font_policy: str


def load_export_profile(
    raw_doc_type: str,
    repo_root: Path | None = None,
    *,
    font_profile: str | None = None,
    layout_profile: str | None = None,
) -> ExportProfile:
    root = repo_root or Path(__file__).resolve().parents[2]
    doc_meta = _resolve_doc_type(raw_doc_type, root / "prompts" / "doc-types")
    font_id = font_profile if font_profile is not None else _required_string(doc_meta, "font_profile")
    layout_id = (
        layout_profile if layout_profile is not None else _required_string(doc_meta, "layout_profile")
    )
    if not font_id.strip() or not layout_id.strip():
        raise ProfileError("显式 profile 不得为空")
    font_raw = _load_toml(root / "prompts" / "font-profiles" / f"{font_id}.toml")
    layout_raw = _load_toml(root / "prompts" / "layout-profiles" / f"{layout_id}.toml")
    catalog = _load_toml(root / "assets" / "fonts" / "catalog.toml").get("families", {})
    if not isinstance(catalog, dict):
        raise ProfileError("字体 catalog 缺少 families")

    family_slots = {
        "header": "header_family",
        "title": "title_family",
        "heading": "heading_family",
        "subheading": "subheading_family",
        "body": "body_family",
    }
    fonts: dict[str, str] = {}
    for slot, key in family_slots.items():
        family_id = _required_string(font_raw, key)
        family = catalog.get(family_id)
        if not isinstance(family, dict) or not isinstance(family.get("font_name"), str):
            raise ProfileError(f"字体方案引用了未知字体族：{family_id}")
        fonts[slot] = family["font_name"]

    sizes = {
        "header": _required_int(font_raw, "header_size"),
        "title": _required_int(font_raw, "title_size"),
        "heading": _required_int(font_raw, "heading_size"),
        "body": _required_int(font_raw, "body_size"),
    }
    layout_keys = (
        "body_line_spacing_twips",
        "title_line_spacing_twips",
        "header_after_twips",
        "doc_number_after_twips",
        "title_after_twips",
        "recipient_after_twips",
        "signing_before_twips",
        "body_first_line_chars",
        "margin_top_twips",
        "margin_bottom_twips",
        "margin_left_twips",
        "margin_right_twips",
    )
    policy = font_raw.get("missing_font_policy", "error")
    if policy not in {"error", "warn"}:
        raise ProfileError(f"未知字体缺失策略：{policy}")
    template = doc_meta.get("officecli_template", "generic")
    if template not in {"generic", "letter", "order", "minutes"}:
        raise ProfileError(f"未知 OfficeCLI 模板：{template}")
    sections = doc_meta.get("required_sections")
    if not isinstance(sections, list) or not sections or any(not isinstance(item, str) for item in sections):
        raise ProfileError(f"文种 {_required_string(doc_meta, 'id')} 缺少 required_sections")
    return ExportProfile(
        doc_type=_required_string(doc_meta, "id"),
        font_profile=font_id,
        layout_profile=layout_id,
        template=template,
        required_sections=tuple(sections),
        fonts=fonts,
        sizes=sizes,
        layout={key: _required_int(layout_raw, key) for key in layout_keys},
        missing_font_policy=policy,
    )


def _resolve_doc_type(raw_doc_type: str, doc_types_dir: Path) -> dict[str, object]:
    normalized = _normalize(raw_doc_type)
    for meta_path in sorted(doc_types_dir.glob("*/meta.toml")):
        meta = _load_toml(meta_path)
        aliases = meta.get("aliases", [])
        candidates = {
            _required_string(meta, "id"),
            _required_string(meta, "title"),
            str(meta.get("display_name", "")),
            *(str(alias) for alias in aliases if isinstance(alias, str)),
        }
        if normalized in {_normalize(candidate) for candidate in candidates if candidate}:
            return meta
    raise ProfileError(f"未识别文种：{raw_doc_type}")


def _normalize(value: str) -> str:
    return value.strip().lower().replace("_", "-").replace("（", "").replace("）", "")


def _load_toml(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise ProfileError(f"缺少 profile 文件：{path}")
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _required_string(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value:
        raise ProfileError(f"配置字段 {key} 必须是非空字符串")
    return value


def _required_int(raw: Mapping[str, object], key: str) -> int:
    value = raw.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ProfileError(f"配置字段 {key} 必须是整数")
    return value
