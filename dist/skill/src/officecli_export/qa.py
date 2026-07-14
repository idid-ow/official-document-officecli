"""OfficeCLI DOCX 的结构、内容、issues 与字段交付门槛。"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import tomllib
from typing import Mapping

from .adapter import OfficeCliAdapter, OfficeCliContractError, contract_error
from .profiles import ExportProfile
from .runner import OfficeCliError


PLACEHOLDER_RE = re.compile(
    r"[\[【][^\]】\n]{0,30}[\]】]|待核实|待补充|\{\{[^}]+\}\}|"
    r"\$[A-Za-z_][A-Za-z0-9_]*\$|[Xx×]{2,}|模板说明|内部说明|仅供模板"
)
ESCAPE_RE = re.compile(r"\\[nt$]")
REQUIRED_STYLES = ("OfficialTitle", "OfficialBody")


class QaConfigError(ValueError):
    """QA profile 缺失或无效。"""


@dataclass(frozen=True)
class AllowedIssue:
    code: str
    paths: frozenset[str]
    reason: str


@dataclass(frozen=True)
class QaPolicy:
    schema_version: int
    allow: tuple[AllowedIssue, ...]

    def match(self, code: str, path: str) -> AllowedIssue | None:
        for item in self.allow:
            if item.code == code and path in item.paths:
                return item
        return None


@dataclass(frozen=True)
class QaIssue:
    code: str
    message: str
    path: str | None = None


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


def load_qa_policy(path: Path | None = None) -> QaPolicy:
    profile_path = path or (
        Path(__file__).resolve().parents[2]
        / "prompts"
        / "qa-profiles"
        / "official-standard.toml"
    )
    if not profile_path.is_file():
        raise QaConfigError(f"缺少 QA profile：{profile_path}")
    with profile_path.open("rb") as handle:
        raw = tomllib.load(handle)
    unknown = sorted(set(raw) - {"schema_version", "allow"})
    if unknown:
        raise QaConfigError(f"QA profile 包含未知字段：{', '.join(unknown)}")
    if raw.get("schema_version") != 1:
        raise QaConfigError("QA profile schema_version 仅支持 1")

    rules: list[AllowedIssue] = []
    allow = raw.get("allow", [])
    if not isinstance(allow, list):
        raise QaConfigError("QA profile allow 必须是数组")
    for index, value in enumerate(allow):
        if not isinstance(value, Mapping):
            raise QaConfigError(f"QA profile allow[{index}] 必须是对象")
        code = value.get("code")
        paths = value.get("paths")
        reason = value.get("reason")
        if not isinstance(code, str) or not code:
            raise QaConfigError(f"QA profile allow[{index}].code 必须是非空字符串")
        if not isinstance(paths, list) or not paths or any(not isinstance(item, str) for item in paths):
            raise QaConfigError(f"QA profile allow[{index}].paths 必须是非空字符串数组")
        if not isinstance(reason, str) or not reason.strip():
            raise QaConfigError(f"QA profile allow[{index}].reason 必须是非空字符串")
        rules.append(AllowedIssue(code, frozenset(paths), reason.strip()))
    return QaPolicy(1, tuple(rules))


def run_qa(
    runner: OfficeCliAdapter,
    path: Path,
    profile: ExportProfile,
    visual: bool = False,
) -> QaReport:
    """按固定顺序运行 OfficeCLI 门禁，未知 issues 默认失败。"""

    del profile
    policy = load_qa_policy()
    failures: list[QaIssue] = []
    warnings: list[QaIssue] = []

    validate_ok = _call(failures, "officecli.validate", "OfficeCLI validate 失败", runner.validate, path)
    outline = _call_view(failures, runner, path, "outline")
    text_result = _call_view(failures, runner, path, "text", "--max-lines", "400")
    issues_result = _call_view(failures, runner, path, "issues", "--limit", "1000")

    if outline is not None:
        paragraphs, headings = _outline_counts(outline)
        if paragraphs < 1:
            failures.append(QaIssue("structure.body", "正文没有可识别段落"))
        if not headings:
            failures.append(QaIssue("structure.title", "缺少可识别标题"))

    if text_result is not None:
        text = _extract_text(text_result)
        if PLACEHOLDER_RE.search(text):
            failures.append(QaIssue("content.placeholder", "检测到未确认占位符"))
        if ESCAPE_RE.search(text):
            failures.append(QaIssue("content.escape", "检测到字面转义字符"))

    if issues_result is not None:
        for code, message, issue_path in _extract_officecli_issues(issues_result, runner):
            allowed = policy.match(code, issue_path)
            if allowed is None:
                failures.append(QaIssue(f"officecli.issue.{code}", message, issue_path or None))
            else:
                warnings.append(
                    QaIssue(
                        f"officecli.allowed.{code}",
                        f"{message}（允许原因：{allowed.reason}）",
                        issue_path,
                    )
                )

    for style_id in REQUIRED_STYLES:
        result = _call_query(failures, runner, path, f"style[id={style_id}]")
        if result is not None and _result_count(result, runner) < 1:
            failures.append(QaIssue(f"style.{style_id}", f"缺少命名样式 {style_id}"))
    fields = _call_query(failures, runner, path, "field[fieldType=page]")
    if fields is not None and _result_count(fields, runner) < 2:
        failures.append(QaIssue("field.page", "缺少奇偶页 PAGE 字段"))

    if not validate_ok:
        # 保留后续诊断结果，但 validate 失败始终是硬失败。
        pass
    if visual:
        warnings.append(QaIssue("visual.pending", "需通过 Word contact sheet 完成视觉核验"))
    return QaReport(tuple(failures), tuple(warnings), "not_visual_verified")


def _call(
    failures: list[QaIssue],
    code: str,
    message: str,
    function: object,
    *args: object,
) -> bool:
    try:
        function(*args)  # type: ignore[operator]
        return True
    except OfficeCliContractError:
        raise
    except OfficeCliError:
        failures.append(QaIssue(code, message))
        return False


def _call_view(
    failures: list[QaIssue],
    runner: OfficeCliAdapter,
    path: Path,
    mode: str,
    *extra: str,
) -> str | None:
    try:
        return runner.view(path, mode, *extra).stdout
    except OfficeCliContractError:
        raise
    except OfficeCliError:
        failures.append(QaIssue(f"officecli.view.{mode}", f"OfficeCLI view {mode} 失败"))
        return None


def _call_query(
    failures: list[QaIssue], runner: OfficeCliAdapter, path: Path, selector: str
) -> str | None:
    try:
        return runner.query(path, selector).stdout
    except OfficeCliContractError:
        raise
    except OfficeCliError:
        failures.append(QaIssue("officecli.query", f"OfficeCLI query 失败：{selector}"))
        return None


def _outline_counts(raw: str) -> tuple[int, list[object]]:
    payload = _json_mapping(raw)
    data = payload.get("data", {})
    if not isinstance(data, Mapping):
        return 0, []
    paragraphs = data.get("paragraphs", 0)
    headings = data.get("headings", [])
    return (
        paragraphs if isinstance(paragraphs, int) and not isinstance(paragraphs, bool) else 0,
        headings if isinstance(headings, list) else [],
    )


def _extract_officecli_issues(
    raw: str, runner: OfficeCliAdapter
) -> list[tuple[str, str, str]]:
    payload = _json_mapping(raw)
    data = payload.get("data")
    if not isinstance(data, Mapping) or "issues" not in data:
        raise contract_error(runner.version, runner.recommended_version, "view issues 响应解析")
    issues = data.get("issues")
    if not isinstance(issues, list):
        raise contract_error(runner.version, runner.recommended_version, "view issues 响应解析")
    result: list[tuple[str, str, str]] = []
    for value in issues:
        if not isinstance(value, Mapping):
            result.append(("invalid-issue", "OfficeCLI issue 不是对象", ""))
            continue
        code = value.get("code", value.get("type", "unknown"))
        message = value.get("message", value.get("description", code))
        issue_path = value.get("path", value.get("location", ""))
        result.append(
            (
                str(code) if code else "unknown",
                str(message) if message else "OfficeCLI 报告未知问题",
                str(issue_path) if issue_path else "",
            )
        )
    return result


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


def _result_count(raw: str, runner: OfficeCliAdapter) -> int:
    payload = _json_mapping(raw)
    data = payload.get("data", {})
    if isinstance(data, Mapping):
        for key in ("results", "Results"):
            results = data.get(key)
            if isinstance(results, list):
                return len(results)
        matches = data.get("matches")
        if isinstance(matches, int) and not isinstance(matches, bool):
            return matches
    raise contract_error(runner.version, runner.recommended_version, "query 响应解析")


def _json_mapping(raw: str) -> Mapping[str, object]:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, Mapping) else {}
