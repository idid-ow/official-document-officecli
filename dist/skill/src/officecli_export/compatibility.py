"""OfficeCLI 推荐版本策略的加载与兼容适配器选择。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib
from typing import Set

from .adapter import OfficeCliAdapter, OfficeCliAdapterV1
from .runner import OfficeCliProcess


VERSION_RE = re.compile(r"(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)")
POLICY_FIELDS = {"schema_version", "recommended_version", "adapter"}


class CompatibilityError(ValueError):
    """OfficeCLI 推荐版本策略缺失或无效。"""


@dataclass(frozen=True)
class OfficeCliPolicy:
    recommended_version: tuple[int, int, int]
    adapter: str


ADAPTERS = {"v1": OfficeCliAdapterV1}


def parse_version(value: str) -> tuple[int, int, int]:
    match = VERSION_RE.fullmatch(value)
    if match is None:
        raise CompatibilityError(f"OfficeCLI version 必须是三段式版本号：{value!r}")
    return tuple(int(match.group(name)) for name in ("major", "minor", "patch"))


def load_officecli_policy(path: Path, registered_adapters: Set[str]) -> OfficeCliPolicy:
    if not path.is_file():
        raise CompatibilityError(f"缺少 OfficeCLI 推荐版本策略：{path}")
    with path.open("rb") as handle:
        raw = tomllib.load(handle)

    unknown = set(raw) - POLICY_FIELDS
    if unknown:
        raise CompatibilityError(f"OfficeCLI 推荐版本策略包含未知字段：{', '.join(sorted(unknown))}")
    if raw.get("schema_version") != 1:
        raise CompatibilityError("OfficeCLI 推荐版本策略 schema_version 仅支持 1")

    version_text = raw.get("recommended_version")
    if not isinstance(version_text, str):
        raise CompatibilityError("OfficeCLI 推荐版本策略 recommended_version 必须是字符串")
    try:
        recommended_version = parse_version(version_text)
    except CompatibilityError as error:
        raise CompatibilityError(
            f"OfficeCLI 推荐版本策略 recommended_version 无效：{version_text!r}"
        ) from error

    adapter = raw.get("adapter")
    if not isinstance(adapter, str) or not adapter:
        raise CompatibilityError("OfficeCLI 推荐版本策略 adapter 必须是非空字符串")
    if adapter not in registered_adapters:
        raise CompatibilityError(f"OfficeCLI 推荐版本策略引用未注册适配器：{adapter}")

    return OfficeCliPolicy(recommended_version, adapter)


def create_officecli_adapter(
    process: OfficeCliProcess, policy_path: Path
) -> OfficeCliAdapter:
    policy = load_officecli_policy(policy_path, set(ADAPTERS))
    version = process.version()
    return ADAPTERS[policy.adapter](process, version, policy.recommended_version)
