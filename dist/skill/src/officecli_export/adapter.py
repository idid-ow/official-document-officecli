"""项目语义操作到特定 OfficeCLI 命令契约的适配层。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping, Protocol, Sequence

from .runner import Completed, OfficeCliError, OfficeCliProcess


class OfficeCliContractError(OfficeCliError):
    """OfficeCLI 命令或响应不符合项目当前使用的接口契约。"""


def format_version(version: tuple[int, int, int]) -> str:
    return ".".join(map(str, version))


def contract_error(
    actual: tuple[int, int, int],
    recommended: tuple[int, int, int],
    stage: str,
) -> OfficeCliContractError:
    return OfficeCliContractError(
        f"OfficeCLI {format_version(actual)} 执行 {stage} 失败。"
        "当前接口可能与项目契约不兼容；"
        f"推荐版本为 {format_version(recommended)}。"
        "请确认后再安装或切换版本。"
    )


class OfficeCliAdapter(Protocol):
    version: tuple[int, int, int]
    recommended_version: tuple[int, int, int]

    def create(self, path: Path, locale: str = "zh-CN") -> Completed: ...
    def open(self, path: Path) -> Completed: ...
    def close(self, path: Path) -> Completed: ...
    def batch(self, path: Path, commands: Sequence[Mapping[str, object]]) -> Completed: ...
    def validate(self, path: Path) -> Completed: ...
    def view(self, path: Path, mode: str, *extra: str) -> Completed: ...
    def get(self, path: Path, node_path: str, *extra: str) -> Completed: ...
    def query(self, path: Path, selector: str) -> Completed: ...
    def screenshot_native(self, path: Path, output: Path, page: int = 0) -> Completed: ...
    def render_html(self, path: Path, output: Path) -> Completed: ...


class OfficeCliAdapterV1:
    """项目当前使用的 OfficeCLI V1 命令与传输契约。"""

    def __init__(
        self,
        process: OfficeCliProcess,
        version: tuple[int, int, int],
        recommended_version: tuple[int, int, int],
    ) -> None:
        self.process = process
        self.version = version
        self.recommended_version = recommended_version

    def _run(
        self,
        stage: str,
        args: Sequence[str],
        input_bytes: bytes | None = None,
        *,
        no_resident: bool = False,
        expect_json: bool = True,
    ) -> Completed:
        try:
            completed = self.process.run(
                args,
                input_bytes=input_bytes,
                no_resident=no_resident,
            )
        except OfficeCliError as error:
            raise contract_error(self.version, self.recommended_version, stage) from error

        if expect_json:
            try:
                payload = json.loads(completed.stdout)
            except json.JSONDecodeError as error:
                raise contract_error(self.version, self.recommended_version, stage) from error
            if not isinstance(payload, Mapping) or payload.get("success") is False:
                raise contract_error(self.version, self.recommended_version, stage)
        return completed

    def create(self, path: Path, locale: str = "zh-CN") -> Completed:
        return self._run("create", ["create", str(path), "--locale", locale, "--json"])

    def open(self, path: Path) -> Completed:
        return self._run("open", ["open", str(path), "--json"])

    def close(self, path: Path) -> Completed:
        return self._run("close", ["close", str(path), "--json"])

    def batch(self, path: Path, commands: Sequence[Mapping[str, object]]) -> Completed:
        # 1.0.135 的 Windows stdin 路径会误解非 ASCII UTF-8；Unicode 转义保持语义。
        payload = json.dumps(commands, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
        return self._run(
            "batch",
            ["batch", str(path), "--stop-on-error", "--json"],
            input_bytes=payload,
        )

    def validate(self, path: Path) -> Completed:
        return self._run("validate", ["validate", str(path), "--json"], no_resident=True)

    def view(self, path: Path, mode: str, *extra: str) -> Completed:
        return self._run(
            f"view {mode}",
            ["view", str(path), mode, *extra, "--json"],
            no_resident=True,
        )

    def get(self, path: Path, node_path: str, *extra: str) -> Completed:
        return self._run(
            "get",
            ["get", str(path), node_path, *extra, "--json"],
            no_resident=True,
        )

    def query(self, path: Path, selector: str) -> Completed:
        return self._run(
            "query",
            ["query", str(path), selector, "--json"],
            no_resident=True,
        )

    def screenshot_native(self, path: Path, output: Path, page: int = 0) -> Completed:
        args = ["view", str(path), "screenshot", "--render", "native", "-o", str(output)]
        if page > 0:
            args.extend(
                [
                    "--page",
                    str(page),
                    "--screenshot-width",
                    "2400",
                    "--screenshot-height",
                    "1800",
                ]
            )
        else:
            args.extend(["--grid", "auto"])
        return self._run(
            "view screenshot",
            args,
            no_resident=True,
            expect_json=False,
        )

    def render_html(self, path: Path, output: Path) -> Completed:
        return self._run(
            "view html",
            ["view", str(path), "html", "-o", str(output)],
            no_resident=True,
            expect_json=False,
        )
