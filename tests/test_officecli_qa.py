"""OfficeCLI DOCX 固定质量门槛测试。"""

import json
from pathlib import Path

import pytest

from officecli_export.adapter import OfficeCliContractError
from officecli_export.profiles import load_export_profile
from officecli_export.qa import QaConfigError, load_qa_policy, run_qa
from officecli_export.runner import Completed


REPO_ROOT = Path(__file__).resolve().parents[1]


class FakeRunner:
    version = (1, 0, 136)
    recommended_version = (1, 0, 135)

    def __init__(self) -> None:
        self.text = "结构完整的正文"
        self.issues: list[dict[str, object]] = []
        self.paragraphs = 3
        self.headings: list[dict[str, object]] = [
            {"text": "测试标题", "style": "公文标题", "level": 1}
        ]
        self.style_counts = {"OfficialTitle": 1, "OfficialBody": 1}
        self.page_fields = 2
        self.issues_payload: object | None = None
        self.query_payload: object | None = None
        self.calls: list[str] = []

    def validate(self, path: Path) -> Completed:
        self.calls.append("validate")
        return Completed('{"success":true}', "")

    def view(self, path: Path, mode: str, *extra: str) -> Completed:
        self.calls.append(f"view:{mode}")
        if mode == "outline":
            payload = {"data": {"paragraphs": self.paragraphs, "headings": self.headings}}
        elif mode == "text":
            payload = {"data": {"elements": [{"text": self.text}]}}
        elif mode == "issues":
            payload = self.issues_payload or {
                "data": {"count": len(self.issues), "issues": self.issues}
            }
        else:
            raise AssertionError(mode)
        return Completed(json.dumps(payload, ensure_ascii=False), "")

    def query(self, path: Path, selector: str) -> Completed:
        self.calls.append(f"query:{selector}")
        if self.query_payload is not None:
            return Completed(json.dumps(self.query_payload), "")
        if selector.startswith("style[id="):
            style_id = selector.removeprefix("style[id=").removesuffix("]")
            count = self.style_counts.get(style_id, 0)
        else:
            count = self.page_fields
        return Completed(json.dumps({"data": {"results": [{}] * count}}), "")


@pytest.fixture
def profile():
    return load_export_profile("通知", REPO_ROOT)


def test_qa_rejects_placeholder_and_escape_leaks(profile) -> None:
    runner = FakeRunner()
    runner.text = r"正文含[待核实]与\n字面量"

    report = run_qa(runner, Path("sample.docx"), profile, visual=False)

    assert {issue.code for issue in report.failures} == {
        "content.placeholder",
        "content.escape",
    }


def test_unknown_officecli_issue_fails_closed(profile) -> None:
    runner = FakeRunner()
    runner.issues = [
        {"code": "new-unknown-rule", "message": "unexpected", "path": "/body/p[3]"}
    ]

    report = run_qa(runner, Path("sample.docx"), profile, visual=False)

    assert report.passed is False
    assert {issue.code for issue in report.failures} == {"officecli.issue.new-unknown-rule"}


def test_malformed_officecli_issues_response_recommends_verified_version(profile) -> None:
    runner = FakeRunner()
    runner.issues_payload = {"data": {"count": 0}}

    with pytest.raises(OfficeCliContractError) as caught:
        run_qa(runner, Path("sample.docx"), profile, visual=False)

    assert "issues" in str(caught.value)
    assert "1.0.136" in str(caught.value)
    assert "推荐版本为 1.0.135" in str(caught.value)


def test_malformed_query_response_recommends_verified_version(profile) -> None:
    runner = FakeRunner()
    runner.query_payload = {"data": {"unexpected": []}}

    with pytest.raises(OfficeCliContractError, match="推荐版本为 1.0.135"):
        run_qa(runner, Path("sample.docx"), profile, visual=False)


def test_allowlisted_issue_requires_matching_code_and_path(profile) -> None:
    runner = FakeRunner()
    runner.issues = [
        {
            "code": "body-paragraph-missing-first-line-indent",
            "message": "标题不缩进",
            "path": "/body/p[1]",
        }
    ]

    report = run_qa(runner, Path("sample.docx"), profile, visual=False)

    assert report.passed is True
    assert {warning.code for warning in report.warnings} == {
        "officecli.allowed.body-paragraph-missing-first-line-indent"
    }


def test_qa_checks_outline_styles_and_live_page_fields(profile) -> None:
    runner = FakeRunner()
    runner.paragraphs = 0
    runner.headings = []
    runner.style_counts["OfficialTitle"] = 0
    runner.page_fields = 1

    report = run_qa(runner, Path("sample.docx"), profile, visual=True)

    assert {issue.code for issue in report.failures} == {
        "structure.body",
        "structure.title",
        "style.OfficialTitle",
        "field.page",
    }
    assert report.visual_backend == "not_visual_verified"
    assert "visual.pending" in {warning.code for warning in report.warnings}


def test_qa_runs_officecli_checks_in_fixed_order(profile) -> None:
    runner = FakeRunner()

    run_qa(runner, Path("sample.docx"), profile, visual=False)

    assert runner.calls == [
        "validate",
        "view:outline",
        "view:text",
        "view:issues",
        "query:style[id=OfficialTitle]",
        "query:style[id=OfficialBody]",
        "query:field[fieldType=page]",
    ]


def test_qa_policy_rejects_allow_rule_without_reason(tmp_path: Path) -> None:
    path = tmp_path / "invalid.toml"
    path.write_text(
        'schema_version = 1\n'
        '[[allow]]\ncode = "some-rule"\npaths = ["/body/p[1]"]\nreason = ""\n',
        encoding="utf-8",
    )

    with pytest.raises(QaConfigError, match="reason") as caught:
        load_qa_policy(path)
    assert "推荐版本" not in str(caught.value)


def test_qa_policy_contains_no_version_policy() -> None:
    policy = load_qa_policy()

    assert not hasattr(policy, "officecli_min_version")


def test_qa_policy_rejects_reintroduced_version_key(tmp_path: Path) -> None:
    path = tmp_path / "drift.toml"
    path.write_text(
        'schema_version = 1\nofficecli_min_version = "1.0.135"\n',
        encoding="utf-8",
    )

    with pytest.raises(QaConfigError, match="未知字段.*officecli_min_version"):
        load_qa_policy(path)
