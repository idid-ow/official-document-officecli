"""项目语义操作到特定 OfficeCLI 命令契约的适配层。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping, Protocol, Sequence

from .runner import Completed, OfficeCliProcess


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

    def create(self, path: Path, locale: str = "zh-CN") -> Completed:
        return self.process.run(["create", str(path), "--locale", locale, "--json"])

    def open(self, path: Path) -> Completed:
        return self.process.run(["open", str(path), "--json"])

    def close(self, path: Path) -> Completed:
        return self.process.run(["close", str(path), "--json"])

    def batch(self, path: Path, commands: Sequence[Mapping[str, object]]) -> Completed:
        # 1.0.135 的 Windows stdin 路径会误解非 ASCII UTF-8；Unicode 转义保持语义。
        payload = json.dumps(commands, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
        return self.process.run(
            ["batch", str(path), "--stop-on-error", "--json"],
            input_bytes=payload,
        )

    def validate(self, path: Path) -> Completed:
        return self.process.run(["validate", str(path), "--json"], no_resident=True)

    def view(self, path: Path, mode: str, *extra: str) -> Completed:
        return self.process.run(
            ["view", str(path), mode, *extra, "--json"],
            no_resident=True,
        )

    def get(self, path: Path, node_path: str, *extra: str) -> Completed:
        return self.process.run(
            ["get", str(path), node_path, *extra, "--json"],
            no_resident=True,
        )

    def query(self, path: Path, selector: str) -> Completed:
        return self.process.run(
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
        return self.process.run(args, no_resident=True)

    def render_html(self, path: Path, output: Path) -> Completed:
        return self.process.run(
            ["view", str(path), "html", "-o", str(output)],
            no_resident=True,
        )
