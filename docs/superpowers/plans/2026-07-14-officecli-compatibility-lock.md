# OfficeCLI Compatibility Lock Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a fail-closed, exact-version OfficeCLI compatibility lock and route every OfficeCLI operation through a versioned adapter, while giving README users one copyable `For Agent` installation prompt.

**Architecture:** Keep executable discovery and subprocess safety in a low-level process boundary. Load `assets/officecli-compatibility.toml` as the only supported-version source, resolve the installed version to `OfficeCliAdapterV1_0_135`, and pass that semantic adapter to generation, QA, template rebuild, and visual verification. Unknown versions fail before input parsing or transactional output creation.

**Tech Stack:** Python 3 standard library, TOML via `tomllib`, pytest, PowerShell, OfficeCLI 1.0.135, Microsoft Word native rendering.

---

## File map

- Create `assets/officecli-compatibility.toml`: exact supported-version lock.
- Create `src/officecli_export/compatibility.py`: lock parser, version selection, adapter registry and factory.
- Create `src/officecli_export/adapter.py`: semantic adapter protocol and OfficeCLI 1.0.135 implementation.
- Modify `src/officecli_export/runner.py`: retain only executable discovery, raw subprocess invocation and version parsing.
- Modify `src/officecli_export/cli.py`: construct a locked adapter before reading document input.
- Modify `src/officecli_export/qa.py`: depend on the semantic adapter and remove duplicate minimum-version config.
- Modify `src/officecli_export/templates.py`: rebuild templates only through a locked adapter.
- Create `src/officecli_export/visual.py`: adapter-backed native screenshot and HTML diagnostic entry point.
- Modify `scripts/verify_officecli_visual.ps1`: become a thin wrapper around the Python visual entry point.
- Modify `prompts/qa-profiles/official-standard.toml`: remove the obsolete minimum-version field.
- Modify `src/adapters/skill/build.py`: distribute the lock and adapter runtime.
- Modify `src/adapters/rendering.py`, `README.md`, and generated Skill artifacts: document exact locking and the copyable `For Agent` prompt.
- Add or modify focused tests under `tests/` for every behavior.

### Task 1: Add the exact-version compatibility lock

**Files:**
- Create: `assets/officecli-compatibility.toml`
- Create: `src/officecli_export/compatibility.py`
- Create: `tests/test_officecli_compatibility.py`

- [ ] **Step 1: Write failing lock-parser tests**

```python
from pathlib import Path

import pytest

from officecli_export.compatibility import (
    CompatibilityError,
    load_compatibility_lock,
)


def write_lock(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "officecli-compatibility.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_lock_maps_exact_version_to_adapter(tmp_path: Path) -> None:
    path = write_lock(
        tmp_path,
        'schema_version = 1\n[[versions]]\nversion = "1.0.135"\nadapter = "v1_0_135"\n',
    )
    lock = load_compatibility_lock(path, {"v1_0_135"})
    assert lock.adapters == {(1, 0, 135): "v1_0_135"}


@pytest.mark.parametrize(
    "text, message",
    [
        ('schema_version = 2\n', "schema_version"),
        ('schema_version = 1\n[[versions]]\nversion = "1.0"\nadapter = "v1_0_135"\n', "version"),
        ('schema_version = 1\n[[versions]]\nversion = "1.0.135"\nadapter = "missing"\n', "未注册"),
        (
            'schema_version = 1\n[[versions]]\nversion = "1.0.135"\nadapter = "v1_0_135"\n'
            '[[versions]]\nversion = "1.0.135"\nadapter = "v1_0_135"\n',
            "重复",
        ),
    ],
)
def test_lock_rejects_invalid_config(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(CompatibilityError, match=message):
        load_compatibility_lock(write_lock(tmp_path, text), {"v1_0_135"})
```

- [ ] **Step 2: Run the tests and verify RED**

Run: `python -m pytest tests/test_officecli_compatibility.py -q`

Expected: collection fails because `officecli_export.compatibility` does not exist.

- [ ] **Step 3: Add the lock file and minimal parser**

Create `assets/officecli-compatibility.toml`:

```toml
schema_version = 1

[[versions]]
version = "1.0.135"
adapter = "v1_0_135"
```

Create `src/officecli_export/compatibility.py` with immutable `CompatibilityLock`, strict three-part version parsing, duplicate detection, adapter-name validation, and a `supported_text()` helper. Do not add ranges or override flags.

```python
@dataclass(frozen=True)
class CompatibilityLock:
    adapters: Mapping[tuple[int, int, int], str]

    def supported_text(self) -> str:
        return "、".join(".".join(map(str, value)) for value in sorted(self.adapters))
```

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run: `python -m pytest tests/test_officecli_compatibility.py -q`

Expected: all lock-parser tests pass.

- [ ] **Step 5: Commit**

```powershell
git add assets/officecli-compatibility.toml src/officecli_export/compatibility.py tests/test_officecli_compatibility.py
git commit -m "功能：增加 OfficeCLI 精确版本锁"
```

### Task 2: Split the process boundary from the 1.0.135 adapter

**Files:**
- Create: `src/officecli_export/adapter.py`
- Modify: `src/officecli_export/runner.py`
- Modify: `src/officecli_export/compatibility.py`
- Modify: `src/officecli_export/__init__.py`
- Modify: `tests/test_officecli_runner.py`
- Create: `tests/test_officecli_adapter.py`

- [ ] **Step 1: Write failing exact-selection tests**

Extend `tests/test_officecli_compatibility.py` so a fake process reporting `1.0.135` resolves to `OfficeCliAdapterV1_0_135`, while `1.0.134`, `1.0.136`, and `1.1.0` raise `CompatibilityError` containing both the actual and supported versions.

```python
@pytest.mark.parametrize("actual", [(1, 0, 134), (1, 0, 136), (1, 1, 0)])
def test_factory_rejects_every_unlocked_version(tmp_path: Path, actual) -> None:
    process = FakeProcess(actual)
    with pytest.raises(CompatibilityError) as caught:
        create_officecli_adapter(process, lock_path(tmp_path))
    assert ".".join(map(str, actual)) in str(caught.value)
    assert "1.0.135" in str(caught.value)
```

- [ ] **Step 2: Write failing adapter command-contract tests**

In `tests/test_officecli_adapter.py`, assert exact argv and environment for `create`, `open`, `close`, `batch`, `validate`, `view`, `get`, `query`, native screenshot, and HTML rendering. Retain the existing ASCII-safe JSON assertion for Chinese stdin.

```python
def test_v1_batch_uses_ascii_safe_json() -> None:
    process = FakeProcess()
    adapter = OfficeCliAdapterV1_0_135(process, (1, 0, 135))
    adapter.batch(Path("含空格.docx"), [{"command": "add", "props": {"text": "中文"}}])
    args, payload, no_resident = process.calls[-1]
    assert args == ["batch", "含空格.docx", "--stop-on-error", "--json"]
    assert payload.isascii()
    assert json.loads(payload.decode("utf-8"))[0]["props"]["text"] == "中文"
    assert no_resident is False
```

- [ ] **Step 3: Run focused tests and verify RED**

Run: `python -m pytest tests/test_officecli_compatibility.py tests/test_officecli_adapter.py tests/test_officecli_runner.py -q`

Expected: failures identify the missing factory, process class, and adapter.

- [ ] **Step 4: Implement the low-level process and semantic adapter**

In `runner.py`, retain `locate_officecli`, `Completed`, decoding, redacted process errors, and add:

```python
class OfficeCliProcess:
    def version(self) -> tuple[int, int, int]:
        completed = self.run(["--version"])
        match = VERSION_RE.search(completed.stdout)
        if match is None:
            raise OfficeCliError("无法解析 OfficeCLI 版本")
        return tuple(int(match.group(name)) for name in ("major", "minor", "patch"))
```

Move all command-specific methods and the OfficeCLI 1.0.135 Unicode workaround into `OfficeCliAdapterV1_0_135` in `adapter.py`. Define an `OfficeCliAdapter` protocol exposing the semantic operations and a read-only `version` tuple.

In `compatibility.py`, define the fixed registry and factory:

```python
ADAPTERS = {"v1_0_135": OfficeCliAdapterV1_0_135}


def create_officecli_adapter(process, lock_path):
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
```

Remove `MIN_OFFICECLI_VERSION` from `__init__.py`; the lock is now the only source of support policy.

- [ ] **Step 5: Run focused tests and verify GREEN**

Run: `python -m pytest tests/test_officecli_compatibility.py tests/test_officecli_adapter.py tests/test_officecli_runner.py -q`

Expected: all focused tests pass.

- [ ] **Step 6: Commit**

```powershell
git add src/officecli_export/__init__.py src/officecli_export/runner.py src/officecli_export/adapter.py src/officecli_export/compatibility.py tests/test_officecli_runner.py tests/test_officecli_adapter.py tests/test_officecli_compatibility.py
git commit -m "重构：隔离 OfficeCLI 进程边界与版本适配器"
```

### Task 3: Integrate the locked adapter into generation, QA, and templates

**Files:**
- Modify: `src/officecli_export/cli.py`
- Modify: `src/officecli_export/qa.py`
- Modify: `src/officecli_export/templates.py`
- Modify: `prompts/qa-profiles/official-standard.toml`
- Modify: `tests/test_officecli_cli.py`
- Modify: `tests/test_officecli_qa.py`
- Modify: `tests/test_officecli_templates.py`

- [ ] **Step 1: Write a failing transactional incompatibility test**

Add a CLI test where the located executable reports `1.0.136`, stdin is deliberately invalid JSON, and an existing output contains `original`. Assert the compatibility error wins, stdin is never parsed, output stays unchanged, and no temp DOCX exists.

```python
def test_unlocked_version_fails_before_input_or_output(monkeypatch, tmp_path) -> None:
    output = tmp_path / "成稿.docx"
    output.write_bytes(b"original")
    monkeypatch.setattr(cli, "locate_officecli", lambda *_: Path("officecli"))
    monkeypatch.setattr(cli, "OfficeCliProcess", lambda *_: FakeVersionProcess((1, 0, 136)))
    stderr = StringIO()
    result = cli.main(
        ["--doc-type", "通知", "--output", str(output)],
        stdin=BytesIO(b"not-json"), stdout=StringIO(), stderr=stderr,
    )
    assert result == 2
    assert "1.0.136" in stderr.getvalue()
    assert output.read_bytes() == b"original"
    assert not list(tmp_path.glob("*.tmp.docx"))
```

- [ ] **Step 2: Write failing QA single-source tests**

Update `tests/test_officecli_qa.py` to assert `QaPolicy` contains only schema and allowed issues. Delete tests importing `MIN_OFFICECLI_VERSION`; add a test that the QA TOML rejects any reintroduced `officecli_min_version` key so version policy cannot drift back into QA.

- [ ] **Step 3: Run focused tests and verify RED**

Run: `python -m pytest tests/test_officecli_cli.py tests/test_officecli_qa.py tests/test_officecli_templates.py -q`

Expected: failures show old `OfficeCliRunner` construction and duplicate minimum-version policy.

- [ ] **Step 4: Wire the adapter factory before input parsing**

In `cli.py`, resolve in this order:

```python
executable = locate_officecli(args.officecli_bin)
process = OfficeCliProcess(executable)
adapter = create_officecli_adapter(
    process,
    REPO_ROOT / "assets" / "officecli-compatibility.toml",
)
version = adapter.version
```

Only after those lines may check mode load a profile or generate mode call `read_json_input`. Change generation and QA type hints to `OfficeCliAdapter`.

In `templates.py`, construct the same locked adapter before rebuilding. Remove `officecli_min_version` from the QA profile, `QaPolicy`, parser, and related tests.

- [ ] **Step 5: Run focused tests and verify GREEN**

Run: `python -m pytest tests/test_officecli_cli.py tests/test_officecli_qa.py tests/test_officecli_templates.py -q`

Expected: all focused tests pass.

- [ ] **Step 6: Run the non-integration suite**

Run: `python -m pytest -q -m "not officecli"`

Expected: all tests pass; no test depends on an unlocked OfficeCLI version.

- [ ] **Step 7: Commit**

```powershell
git add src/officecli_export/cli.py src/officecli_export/qa.py src/officecli_export/templates.py prompts/qa-profiles/official-standard.toml tests/test_officecli_cli.py tests/test_officecli_qa.py tests/test_officecli_templates.py
git commit -m "功能：生成与质量检查强制使用版本锁"
```

### Task 4: Route visual verification through the adapter

**Files:**
- Create: `src/officecli_export/visual.py`
- Modify: `scripts/verify_officecli_visual.ps1`
- Create: `tests/test_officecli_visual.py`
- Modify: `tests/test_skill_routers.py`

- [ ] **Step 1: Write failing visual-entry tests**

Test native success, native failure with HTML diagnostic, and unlocked-version refusal. Inject locator/process/adapter dependencies so unit tests do not open Word.

```python
def test_visual_native_success_reports_word_backend(tmp_path) -> None:
    output = tmp_path / "sheet.png"
    adapter = FakeAdapter(native_ok=True)
    result = render_visual(adapter, tmp_path / "a.docx", output, page=0)
    assert result == VisualResult("word", output)
    assert adapter.calls == [("screenshot", tmp_path / "a.docx", output, 0)]


def test_visual_html_is_diagnostic_not_success(tmp_path) -> None:
    adapter = FakeAdapter(native_ok=False, html_ok=True)
    with pytest.raises(VisualVerificationError, match="visual_backend=html"):
        render_visual(adapter, tmp_path / "a.docx", tmp_path / "sheet.png", page=0)
```

- [ ] **Step 2: Add a failing guard against direct PowerShell OfficeCLI calls**

Assert `scripts/verify_officecli_visual.ps1` contains `src.officecli_export.visual` and does not contain `& $OfficeCliBin`, `view $File`, or a manually assembled screenshot argv.

- [ ] **Step 3: Run focused tests and verify RED**

Run: `python -m pytest tests/test_officecli_visual.py tests/test_skill_routers.py -q`

Expected: the Python visual module is missing and the script still calls OfficeCLI directly.

- [ ] **Step 4: Implement adapter-backed visual verification**

Add `screenshot_native(path, output, page)` and `render_html(path, output)` to the adapter protocol and v1 implementation. Implement `visual.py` so it uses the same process, lock, and factory as the main CLI. Native rendering returns zero; HTML fallback writes a diagnostic and returns exit code 3.

Replace the PowerShell body after parameter parsing with a thin call that changes to the package root, builds the Python argv, appends `--officecli-bin` only when the parameter is non-empty, invokes:

```powershell
python -m src.officecli_export.visual --file $File --output $Output --page $Page
```

and propagates `$LASTEXITCODE`. It must not locate or call OfficeCLI itself.

- [ ] **Step 5: Run focused tests and verify GREEN**

Run: `python -m pytest tests/test_officecli_visual.py tests/test_skill_routers.py -q`

Expected: all focused tests pass.

- [ ] **Step 6: Commit**

```powershell
git add src/officecli_export/adapter.py src/officecli_export/visual.py scripts/verify_officecli_visual.ps1 tests/test_officecli_visual.py tests/test_skill_routers.py
git commit -m "重构：视觉核验统一经过 OfficeCLI 适配器"
```

### Task 5: Add the README For Agent installation prompt and agent runtime guidance

**Files:**
- Modify: `README.md`
- Modify: `src/adapters/rendering.py`
- Modify: `tests/test_build_sync.py`
- Modify: `src/adapters/skill/build.py`
- Regenerate: `SKILL.md`
- Regenerate: `dist/skill/**`
- Regenerate: `dist/offline/**`

- [ ] **Step 1: Write failing documentation contract tests**

Add tests that read README and require exactly one heading containing `For Agent`, one complete fenced copy block, the GitHub URL, `dist/skill`, compatibility lock, permission confirmation, verification, and final location report. Also assert no generated user-facing artifact says `1.0.135+` or `1.0.135 或更高版本`.

```python
def test_readme_has_copyable_for_agent_install_prompt() -> None:
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert text.count("For Agent") == 1
    required = (
        "https://github.com/idid-ow/official-document-officecli",
        "dist/skill", "兼容锁", "管理员权限", "先说明", "生成测试",
        "OfficeCLI 版本", "可执行文件位置", "Skill 安装目录", "测试文件位置",
    )
    assert all(item in text for item in required)
```

- [ ] **Step 2: Run documentation tests and verify RED**

Run: `python -m pytest tests/test_build_sync.py -q`

Expected: README lacks the For Agent copy block and generated text still advertises a minimum version.

- [ ] **Step 3: Rewrite the README entry path**

Put a short project outcome and natural-language usage first. Add one fenced `For Agent` block that users copy to an agent; use the approved wording from the design spec and require the agent to read README/SKILL, inspect the exact lock, detect the host Skill directory, ask before system changes, install `dist/skill`, run a minimal DOCX test, and report all locations.

Keep manual clone, schema, stdin, and advanced QA commands under an “高级用法／开发者” section. Add a post-install example:

```text
帮我生成一份《关于购买圆珠笔的请示》，按示例数据，保存到桌面。
```

- [ ] **Step 4: Update generated agent guidance and packaging**

Change `src/adapters/rendering.py` so root and dist Skills say “only versions registered in the compatibility lock are supported” and tell agents to perform the runtime lock check before document work. The existing `src/officecli_export/*.py` glob already includes new Python modules; add `assets/officecli-compatibility.toml` explicitly to `_runtime_resources()` in `src/adapters/skill/build.py` and extend the distribution test to name the lock and each new module.

- [ ] **Step 5: Rebuild all generated artifacts**

Run: `python src/scripts/build_all.py`

Expected: root Skill, dist Skill, offline bundles, runtime files, lock file, and visual wrapper are synchronized.

- [ ] **Step 6: Run documentation and distribution tests**

Run: `python -m pytest tests/test_build_sync.py tests/test_offline_build.py tests/test_skill_routers.py -q`

Expected: all tests pass and `dist/skill` is self-contained.

- [ ] **Step 7: Commit**

```powershell
git add README.md SKILL.md src/adapters/rendering.py src/adapters/skill/build.py dist/skill dist/offline tests/test_build_sync.py
git commit -m "文档：增加可复制的智能体安装入口"
```

### Task 6: Verify the locked real-OfficeCLI workflow end to end

**Files:**
- Modify: `tests/test_officecli_integration.py`

- [ ] **Step 1: Confirm the installed binary and exact version**

Run:

```powershell
$officecli = 'C:\Users\OTCWB\AppData\Local\OfficeCLI\officecli.exe'
& $officecli --version
```

Expected: exactly `1.0.135`. If it differs, do not bypass the lock or change the user's installation; report the mismatch.

- [ ] **Step 2: Run the complete fast suite**

Run: `python -m pytest -q -m "not officecli"`

Expected: all non-integration tests pass.

- [ ] **Step 3: Run real OfficeCLI integration tests**

Run: `python -m pytest tests/test_officecli_integration.py -q -m officecli`

Expected: generation, validation, page fields, text, and HTML diagnostics pass through the locked adapter.

- [ ] **Step 4: Generate a representative DOCX through stdin**

Use `tests/fixtures/models/request.json` through `python -m src.officecli_export --doc-type 请示 --output <temp> --officecli-bin <path> --json`. Assert the JSON report says `passed: true` and `officecli_version: 1.0.135`.

- [ ] **Step 5: Run native Word visual verification**

Run the PowerShell wrapper against that temporary DOCX and require `[OK] visual_backend=word`. Inspect the contact sheet for unexpected blank pages, clipping, missing title, missing closing, and missing live page number.

- [ ] **Step 6: Verify distribution and repository cleanliness**

Run:

```powershell
python src/scripts/build_all.py --check
git diff --check
git status --short
```

Expected: build check succeeds, diff check is clean, and only intentional plan/implementation changes are present.

- [ ] **Step 7: Run the final full suite with an explicit timeout allowance**

Run: `python -m pytest -q`

Expected: all tests pass. The command may take longer because it opens real OfficeCLI/Word processes; do not substitute the fast suite for this final gate.

- [ ] **Step 8: Commit any integration-test adjustments**

```powershell
git add tests/test_officecli_integration.py
git commit -m "测试：验证锁定版 OfficeCLI 完整工作流"
```

Skip the commit when neither file changed.
