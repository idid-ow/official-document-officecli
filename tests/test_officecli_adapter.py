"""OfficeCLI V1 语义适配器契约测试。"""

import json
from pathlib import Path

import pytest

from officecli_export.adapter import OfficeCliAdapterV1, OfficeCliContractError
from officecli_export.runner import Completed, OfficeCliError


class FakeProcess:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], bytes | None, bool]] = []

    def run(
        self,
        args: list[str],
        input_bytes: bytes | None = None,
        *,
        no_resident: bool = False,
    ) -> Completed:
        self.calls.append((args, input_bytes, no_resident))
        return Completed('{"success":true}', "")


def adapter() -> tuple[OfficeCliAdapterV1, FakeProcess]:
    process = FakeProcess()
    return OfficeCliAdapterV1(process, (1, 0, 136), (1, 0, 135)), process


def test_v1_preserves_actual_and_recommended_versions() -> None:
    client, _ = adapter()

    assert client.version == (1, 0, 136)
    assert client.recommended_version == (1, 0, 135)


def test_v1_mutation_commands_use_locked_argv() -> None:
    client, process = adapter()
    path = Path("含空格.docx")

    client.create(path)
    client.open(path)
    client.close(path)

    assert process.calls == [
        (["create", "含空格.docx", "--locale", "zh-CN", "--json"], None, False),
        (["open", "含空格.docx", "--json"], None, False),
        (["close", "含空格.docx", "--json"], None, False),
    ]


def test_v1_batch_uses_ascii_safe_json() -> None:
    client, process = adapter()

    client.batch(
        Path("含空格.docx"),
        [{"command": "add", "props": {"text": "$15\n中文"}}],
    )

    args, payload, no_resident = process.calls[-1]
    assert args == ["batch", "含空格.docx", "--stop-on-error", "--json"]
    assert payload is not None and payload.isascii()
    assert b"\\u4e2d\\u6587" in payload
    assert json.loads(payload.decode("utf-8"))[0]["props"]["text"] == "$15\n中文"
    assert no_resident is False


def test_v1_read_commands_disable_resident_process() -> None:
    client, process = adapter()
    path = Path("a.docx")

    client.validate(path)
    client.view(path, "text", "--max-lines", "20")
    client.get(path, "/body/p[1]", "--content")
    client.query(path, "field[fieldType=page]")

    assert process.calls == [
        (["validate", "a.docx", "--json"], None, True),
        (["view", "a.docx", "text", "--max-lines", "20", "--json"], None, True),
        (["get", "a.docx", "/body/p[1]", "--content", "--json"], None, True),
        (["query", "a.docx", "field[fieldType=page]", "--json"], None, True),
    ]


def test_v1_visual_commands_are_versioned_contracts() -> None:
    client, process = adapter()
    path = Path("a.docx")

    client.screenshot_native(path, Path("sheet.png"), page=0)
    client.screenshot_native(path, Path("page.png"), page=2)
    client.render_html(path, Path("diag.html"))

    assert process.calls == [
        (
            ["view", "a.docx", "screenshot", "--render", "native", "-o", "sheet.png", "--grid", "auto"],
            None,
            True,
        ),
        (
            [
                "view", "a.docx", "screenshot", "--render", "native", "-o", "page.png",
                "--page", "2", "--screenshot-width", "2400", "--screenshot-height", "1800",
            ],
            None,
            True,
        ),
        (["view", "a.docx", "html", "-o", "diag.html"], None, True),
    ]


class FailingProcess:
    def run(self, *args: object, **kwargs: object) -> Completed:
        raise OfficeCliError("失败：正文秘密内容")


def test_command_failure_recommends_verified_version_without_leaking_content() -> None:
    client = OfficeCliAdapterV1(FailingProcess(), (1, 0, 136), (1, 0, 135))

    with pytest.raises(OfficeCliContractError) as caught:
        client.view(Path("a.docx"), "outline")

    message = str(caught.value)
    assert "view outline" in message
    assert "1.0.136" in message
    assert "推荐版本为 1.0.135" in message
    assert "正文秘密内容" not in message


@pytest.mark.parametrize("stdout", ["not-json", "[]", '{"success":false}'])
def test_json_contract_failure_recommends_verified_version(stdout: str) -> None:
    class ResponseProcess:
        def run(self, *args: object, **kwargs: object) -> Completed:
            return Completed(stdout, "")

    client = OfficeCliAdapterV1(ResponseProcess(), (1, 1, 0), (1, 0, 135))

    with pytest.raises(OfficeCliContractError, match="推荐版本为 1.0.135"):
        client.query(Path("a.docx"), "style[id=OfficialTitle]")
