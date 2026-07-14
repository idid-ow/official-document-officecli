# OfficeCLI Recommended Version Policy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the exact OfficeCLI allowlist with a permissive current-version workflow that recommends `1.0.135` only after an OfficeCLI command or response-contract failure.

**Architecture:** Rename the compatibility lock to a policy file containing one recommended version and one contract-adapter id. Resolve every parseable OfficeCLI version to the configured V1 contract adapter, preserve the actual version on the adapter, and classify OfficeCLI command/JSON-contract failures separately from document model and content QA failures. Update README, Skills, distribution artifacts, and CI expectations accordingly.

**Tech Stack:** Python 3 standard library, TOML via `tomllib`, pytest, PowerShell, OfficeCLI 1.0.135 locally and current official OfficeCLI in GitHub Actions.

---

### Task 1: Replace the exact lock with a recommended-version policy

**Files:**
- Delete: `assets/officecli-compatibility.toml`
- Create: `assets/officecli-policy.toml`
- Modify: `src/officecli_export/compatibility.py`
- Modify: `src/officecli_export/adapter.py`
- Modify: `tests/test_officecli_compatibility.py`
- Modify: `tests/test_officecli_adapter.py`

- [ ] **Step 1: Write failing permissive-version tests**

Replace allowlist tests with policy tests. The policy must parse exactly:

```toml
schema_version = 1
recommended_version = "1.0.135"
adapter = "v1"
```

Add parametrized factory coverage proving `(1, 0, 135)`, `(1, 0, 136)`, and `(1, 1, 0)` all create `OfficeCliAdapterV1` and preserve both actual and recommended versions.

```python
@pytest.mark.parametrize("actual", [(1, 0, 135), (1, 0, 136), (1, 1, 0)])
def test_factory_accepts_any_parseable_version(tmp_path: Path, actual) -> None:
    adapter = create_officecli_adapter(FakeVersionProcess(actual), policy_path(tmp_path))
    assert isinstance(adapter, OfficeCliAdapterV1)
    assert adapter.version == actual
    assert adapter.recommended_version == (1, 0, 135)
```

Add invalid-policy tests for wrong schema, unknown fields, malformed recommended version, and unknown adapter id.

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m pytest tests/test_officecli_compatibility.py tests/test_officecli_adapter.py -q`

Expected: tests fail because the current parser requires `[[versions]]` and rejects `1.0.136`.

- [ ] **Step 3: Implement policy parsing and permissive factory**

Create `assets/officecli-policy.toml` with the approved content. Replace `CompatibilityLock` with:

```python
@dataclass(frozen=True)
class OfficeCliPolicy:
    recommended_version: tuple[int, int, int]
    adapter: str
```

`load_officecli_policy()` must reject unknown top-level fields and unknown adapter ids. Change the registry to `{"v1": OfficeCliAdapterV1}`. `create_officecli_adapter()` must read the actual version but never compare it with the recommended version.

Rename `OfficeCliAdapterV1_0_135` to `OfficeCliAdapterV1`; give it immutable `version` and `recommended_version` attributes.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run: `python -m pytest tests/test_officecli_compatibility.py tests/test_officecli_adapter.py -q`

Expected: all policy and adapter tests pass.

- [ ] **Step 5: Commit**

```powershell
git add assets src/officecli_export/compatibility.py src/officecli_export/adapter.py tests/test_officecli_compatibility.py tests/test_officecli_adapter.py
git commit -m "重构：将版本锁改为推荐版本策略"
```

### Task 2: Recommend fallback only for OfficeCLI interface failures

**Files:**
- Modify: `src/officecli_export/adapter.py`
- Modify: `src/officecli_export/runner.py`
- Modify: `src/officecli_export/qa.py`
- Modify: `src/officecli_export/cli.py`
- Modify: `src/officecli_export/templates.py`
- Modify: `src/officecli_export/visual.py`
- Modify: `tests/test_officecli_runner.py`
- Modify: `tests/test_officecli_cli.py`
- Modify: `tests/test_officecli_qa.py`
- Modify: `tests/test_officecli_visual.py`

- [ ] **Step 1: Write failing error-classification tests**

Add `OfficeCliContractError` tests proving a failed adapter command contains the stage, actual version, recommended version, and no raw stderr/document content.

```python
def test_command_failure_recommends_verified_version() -> None:
    process = FailingProcess("正文秘密内容")
    adapter = OfficeCliAdapterV1(process, (1, 0, 136), (1, 0, 135))
    with pytest.raises(OfficeCliContractError) as caught:
        adapter.view(Path("a.docx"), "outline")
    message = str(caught.value)
    assert "1.0.136" in message
    assert "推荐版本为 1.0.135" in message
    assert "正文秘密内容" not in message
```

Add malformed JSON/required-response tests for `view issues` and `query`, and assert they raise the same contract error.

Add negative tests proving invalid schema, invalid profile, placeholder QA, and missing title errors do not contain “推荐版本”.

- [ ] **Step 2: Run focused tests and verify RED**

Run: `python -m pytest tests/test_officecli_runner.py tests/test_officecli_cli.py tests/test_officecli_qa.py tests/test_officecli_visual.py -q`

Expected: command failures still raise generic `OfficeCliError`, and malformed responses do not include version guidance.

- [ ] **Step 3: Implement contract-specific guidance**

Keep `OfficeCliProcess` errors redacted and version-neutral. In `adapter.py`, add:

```python
class OfficeCliContractError(OfficeCliError):
    pass


def contract_error(actual, recommended, stage):
    return OfficeCliContractError(
        f"OfficeCLI {format_version(actual)} 执行 {stage} 失败。"
        f"当前接口可能与项目契约不兼容；推荐版本为 {format_version(recommended)}。"
        "请确认后再安装或切换版本。"
    )
```

All semantic adapter methods must call a shared wrapper that catches the low-level `OfficeCliError` and raises `OfficeCliContractError` from it. JSON-returning methods must require a JSON object with a non-false success indicator.

In `qa.py`, missing `issues` arrays or unrecognizable query envelopes must raise `OfficeCliContractError` using the adapter's actual/recommended version. Document-content QA continues returning `QaReport` failures without a version recommendation.

Update CLI, template, and visual adapter construction to read `assets/officecli-policy.toml` instead of the deleted lock file. Preserve the differentiated message and transactional output in their exception handling.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run: `python -m pytest tests/test_officecli_runner.py tests/test_officecli_cli.py tests/test_officecli_qa.py tests/test_officecli_visual.py -q`

Expected: all focused tests pass.

- [ ] **Step 5: Run the fast suite**

Run: `python -m pytest -q -m "not officecli"`

Expected: all non-OfficeCLI tests pass.

- [ ] **Step 6: Commit**

```powershell
git add src/officecli_export tests
git commit -m "功能：接口失败时提示切换推荐版本"
```

### Task 3: Update user, agent, and distribution documentation

**Files:**
- Modify: `README.md`
- Modify: `src/adapters/rendering.py`
- Modify: `src/adapters/skill/build.py`
- Modify: `src/adapters/offline/README.md`
- Modify: `dist/README.md`
- Modify: `tests/test_build_sync.py`
- Regenerate: `SKILL.md`
- Regenerate: `dist/skill/**`
- Regenerate: `dist/offline/**`

- [ ] **Step 1: Write failing documentation tests**

Require README and generated Skills to mention `assets/officecli-policy.toml`, current-version-first behavior, recommended version after an OfficeCLI interface error, and confirmation before version changes. Forbid `兼容锁`, `仅支持`, `未经本项目验证`, and `不得绕过` in current user/agent guidance.

Update distribution assertions to require `assets/officecli-policy.toml` and reject the deleted lock file.

- [ ] **Step 2: Run documentation tests and verify RED**

Run: `python -m pytest tests/test_build_sync.py tests/test_offline_build.py -q`

Expected: failures identify lock terminology and old distributed filenames.

- [ ] **Step 3: Rewrite documentation sources**

Update the README `For Agent` block so installation checks the policy file, uses the installed OfficeCLI version first, and asks for confirmation before switching to `1.0.135` after a contract error. Keep the block single and copyable.

Update root/dist Skill rendering with the same runtime rule. Update manual/developer sections to describe recommendation rather than admission control.

Change `_runtime_resources()` to package `assets/officecli-policy.toml`.

- [ ] **Step 4: Rebuild generated artifacts**

Run: `python src/scripts/build_all.py`

- [ ] **Step 5: Run documentation and sync tests**

Run: `python -m pytest tests/test_build_sync.py tests/test_offline_build.py tests/test_skill_routers.py -q`

Expected: all tests pass; no distributed lock file remains.

- [ ] **Step 6: Commit**

```powershell
git add README.md SKILL.md src/adapters dist tests/test_build_sync.py
git commit -m "文档：说明 OfficeCLI 推荐版本回退流程"
```

### Task 4: Verify latest and recommended OfficeCLI behavior, then update PR

**Files:**
- Verify: `tests/test_officecli_integration.py`
- Verify: `.github/workflows/officecli-integration.yml`

- [ ] **Step 1: Verify local recommended version**

Run local OfficeCLI `1.0.135`, then execute:

```powershell
python -m pytest -q
python src/scripts/build_all.py --check
git diff --check
```

Expected: full local suite passes with OfficeCLI `1.0.135`.

- [ ] **Step 2: Add a simulated latest-version integration gate**

Use unit/factory tests to prove `1.0.136` reaches the adapter and does not fail solely because of its version. Do not fake real OfficeCLI command success.

- [ ] **Step 3: Push the branch and inspect PR checks**

Run:

```powershell
git push origin feature/officecli-compat-lock
gh pr checks 2 --repo idid-ow/official-document-officecli --watch
```

Expected: GitHub Actions installs its current OfficeCLI (`1.0.136` at design time) and all six representative document tests execute.

- [ ] **Step 4: If latest CI fails for a real contract change, stop and report**

Inspect logs. Do not add `1.0.136` to a hidden allowlist and do not change the recommended version without full validation. Propose an adapter change based on the exact failing command or response.

- [ ] **Step 5: If CI passes, update the PR description/status**

Replace lock wording in PR #2 with recommended-version wording, include local `1.0.135` and CI latest-version evidence, and keep the PR draft until the user asks to mark it ready.
