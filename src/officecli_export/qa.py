"""OfficeCLI DOCX 的结构与内容交付门槛。"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Mapping

from .profiles import ExportProfile
from .runner import OfficeCliError, OfficeCliRunner


PLACEHOLDER_RE = re.compile(
    r"[\[【][^\]】\n]{0,30}[\]】]|待核实|待补充|\{\{[^}]+\}\}|\$[A-Za-z_]+\$|X{2,}|×{2,}"
)
ESCAPE_RE = re.compile(r"\\[nt$]")


@dataclass(frozen=True)
class QaIssue:
    code: str
    message: str


@dataclass(frozen=True)
class QaReport:
    failures: tuple[QaIssue, ...]
    warnings: tuple[QaIssue, ...]
    visual_backend: str = "not_visual_verified"

    @property
    def passed(self) -> bool:
        return not self.failures

    def require_pass(self) -> None:
        if self.failures:
            codes = ", ".join(issue.code for issue in self.failures)
            raise OfficeCliError(f"DOCX 质量门槛未通过：{codes}")

    def to_mapping(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "failures": [issue.__dict__ for issue in self.failures],
            "warnings": [issue.__dict__ for issue in self.warnings],
            "visual_backend": self.visual_backend,
        }


def run_qa(
    runner: OfficeCliRunner,
    path: Path,
    profile: ExportProfile,
    visual: bool = False,
) -> QaReport:
    """最小门槛；完整 issues/outline/视觉解释在质量切片扩展。"""

    del profile
    failures: list[QaIssue] = []
    warnings: list[QaIssue] = []
    runner.validate(path)
    text_result = runner.view(path, "text", "--max-lines", "400")
    text = _extract_text(text_result.stdout)
    if PLACEHOLDER_RE.search(text):
        failures.append(QaIssue("content.placeholder", "检测到未确认占位符"))
    if ESCAPE_RE.search(text):
        failures.append(QaIssue("content.escape", "检测到字面转义字符"))
    fields = runner.query(path, "field[fieldType=page]")
    if _result_count(fields.stdout) < 2:
        failures.append(QaIssue("field.page", "缺少奇偶页 PAGE 字段"))
    if visual:
        warnings.append(QaIssue("visual.pending", "需通过 contact sheet 完成视觉核验"))
    return QaReport(tuple(failures), tuple(warnings))


def _extract_text(raw: str) -> str:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            elements = data.get("elements")
            if isinstance(elements, list):
                texts = [item.get("text", "") for item in elements if isinstance(item, dict)]
                return "\n".join(text for text in texts if isinstance(text, str))
    return "\n".join(_walk_strings(payload))


def _walk_strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        strings: list[str] = []
        for item in value.values():
            strings.extend(_walk_strings(item))
        return strings
    if isinstance(value, list):
        strings = []
        for item in value:
            strings.extend(_walk_strings(item))
        return strings
    return []


def _result_count(raw: str) -> int:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return raw.count("fieldType=page") + raw.count("field=page")
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    if isinstance(data, dict):
        for key in ("results", "Results"):
            results = data.get(key)
            if isinstance(results, list):
                return len(results)
    return 0
