"""OfficeCLI 发现、版本检查与安全子进程调用。"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Callable, Mapping, Sequence


VERSION_RE = re.compile(r"(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)")
Invoke = Callable[..., object]


class OfficeCliError(RuntimeError):
    """OfficeCLI 缺失、不兼容或命令失败。"""


@dataclass(frozen=True)
class Completed:
    stdout: str
    stderr: str


def locate_officecli(
    explicit: Path | None = None,
    env: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    platform: str = sys.platform,
    local_app_data: Path | None = None,
) -> Path:
    """按显式参数、环境变量、PATH、Windows 默认路径定位。"""

    environment = os.environ if env is None else env
    candidates: list[Path | None] = [explicit]
    env_value = environment.get("OFFICECLI_BIN")
    candidates.append(Path(env_value) if env_value else None)
    found = which("officecli")
    candidates.append(Path(found) if found else None)
    if platform == "win32":
        local = local_app_data
        if local is None and environment.get("LOCALAPPDATA"):
            local = Path(environment["LOCALAPPDATA"])
        if local is not None:
            candidates.append(local / "OfficeCLI" / "officecli.exe")

    for candidate in candidates:
        if candidate is not None and candidate.is_file():
            return candidate.resolve()
    raise OfficeCliError("未找到 OfficeCLI；请先按 https://officecli.ai 的官方说明安装")


class OfficeCliProcess:
    """只负责 OfficeCLI 版本探测与安全子进程调用。"""

    def __init__(self, executable: Path, invoke: Invoke = subprocess.run) -> None:
        self.executable = executable
        self.invoke = invoke

    def version(self) -> tuple[int, int, int]:
        completed = self.run(["--version"])
        match = VERSION_RE.search(completed.stdout)
        if match is None:
            raise OfficeCliError("无法解析 OfficeCLI 版本")
        return tuple(int(match.group(name)) for name in ("major", "minor", "patch"))

    def run(
        self,
        args: Sequence[str],
        input_bytes: bytes | None = None,
        *,
        no_resident: bool = False,
    ) -> Completed:
        environment = os.environ.copy()
        if no_resident:
            environment["OFFICECLI_NO_AUTO_RESIDENT"] = "1"
        result = self.invoke(
            [str(self.executable), *[str(arg) for arg in args]],
            input=input_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            env=environment,
            check=False,
        )
        returncode = int(getattr(result, "returncode"))
        stdout = _decode(getattr(result, "stdout"))
        stderr = _decode(getattr(result, "stderr"))
        if returncode != 0:
            stage = args[0] if args else "unknown"
            raise OfficeCliError(f"OfficeCLI {stage} 失败（退出码 {returncode}；stderr 已脱敏）")
        return Completed(stdout=stdout, stderr=stderr)

def _decode(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8-sig", errors="replace")
    if isinstance(value, str):
        return value
    return ""
