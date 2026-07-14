"""OfficeCLI 精确版本锁的加载与兼容适配器选择。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib
from types import MappingProxyType
from typing import Mapping, Set

from .adapter import OfficeCliAdapter, OfficeCliAdapterV1_0_135
from .runner import OfficeCliProcess


VERSION_RE = re.compile(r"(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)")


class CompatibilityError(ValueError):
    """兼容锁缺失、无效或没有登记当前 OfficeCLI 版本。"""


@dataclass(frozen=True)
class CompatibilityLock:
    adapters: Mapping[tuple[int, int, int], str]

    def supported_text(self) -> str:
        return "、".join(".".join(map(str, value)) for value in sorted(self.adapters))


ADAPTERS = {"v1_0_135": OfficeCliAdapterV1_0_135}


def parse_version(value: str) -> tuple[int, int, int]:
    match = VERSION_RE.fullmatch(value)
    if match is None:
        raise CompatibilityError(f"OfficeCLI version 必须是三段式版本号：{value!r}")
    return tuple(int(match.group(name)) for name in ("major", "minor", "patch"))


def load_compatibility_lock(path: Path, registered_adapters: Set[str]) -> CompatibilityLock:
    if not path.is_file():
        raise CompatibilityError(f"缺少 OfficeCLI 兼容锁：{path}")
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    if raw.get("schema_version") != 1:
        raise CompatibilityError("OfficeCLI 兼容锁 schema_version 仅支持 1")
    versions = raw.get("versions")
    if not isinstance(versions, list) or not versions:
        raise CompatibilityError("OfficeCLI 兼容锁 versions 必须是非空数组")

    adapters: dict[tuple[int, int, int], str] = {}
    for index, item in enumerate(versions):
        if not isinstance(item, dict):
            raise CompatibilityError(f"OfficeCLI 兼容锁 versions[{index}] 必须是对象")
        version_text = item.get("version")
        adapter = item.get("adapter")
        if not isinstance(version_text, str):
            raise CompatibilityError(f"OfficeCLI 兼容锁 versions[{index}].version 必须是字符串")
        if not isinstance(adapter, str) or not adapter:
            raise CompatibilityError(f"OfficeCLI 兼容锁 versions[{index}].adapter 必须是非空字符串")
        if adapter not in registered_adapters:
            raise CompatibilityError(f"OfficeCLI 兼容锁引用未注册适配器：{adapter}")
        version = parse_version(version_text)
        if version in adapters:
            raise CompatibilityError(f"OfficeCLI 兼容锁包含重复版本：{version_text}")
        adapters[version] = adapter
    return CompatibilityLock(MappingProxyType(adapters))


def create_officecli_adapter(
    process: OfficeCliProcess, lock_path: Path
) -> OfficeCliAdapter:
    lock = load_compatibility_lock(lock_path, set(ADAPTERS))
    version = process.version()
    adapter_name = lock.adapters.get(version)
    if adapter_name is None:
        actual = ".".join(map(str, version))
        raise CompatibilityError(
            f"OfficeCLI {actual} 未经本项目验证；当前仅支持 {lock.supported_text()}。"
            "请安装受支持版本，或先为新版本增加适配器和契约测试。"
        )
    return ADAPTERS[adapter_name](process, version)
