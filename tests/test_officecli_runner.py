"""OfficeCLI 进程边界与版本门槛测试。"""

from pathlib import Path
from types import SimpleNamespace
import json

import pytest

from officecli_export.runner import OfficeCliError, OfficeCliRunner, locate_officecli


class FakeInvoke:
    def __init__(self, stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0) -> None:
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode
        self.calls: list[dict[str, object]] = []

    def __call__(self, args: list[str], **kwargs: object) -> SimpleNamespace:
        self.calls.append({"args": args, **kwargs})
        return SimpleNamespace(stdout=self.stdout, stderr=self.stderr, returncode=self.returncode)


def executable(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    return path


def test_locator_prefers_explicit_then_env_then_path(tmp_path: Path) -> None:
    explicit = executable(tmp_path / "explicit.exe")
    env_path = executable(tmp_path / "env.exe")
    path_value = executable(tmp_path / "path.exe")
    result = locate_officecli(explicit, {"OFFICECLI_BIN": str(env_path)}, lambda _: str(path_value), "linux", None)
    assert result == explicit.resolve()


def test_locator_uses_windows_default_last(tmp_path: Path) -> None:
    expected = executable(tmp_path / "OfficeCLI" / "officecli.exe")
    result = locate_officecli(None, {}, lambda _: None, "win32", tmp_path)
    assert result == expected.resolve()


def test_locator_reports_official_install_url(tmp_path: Path) -> None:
    with pytest.raises(OfficeCliError, match="https://officecli.ai"):
        locate_officecli(None, {}, lambda _: None, "linux", tmp_path)


def test_version_check_rejects_old_version() -> None:
    invoke = FakeInvoke(stdout=b"officecli 1.0.134\n")
    runner = OfficeCliRunner(Path("officecli"), invoke=invoke)
    with pytest.raises(OfficeCliError, match="至少需要 1.0.135"):
        runner.check_version()


def test_batch_uses_argv_utf8_stdin_and_no_shell() -> None:
    invoke = FakeInvoke(stdout=b'{"success":true}')
    runner = OfficeCliRunner(Path("officecli"), invoke=invoke)
    runner.batch(
        Path("含空格.docx"),
        [{"command": "add", "parent": "/body", "type": "paragraph", "props": {"text": "$15\n中文"}}],
    )
    call = invoke.calls[-1]
    assert call["args"] == ["officecli", "batch", "含空格.docx", "--stop-on-error", "--json"]
    assert call["shell"] is False
    assert isinstance(call["input"], bytes)
    assert call["input"].isascii()
    assert b"\\u4e2d\\u6587" in call["input"]
    decoded = json.loads(call["input"].decode("utf-8"))
    assert decoded[0]["props"]["text"] == "$15\n中文"


def test_process_error_redacts_document_content() -> None:
    invoke = FakeInvoke(stderr="失败：正文秘密内容".encode(), returncode=7)
    runner = OfficeCliRunner(Path("officecli"), invoke=invoke)
    with pytest.raises(OfficeCliError) as caught:
        runner.run(["validate", "secret.docx"])
    message = str(caught.value)
    assert "退出码 7" in message
    assert "正文秘密内容" not in message
