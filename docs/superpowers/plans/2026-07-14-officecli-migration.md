# OfficeCLI 公文导出链破坏性改造 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 彻底移除公文 Markdown 中间层和自研 OOXML 渲染器，以“临时结构模型 → OfficeCLI → DOCX → OfficeCLI QA”作为唯一成稿链，并交付可独立安装的 `official-document-officecli` Skill。

**Architecture:** `src/officecli_export/` 使用 Python 3.11+ 标准库完成严格模型校验、profile 解析、OfficeCLI batch 规划、进程调用和事务性文件替换；OfficeCLI 是唯一 DOCX 创建与修改引擎。通用文种从空白 DOCX 构建，函、命令（令）、纪要使用可重建的 OfficeCLI 模板；根 Skill 与 `dist/skill/` 都调用同一运行时，离线提示词只生成可直接送入 stdin 的临时 JSON，不生成公文 Markdown。

**Tech Stack:** Python 3.11+ 标准库、OfficeCLI ≥ 1.0.135、TOML、pytest、ruff、GitHub Actions（Ubuntu 单元/HTML 集成 + Windows 本地 Word 视觉核验）。

---

## 实施前提与基线

- 执行时先用 `using-git-worktrees` 创建隔离 worktree；不得直接在当前 `main` 上实施。
- 在 worktree 内创建 `.venv` 并安装 `requirements-dev.txt`，只修改项目目录，不安装系统级 Python 包。
- 2026-07-14 基线：`build_all.py --check` 通过；pytest 为 63 passed / 2 failed，两个失败均在将删除的 `tests/test_generate_docx.py` 中写死 Linux cwd；本机全局 Python 缺少 ruff。
- 每次涉及 OfficeCLI 属性前运行 Task 3 列出的当前二进制帮助命令；本计划固定使用已核验的 1.0.135 语义面，若帮助输出不一致，先更新测试预期，不猜属性名。

## 文件职责映射

### 新增运行时

- `src/officecli_export/__init__.py`：版本常量和公共导出。
- `src/officecli_export/__main__.py`：`python -m src.officecli_export` 入口。
- `src/officecli_export/models.py`：严格结构模型、未知字段拒绝、素材路径约束。
- `src/officecli_export/profiles.py`：从 `prompts/` 与 `assets/fonts/catalog.toml` 加载文种、字体、版式和 QA profile。
- `src/officecli_export/components.py`：单个公文组件到 OfficeCLI batch 操作的纯函数。
- `src/officecli_export/planner.py`：组合页面、样式、组件、页脚和特殊模板操作。
- `src/officecli_export/templates.py`：特殊模板路由、模板版本与完整性校验。
- `src/officecli_export/runner.py`：OfficeCLI 发现、版本检查、UTF-8 stdin、resident 生命周期、临时文件与原子替换。
- `src/officecli_export/qa.py`：validate、outline、text、issues、query/get 和视觉产物检查。
- `src/officecli_export/cli.py`：生成模式与 `--check` 模式参数、JSON 报告和退出码。

### 新增主源与测试资源

- `prompts/qa-profiles/official-standard.toml`：版本化 OfficeCLI issues 允许列表和强制查询。
- `assets/officecli-templates/{letter,order,minutes}.batch.json`：无业务数据的模板构建源。
- `assets/officecli-templates/{letter,order,minutes}.docx`：由对应 batch 在 OfficeCLI 1.0.135 重建的基础模板。
- `assets/officecli-templates/manifest.toml`：模板哈希、构建版本和路由。
- `tests/fixtures/models/*.json`：不含敏感信息的结构模型测试夹具；它们是测试数据，不是交付中间产物。
- `tests/test_officecli_models.py`、`test_officecli_profiles.py`、`test_officecli_runner.py`、`test_officecli_planner.py`、`test_officecli_qa.py`：无 OfficeCLI 单元测试。
- `tests/test_officecli_integration.py`：标记为 `officecli` 的真实 CLI 集成测试。
- `tests/test_no_markdown_intermediate.py`：旧入口、旧命令、旧成稿文件和旧措辞的负向守卫。
- `scripts/verify_officecli_visual.ps1`：Windows + Word 的 contact sheet 核验入口。

### 修改主源和构建器

- `prompts/doc-types/*/meta.toml`：增加 `required_sections` 与 `officecli_template`。
- `prompts/layout-profiles/*.toml`：成为页边距、页面和文档网格唯一主源，删除旧实现注释。
- `prompts/font-profiles/*.toml`：增加字体缺失策略。
- `prompts/profiles/default.toml`：重命名主 Skill，更新默认工作流描述。
- `prompts/core/{workflow,layout,fallback-template}.md`：改为结构模型直达 DOCX，不再要求公文 Markdown。
- `src/adapters/{profiles,doc_types,rendering,shared}.py`：暴露新 TOML 字段，停止生成 `assets/templates/*.md`，生成新 Skill 说明。
- `src/adapters/skill/build.py`：把新运行时、profile 和模板资源复制到自包含 `dist/skill/`，同时校验文本与二进制同步。
- `src/adapters/offline/build.py`：离线 prompt 的目标输出改为 schema v1 JSON，并要求直接送入 stdin。
- `README.md`、`AGENTS.md`、`CONTRIBUTING.md`、`SUPPORT.md`、`skills/README.md`、`src/adapters/offline/README.md`、`docs/references/*.md`、`样例/**/README.md`：仅描述新链路与 OfficeCLI 硬依赖。
- `.github/workflows/ci.yml`：拆分单元测试和 OfficeCLI 集成测试。

### 删除旧链路

- `src/docgen/`
- `src/scripts/generate_docx.py`
- `src/scripts/check_sections.py`
- `src/renderers/docx.py`
- `src/renderers/validate.py`
- `tests/test_generate_docx.py`
- `tests/test_template_sections.py`
- `assets/templates/*.md`
- `skills/docx-export/`
- 所有样例中的公文成稿 `.md`，但保留 `task.md`、`materials.md`、规则 Markdown 和 `*-提示词.md`。

## 设计切片覆盖

- **运行基础**：Task 1–2，覆盖 schema、profile、依赖发现、版本、安全进程和 UTF-8 边界。
- **通用公文**：Task 3–4，覆盖通用组件、规划器、事务 CLI 和通知/请示/报告。
- **特殊文种**：Task 5，覆盖函、命令（令）、纪要的可重建模板与路由。
- **质量门槛**：Task 6，覆盖结构、内容、Schema、issues 与视觉核验。
- **破坏性切换**：Task 7–9，覆盖 Skill 分发、旧链删除、样例和文档重写。
- **最终验收**：Task 10，覆盖 CI、自包含安装包和全仓负向审计。

## Task 1: 固化 schema v1 与结构化文种元数据

**Files:**
- Create: `src/officecli_export/__init__.py`
- Create: `src/officecli_export/models.py`
- Create: `src/officecli_export/profiles.py`
- Modify: `prompts/doc-types/*/meta.toml`
- Modify: `prompts/font-profiles/*.toml`
- Modify: `prompts/layout-profiles/*.toml`
- Test: `tests/test_officecli_models.py`
- Test: `tests/test_officecli_profiles.py`
- Create: `tests/fixtures/models/notice.json`

- [ ] **Step 1: 写模型未知字段、版本、层级和路径失败测试**

```python
def test_document_model_rejects_unknown_schema_version() -> None:
    payload = valid_notice_payload() | {"schema_version": 2}
    with pytest.raises(ModelError, match="schema_version 仅支持 1"):
        DocumentModel.from_mapping(payload, base_dir=Path.cwd())


def test_document_model_rejects_unknown_field() -> None:
    payload = valid_notice_payload() | {"markdown": "# 不允许"}
    with pytest.raises(ModelError, match="未知字段: markdown"):
        DocumentModel.from_mapping(payload, base_dir=Path.cwd())


def test_image_must_stay_below_base_dir(tmp_path: Path) -> None:
    payload = valid_notice_payload()
    payload["body"] = [{"kind": "image", "path": "../outside.png", "alt": "现场图"}]
    with pytest.raises(ModelError, match="素材路径越出允许目录"):
        DocumentModel.from_mapping(payload, base_dir=tmp_path)
```

- [ ] **Step 2: 运行测试并确认因模块不存在而失败**

Run: `python -m pytest tests/test_officecli_models.py -q`

Expected: collection fails with `ModuleNotFoundError: No module named 'src.officecli_export'`.

- [ ] **Step 3: 实现严格 dataclass 模型**

```python
SCHEMA_VERSION = 1
BODY_KINDS = {"paragraph", "heading", "table", "image", "page_break", "note"}


@dataclass(frozen=True)
class BodyBlock:
    kind: str
    text: str = ""
    level: int | None = None
    rows: tuple[tuple[str, ...], ...] = ()
    path: Path | None = None
    alt: str = ""


@dataclass(frozen=True)
class DocumentModel:
    schema_version: int
    doc_type: str
    title: str
    title_breaks: tuple[int, ...]
    header: Header
    recipient: str
    body: tuple[BodyBlock, ...]
    attachments: tuple[Attachment, ...]
    closing: Closing
    record: Record
    special: Mapping[str, object]
    font_profile: str | None = None
    layout_profile: str | None = None

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object], base_dir: Path) -> "DocumentModel":
        reject_unknown(raw, DOCUMENT_FIELDS)
        if raw.get("schema_version") != SCHEMA_VERSION:
            raise ModelError("schema_version 仅支持 1")
        return build_document(raw, base_dir.resolve())
```

实现 `Header`、`Attachment`、`Closing`、`Record`、`reject_unknown()` 和 `build_document()`；标题级别只允许 1–4，表格各行列数必须一致，图片必须有 alt，`doc_type` 与标题不能为空，所有路径用 `Path.resolve()` + `relative_to(base_dir)` 验证。`special` 也按文种使用固定字段集合：函只接受 `letter_kind`，命令只接受 `order_number`、`signer_title`、`signer_name`，纪要只接受 `meeting_name`、`meeting_date`、`attendees`、`decisions`；其他文种的 `special` 必须为空对象。

- [ ] **Step 4: 将必需结构和模板路由移入 22 个 meta.toml**

每个 `meta.toml` 增加以下同构字段；通知的完整内容为：

```toml
required_sections = ["标题", "主送单位", "正文", "落款"]
officecli_template = "generic"
```

函、命令（令）、纪要分别设置 `officecli_template = "letter"`、`"order"`、`"minutes"`；其余文种为 `"generic"`。`required_sections` 使用旧 `REQUIRED_SECTIONS` 的 22 组既有值原样迁移，不再从 Markdown 标题反推。

- [ ] **Step 5: 补齐 profile 字段并实现独立加载器**

```python
@dataclass(frozen=True)
class ExportProfile:
    doc_type: str
    font_profile: str
    layout_profile: str
    template: str
    required_sections: tuple[str, ...]
    fonts: Mapping[str, str]
    sizes: Mapping[str, int]
    layout: Mapping[str, int]
    missing_font_policy: str
```

三个 layout profile 均加载 `margin_top_twips`、`margin_bottom_twips`、`margin_left_twips`、`margin_right_twips`；字体 profile 增加 `missing_font_policy = "error"`（official-standard）或 `"warn"`（internal-readable、speech-readable）。`load_export_profile()` 必须支持文种 id、中文名和 alias，并拒绝未知 profile 与模板名。

- [ ] **Step 6: 运行模型和 profile 测试**

Run: `python -m pytest tests/test_officecli_models.py tests/test_officecli_profiles.py -q`

Expected: all tests pass.

- [ ] **Step 7: 提交 schema 与元数据**

```bash
git add src/officecli_export prompts/doc-types prompts/font-profiles prompts/layout-profiles tests/test_officecli_models.py tests/test_officecli_profiles.py tests/fixtures/models/notice.json
git commit -m "功能：定义 OfficeCLI 公文模型与文种元数据"
```

## Task 2: 实现 OfficeCLI 发现、版本门槛和安全进程边界

**Files:**
- Create: `src/officecli_export/runner.py`
- Test: `tests/test_officecli_runner.py`

- [ ] **Step 1: 写定位顺序、版本和 shell 安全测试**

```python
def test_locator_prefers_cli_then_env_then_path_then_windows_default(tmp_path: Path) -> None:
    explicit = tmp_path / "explicit-officecli.exe"
    explicit.touch()
    assert locate_officecli(explicit, {}, lambda _: None, "win32", tmp_path) == explicit


def test_run_batch_uses_argv_utf8_stdin_and_no_shell(fake_invoke) -> None:
    runner = OfficeCliRunner(Path("officecli"), invoke=fake_invoke)
    runner.batch(Path("含空格.docx"), [{"command": "add", "parent": "/body", "type": "paragraph", "props": {"text": "$15\n中文"}}])
    call = fake_invoke.calls[-1]
    assert call.args == ["officecli", "batch", "含空格.docx", "--stop-on-error", "--json"]
    assert call.shell is False
    assert call.input_bytes.decode("utf-8").startswith("[")
```

- [ ] **Step 2: 运行测试并确认失败**

Run: `python -m pytest tests/test_officecli_runner.py -q`

Expected: import fails because `runner.py` does not exist.

- [ ] **Step 3: 实现发现和版本检查**

```python
MIN_OFFICECLI_VERSION = (1, 0, 135)
VERSION_RE = re.compile(r"(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)")


def locate_officecli(explicit: Path | None, env: Mapping[str, str], which: Callable[[str], str | None], platform: str, local_app_data: Path | None) -> Path:
    candidates = [explicit, Path(env["OFFICECLI_BIN"]) if env.get("OFFICECLI_BIN") else None]
    found = which("officecli")
    candidates.append(Path(found) if found else None)
    if platform == "win32" and local_app_data is not None:
        candidates.append(local_app_data / "OfficeCLI" / "officecli.exe")
    for candidate in candidates:
        if candidate is not None and candidate.is_file():
            return candidate.resolve()
    raise OfficeCliError("未找到 OfficeCLI；请先按 https://officecli.ai 的官方说明安装")
```

`check_version()` 使用参数数组执行 `--version`，解析三段版本并要求 `>= (1, 0, 135)`；错误只记录阶段、退出码和脱敏后的 stderr，不记录模型正文。

- [ ] **Step 4: 实现统一命令与 batch 调用**

```python
def _invoke(self, args: Sequence[str], input_bytes: bytes | None = None, no_resident: bool = False) -> Completed:
    env = os.environ.copy()
    if no_resident:
        env["OFFICECLI_NO_AUTO_RESIDENT"] = "1"
    result = self.invoke(
        [str(self.executable), *args],
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise OfficeCliError.from_process(args[0], result.returncode, result.stderr)
    return Completed(result.stdout.decode("utf-8-sig"), result.stderr.decode("utf-8-sig"))
```

`create()` 固定传 `["create", str(path), "--locale", "zh-CN"]`；`batch()` 用 `json.dumps(commands, ensure_ascii=False).encode("utf-8")` 写 stdin；提供 `open()`、`close()`、`validate()`、`view()`、`get()`、`query()`。

- [ ] **Step 5: 运行 runner 测试**

Run: `python -m pytest tests/test_officecli_runner.py -q`

Expected: all tests pass and fake invocation proves `shell=False`.

- [ ] **Step 6: 提交 runner**

```bash
git add src/officecli_export/runner.py tests/test_officecli_runner.py
git commit -m "功能：建立 OfficeCLI 安全调用与版本门槛"
```

## Task 3: 规划通用公文页面、样式和语义组件

**Files:**
- Create: `src/officecli_export/components.py`
- Create: `src/officecli_export/planner.py`
- Test: `tests/test_officecli_planner.py`

- [ ] **Step 1: 将 OfficeCLI 1.0.135 帮助查询写入实施记录**

Run:

```powershell
officecli help docx / --json
officecli help docx style --json
officecli help docx paragraph --json
officecli help docx footer --json
officecli help batch --json
```

Expected: 根属性包含 `pageWidth`、`pageHeight`、四边 margin、`docGrid.*`、`evenAndOddHeaders`、`updateFields`；footer type 包含 `default|first|even`。

- [ ] **Step 2: 写纯规划器测试**

```python
def test_generic_plan_sets_a4_grid_styles_red_rule_and_live_page_fields() -> None:
    plan = plan_document(load_notice_model(), load_notice_profile())
    assert plan[0] == {"command": "set", "path": "/", "props": {"pageWidth": "21cm", "pageHeight": "29.7cm", "marginTop": 2098, "marginBottom": 1984, "marginLeft": 1587, "marginRight": 1474, "docGrid.type": "linesAndChars", "docGrid.linePitch": 579, "evenAndOddHeaders": True, "updateFields": True}}
    assert any(op.get("type") == "style" and op["props"]["id"] == "OfficialBody" for op in plan)
    assert any(op.get("props", {}).get("pbdr.bottom") == "single;6;FF0000;0" for op in plan)
    fields = [op for op in plan if op.get("type") == "field" and op.get("props", {}).get("fieldType") == "page"]
    assert len(fields) == 2
```

- [ ] **Step 3: 运行测试并确认规划器不存在**

Run: `python -m pytest tests/test_officecli_planner.py -q`

Expected: import failure for `components` or `planner`.

- [ ] **Step 4: 实现统一操作构造器和命名样式**

```python
STYLE_IDS = {
    "header": "OfficialHeader",
    "doc_number": "OfficialDocNumber",
    "title": "OfficialTitle",
    "recipient": "OfficialRecipient",
    "body": "OfficialBody",
    "heading1": "OfficialHeading1",
    "heading2": "OfficialHeading2",
    "heading3": "OfficialHeading3",
    "heading4": "OfficialHeading4",
    "closing": "OfficialClosing",
    "record": "OfficialRecord",
}


def add_paragraph(text: str, style: str, **props: object) -> dict[str, object]:
    return {"command": "add", "parent": "/body", "type": "paragraph", "props": {"text": text, "style": style, **props}}
```

样式使用 profile 的 Latin、East Asia、complex script 字体槽；正式公文 title 为 22pt、heading/body 为 16pt。空白只用 `spaceBefore`/`spaceAfter`，不得添加空段落。

- [ ] **Step 5: 实现页面、版头、标题、正文、附件、落款和版记规划**

`plan_document()` 顺序固定为：根页面设置 → style 定义 → 版头与文号 → 红色段落底边 → 标题 → 主送 → body blocks → 附件 → closing → record → first/default/even footer。图片操作必须包含 `src`、`alt` 和受 profile 限制的宽度；表格先 add rows/cols，再逐行 set `c1..cN`。

页脚构造为：first 空 footer；default 右对齐并右缩进 `0.56cm`，内容为一字线 + PAGE + 一字线；even 左对齐并左缩进 `0.56cm`。PAGE 必须使用 field 操作，不写静态数字。

- [ ] **Step 6: 运行 planner 单元测试**

Run: `python -m pytest tests/test_officecli_planner.py -q`

Expected: all tests pass; no OfficeCLI process starts.

- [ ] **Step 7: 提交通用规划器**

```bash
git add src/officecli_export/components.py src/officecli_export/planner.py tests/test_officecli_planner.py
git commit -m "功能：规划 OfficeCLI 通用公文版式"
```

## Task 4: 实现事务性生成 CLI 与通知、请示、报告集成测试

**Files:**
- Create: `src/officecli_export/cli.py`
- Create: `src/officecli_export/__main__.py`
- Create: `src/officecli_export/qa.py`
- Modify: `src/officecli_export/__init__.py`
- Create: `tests/fixtures/models/request.json`
- Create: `tests/fixtures/models/report.json`
- Test: `tests/test_officecli_cli.py`
- Test: `tests/test_officecli_integration.py`

- [ ] **Step 1: 写 UTF-8 BOM、预检无副作用和原子替换测试**

```python
def test_cli_accepts_utf8_bom(monkeypatch, tmp_path: Path) -> None:
    payload = json.dumps(valid_notice_payload(), ensure_ascii=False).encode("utf-8-sig")
    result = invoke_cli(payload, ["--doc-type", "通知", "--output", str(tmp_path / "通知.docx")], monkeypatch)
    assert result == 0


def test_missing_officecli_does_not_touch_existing_output(monkeypatch, tmp_path: Path) -> None:
    output = tmp_path / "成稿.docx"
    output.write_bytes(b"original")
    monkeypatch.setattr(cli, "locate_officecli", missing_officecli)
    assert invoke_cli(valid_notice_bytes(), ["--doc-type", "通知", "--output", str(output)], monkeypatch) != 0
    assert output.read_bytes() == b"original"
    assert list(tmp_path.glob("*.tmp.docx")) == []
```

- [ ] **Step 2: 实现参数和两种模式**

```text
生成：python -m src.officecli_export --doc-type 通知 --output 成稿.docx [--officecli-bin PATH] [--base-dir PATH] [--json]
质检：python -m src.officecli_export --check 成稿.docx --doc-type 通知 [--officecli-bin PATH] [--visual] [--json]
```

生成模式先定位并检查 OfficeCLI，再从 `sys.stdin.buffer` 读取 `utf-8-sig` JSON；`--doc-type` 与模型内 `doc_type` 解析后必须相同。质检模式不读取 stdin，不修改被检文件。

- [ ] **Step 3: 实现最小交付检查、同目录临时 DOCX 和提交协议**

先在 `qa.py` 定义 `QaIssue`、`QaReport` 与最小 `run_qa()`：执行 `validate`、`view text`、PAGE field query 和占位符/转义泄漏检查。Task 6 在不改变 `run_qa(runner, path, profile, visual)` 签名的前提下补齐 outline、issues 允许列表和视觉报告。

```python
with transactional_output(output) as temp_docx:
    runner.create(temp_docx, locale="zh-CN")
    runner.open(temp_docx)
    try:
        runner.batch(temp_docx, plan_document(model, profile))
    finally:
        runner.close(temp_docx)
    report = run_qa(runner, temp_docx, profile, visual=False)
    report.require_pass()
    runner.close(temp_docx)
    os.replace(temp_docx, output)
```

`transactional_output()` 必须在异常时删除临时 DOCX，在 `os.replace` 失败时保留原输出；机器报告用 `json.dumps(report.to_mapping(), ensure_ascii=False)` 写 UTF-8 stdout，stderr 只含阶段和脱敏摘要。

- [ ] **Step 4: 运行 CLI 单元测试**

Run: `python -m pytest tests/test_officecli_cli.py -q`

Expected: all tests pass with fake runner.

- [ ] **Step 5: 写真实 OfficeCLI 集成测试并标记**

```python
@pytest.mark.officecli
@pytest.mark.parametrize("fixture_name,doc_type", [("notice.json", "通知"), ("request.json", "请示"), ("report.json", "报告")])
def test_generic_document_delivery_gate(fixture_name: str, doc_type: str, tmp_path: Path, officecli_bin: Path) -> None:
    output = tmp_path / f"{doc_type}.docx"
    result = run_export_fixture(fixture_name, doc_type, output, officecli_bin)
    assert result.returncode == 0, result.stderr.decode("utf-8-sig")
    assert output.exists()
    assert run_officecli(officecli_bin, "validate", output).returncode == 0
    fields = json.loads(run_officecli(officecli_bin, "query", output, "field[fieldType=page]", "--json").stdout.decode("utf-8-sig"))
    assert len(fields["data"]["results"]) == 2
```

- [ ] **Step 6: 运行真实集成测试**

Run: `python -m pytest tests/test_officecli_integration.py -m officecli -q`

Expected: three generic documents pass validate, outline/text inspection and PAGE field assertions.

- [ ] **Step 7: 提交通用端到端链路**

```bash
git add src/officecli_export tests/test_officecli_cli.py tests/test_officecli_integration.py tests/fixtures/models/request.json tests/fixtures/models/report.json
git commit -m "功能：打通结构模型到 OfficeCLI DOCX"
```

## Task 5: 建立函、命令（令）、纪要可重建模板

**Files:**
- Create: `src/officecli_export/templates.py`
- Modify: `src/officecli_export/cli.py`
- Create: `assets/officecli-templates/letter.batch.json`
- Create: `assets/officecli-templates/order.batch.json`
- Create: `assets/officecli-templates/minutes.batch.json`
- Create: `assets/officecli-templates/manifest.toml`
- Generate: `assets/officecli-templates/letter.docx`
- Generate: `assets/officecli-templates/order.docx`
- Generate: `assets/officecli-templates/minutes.docx`
- Create: `tests/fixtures/models/letter.json`
- Create: `tests/fixtures/models/order.json`
- Create: `tests/fixtures/models/minutes.json`
- Test: `tests/test_officecli_templates.py`
- Modify: `tests/test_officecli_integration.py`

- [ ] **Step 1: 写模板 manifest、哈希和路由失败测试**

```python
def test_template_manifest_covers_special_routes() -> None:
    manifest = load_template_manifest()
    assert set(manifest) == {"letter", "order", "minutes"}
    for item in manifest.values():
        assert item.officecli_version == "1.0.135"
        assert sha256(item.docx_path) == item.sha256


def test_unknown_template_is_rejected() -> None:
    with pytest.raises(TemplateError, match="未知 OfficeCLI 模板"):
        resolve_template("legacy-markdown")
```

- [ ] **Step 2: 编写三份无业务数据 batch 源**

每份 batch 只建立页面、专用命名样式和固定装饰，不包含机关名、文号、签名、公章或日期。函模板突出函件版头和武文线，命令模板预留令号与签署区，纪要模板预留会议标志与分隔线；正文业务内容仍由 planner 追加。

Batch 顶层是 OfficeCLI 数组，例如：

```json
[
  {"command":"set","path":"/","props":{"pageWidth":"21cm","pageHeight":"29.7cm","marginTop":2098,"marginBottom":1984,"marginLeft":1587,"marginRight":1474,"updateFields":true}},
  {"command":"add","parent":"/styles","type":"style","props":{"id":"OfficialTitle","name":"公文标题","type":"paragraph","font.ea":"方正小标宋简体","size":"22pt","align":"center"}}
]
```

- [ ] **Step 3: 实现可重复重建和 manifest 更新**

`python -m src.officecli_export.templates --rebuild --officecli-bin $officecliPath` 依次 create、open、batch、close、validate 三个基础 DOCX，然后原子替换并更新 manifest SHA-256。命令拒绝版本低于 1.0.135。

- [ ] **Step 4: 重建模板并运行模板测试**

Run:

```powershell
python -m src.officecli_export.templates --rebuild
python -m pytest tests/test_officecli_templates.py -q
```

Expected: three DOCX validate successfully and manifest hashes match.

- [ ] **Step 5: 扩展 planner 与六文种集成测试**

特殊路由先复制相应基础 DOCX 到事务临时路径，再用 batch 追加模型内容；通用路由仍从 `create --locale zh-CN` 开始。扩展参数表为通知、请示、报告、函、命令（令）、纪要，并断言特殊字段出现在 `view text` 中。

- [ ] **Step 6: 运行六文种集成测试**

Run: `python -m pytest tests/test_officecli_integration.py -m officecli -q`

Expected: six representative documents pass.

- [ ] **Step 7: 提交特殊模板**

```bash
git add src/officecli_export/templates.py assets/officecli-templates tests/test_officecli_templates.py tests/test_officecli_integration.py tests/fixtures/models
git commit -m "功能：增加三类 OfficeCLI 可重建公文模板"
```

## Task 6: 完善 OfficeCLI DOCX 质量门槛与视觉核验入口

**Files:**
- Modify: `src/officecli_export/qa.py`
- Create: `prompts/qa-profiles/official-standard.toml`
- Create: `tests/test_officecli_qa.py`
- Create: `scripts/verify_officecli_visual.ps1`
- Modify: `tests/test_officecli_integration.py`

- [ ] **Step 1: 写 validate、泄漏、字段和 issues 判定测试**

```python
def test_qa_rejects_placeholder_and_escape_leaks(fake_runner, profile) -> None:
    fake_runner.text = "正文含[待核实]与\\n字面量"
    report = run_qa(fake_runner, Path("sample.docx"), profile, visual=False)
    assert {issue.code for issue in report.failures} == {"content.placeholder", "content.escape"}


def test_unknown_officecli_issue_fails_closed(fake_runner, profile) -> None:
    fake_runner.issues = [{"code": "new-unknown-rule", "message": "unexpected"}]
    report = run_qa(fake_runner, Path("sample.docx"), profile, visual=False)
    assert report.passed is False
```

- [ ] **Step 2: 实现固定 QA 顺序**

`run_qa()` 固定执行 `validate` → `view outline --json` → `view text --json` → `view issues --json` → 必需 style/query → PAGE field query。validate 非零、未知 issue、正文泄漏、必需结构缺失、PAGE field 缺失均失败。

泄漏正则至少覆盖：方括号占位、`待核实|待补充`、双花括号、`$NAME$`、连续 `X/×`、字面 `\n|\t|\$` 和内部模板说明。

- [ ] **Step 3: 建立版本化 issues 允许列表**

```toml
schema_version = 1
officecli_min_version = "1.0.135"

[[allow]]
code = "body-paragraph-missing-first-line-indent"
paths = ["/body/p[1]", "/body/p[2]"]
reason = "版头和居中标题不适用正文首行缩进"
```

允许项必须同时匹配 code 和受限路径；只有 reason 非空才加载。任何未列出 issue 默认失败。

- [ ] **Step 4: 实现视觉入口**

`scripts/verify_officecli_visual.ps1 -File $docxPath -Output $pngPath` 先运行 `officecli view $docxPath screenshot --grid auto -o $pngPath`；如失败则运行 `view html` 并以非零退出码标记“未完成真实分页核验”。脚本再允许 `-Page N` 生成单页高分辨率截图。脚本只生成核验产物，不修改 DOCX；默认输出位于系统临时目录，agent/人工检查后删除，交付目录只保留 DOCX。

- [ ] **Step 5: 运行 QA 单元和集成测试**

Run:

```powershell
python -m pytest tests/test_officecli_qa.py -q
python -m pytest tests/test_officecli_integration.py -m officecli -q
```

Expected: all pass; reports distinguish `word`、`html` 和 `not_visual_verified`，不会把 HTML 标记成真实 Word 通过。

- [ ] **Step 6: 对六个代表文种执行 contact sheet 人工核验**

Run:

```powershell
$docs = Get-ChildItem $env:TEMP\official-document-officecli-integration -Filter *.docx
foreach ($doc in $docs) {
  $png = Join-Path $env:TEMP ($doc.BaseName + '-contact-sheet.png')
  powershell -File scripts/verify_officecli_visual.ps1 -File $doc.FullName -Output $png
}
```

检查页边距、标题断行、空白页、红线、页码、落款、版记和明显溢出；任何修复后重新运行完整 QA。

- [ ] **Step 7: 提交质量门槛**

```bash
git add src/officecli_export/qa.py prompts/qa-profiles/official-standard.toml tests/test_officecli_qa.py tests/test_officecli_integration.py scripts/verify_officecli_visual.ps1
git commit -m "功能：建立 OfficeCLI 公文交付门槛"
```

## Task 7: 改造主 Skill、离线 prompt 与自包含分发包

**Files:**
- Modify: `prompts/profiles/default.toml`
- Modify: `prompts/core/workflow.md`
- Modify: `prompts/core/layout.md`
- Modify: `prompts/core/fallback-template.md`
- Modify: `src/adapters/rendering.py`
- Modify: `src/adapters/shared.py`
- Modify: `src/adapters/skill/build.py`
- Modify: `src/adapters/offline/build.py`
- Modify: `tests/test_build_sync.py`
- Modify: `tests/test_offline_build.py`
- Modify: `tests/test_skill_routers.py`
- Create: `skills/officecli-docx-export/SKILL.md`
- Delete: `skills/docx-export/SKILL.md`

- [ ] **Step 1: 写新 Skill 名、JSON 输出和自包含运行时失败测试**

```python
def test_skill_uses_officecli_runtime_without_markdown_draft() -> None:
    text = render_skill_markdown(load_profile("default"), load_doc_types())
    assert "name: official-document-officecli" in text
    assert "python -m src.officecli_export" in text
    assert "Markdown 成稿" not in text


def test_dist_skill_contains_runtime_and_resources() -> None:
    targets = build_targets(load_profile("default"), load_doc_types())
    rels = {path.relative_to(DIST_SKILL_DIR).as_posix() for path in targets if path.is_relative_to(DIST_SKILL_DIR)}
    assert "src/officecli_export/__main__.py" in rels
    assert "prompts/doc-types/notice-通知/meta.toml" in rels
    assert "assets/officecli-templates/letter.docx" in rels
```

- [ ] **Step 2: 重命名 profile 与导出薄路由**

`prompts/profiles/default.toml` 的 `skill_name` 改为 `official-document-officecli`，显示名和默认提示明确 OfficeCLI 硬依赖。新 `skills/officecli-docx-export/SKILL.md` 只接受结构模型或现有 DOCX，不接受 Markdown 成稿；调用生成入口或 `--check`。

- [ ] **Step 3: 改写在线与离线输出契约**

在线 Skill 的最终步骤是：在内存形成 schema v1 对象，以 UTF-8 JSON 直接 pipe 到 `python -m src.officecli_export`，成功后只交付 DOCX。离线 `prompt.md` 仍是提示词文件，但要求模型输出单个 schema v1 JSON 对象；文档明确复制到 stdin/管道后不保存 JSON。

`fallback-template.md` 改为字段级结构说明，示例顶层固定包含 `schema_version`、`doc_type`、`title`、`header`、`recipient`、`body`、`attachments`、`closing`、`record`、`special`，不再给出公文 Markdown 标题骨架。

- [ ] **Step 4: 让 build.py 同步文本和二进制资源**

```python
BuildContent = str | bytes


def read_build_content(path: Path) -> BuildContent:
    return path.read_bytes() if path.suffix == ".docx" else path.read_text(encoding="utf-8")


def write_build_content(path: Path, content: BuildContent) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
```

打包范围精确为 `src/officecli_export/*.py`、必需的 profiles/meta/qa TOML、`assets/fonts/catalog.toml`、`assets/officecli-templates/*`；不得复制 OfficeCLI 二进制或授权不明字体文件。

- [ ] **Step 5: 重建并检查产物**

Run:

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
python -m pytest tests/test_build_sync.py tests/test_offline_build.py tests/test_skill_routers.py -q
```

Expected: all pass; `dist/skill/` 可在自身根目录运行 `python -m src.officecli_export --help`。

- [ ] **Step 6: 提交 Skill 与分发改造**

```bash
git add prompts src/adapters skills dist SKILL.md tests/test_build_sync.py tests/test_offline_build.py tests/test_skill_routers.py
git commit -m "功能：发布自包含 OfficeCLI 公文 Skill"
```

## Task 8: 破坏性删除旧 Markdown 成稿链并更新样例

**Files:**
- Delete: `src/docgen/`
- Delete: `src/scripts/generate_docx.py`
- Delete: `src/scripts/check_sections.py`
- Delete: `src/renderers/docx.py`
- Delete: `src/renderers/validate.py`
- Delete: `tests/test_generate_docx.py`
- Delete: `tests/test_template_sections.py`
- Delete: `assets/templates/*.md`
- Delete: `样例/**` 中与最终 DOCX 同名的公文成稿 `.md`
- Modify: `tests/test_examples_and_demos.py`
- Create: `tests/test_no_markdown_intermediate.py`
- Modify: `样例/**/README.md`
- Regenerate: representative `样例/**/*.docx`

- [ ] **Step 1: 先写负向守卫测试**

```python
FORBIDDEN_PATHS = [
    "src/docgen",
    "src/scripts/generate_docx.py",
    "src/scripts/check_sections.py",
    "src/renderers/docx.py",
    "src/renderers/validate.py",
    "skills/docx-export",
    "assets/templates",
]


def test_old_entrypoints_are_absent() -> None:
    assert [path for path in FORBIDDEN_PATHS if (REPO_ROOT / path).exists()] == []


def test_examples_do_not_ship_official_markdown_drafts() -> None:
    drafts = [path for path in (REPO_ROOT / "样例").rglob("*.md") if path.name not in {"README.md", "task.md", "materials.md"} and not path.name.endswith("-提示词.md") and "raw-materials" not in path.parts]
    assert drafts == []
```

再扫描 tracked text，禁止 `generate_docx.py`、`src/docgen`、`Markdown→DOCX`、`先形成结构正确的 Markdown 成稿` 和旧 skill 名 `official-document-drafting`；设计/历史计划目录可列入显式历史白名单。

- [ ] **Step 2: 运行守卫并确认旧文件导致失败**

Run: `python -m pytest tests/test_no_markdown_intermediate.py -q`

Expected: failure lists all old entrypoints.

- [ ] **Step 3: 用 apply_patch 删除全部旧实现和生成模板**

删除清单中的文件；同时从 `src/adapters/rendering.py`、`shared.py`、`skill/build.py` 移除 `ROOT_TEMPLATES_DIR`、`build_template_outputs()`、`export_templates()` 及其导出。不得留下转发脚本、兼容 alias 或旧命令报错引导。

- [ ] **Step 4: 以临时内存 JSON 重建代表性 DOCX 样例**

从现有样例正文人工映射为 schema v1，通过 PowerShell 变量直接 pipe 给新 CLI；不创建或提交 JSON 文件。至少重建 online 的通知、请示、报告、纪要，以及 offline 的情况专报、工作方案；其他仅展示旧渲染器输出的 DOCX 要么同样重建，要么删除，不能冒充 OfficeCLI 产物。

- [ ] **Step 5: 删除公文成稿 Markdown，保留合法 Markdown 输入与提示词**

保留 `task.md`、`materials.md`、`README.md`、`*-提示词.md`、`raw-materials/*.md` 和 `prompts/**` 规则；删除与最终 DOCX 同名的成稿 `.md`。更新样例 README 为“任务/素材 → 临时结构 JSON → OfficeCLI → DOCX”，不展示旧迁移方式。

- [ ] **Step 6: 更新并运行样例与负向守卫**

Run: `python -m pytest tests/test_examples_and_demos.py tests/test_no_markdown_intermediate.py -q`

Expected: all pass; retained DOCX exists, official Markdown drafts are absent.

- [ ] **Step 7: 提交破坏性切换**

```bash
git add -A src assets skills tests 样例
git commit -m "重构：彻底移除 Markdown 公文成稿链"
```

## Task 9: 更新全部文档、路由和事实质检说明

**Files:**
- Modify: `README.md`
- Modify: `AGENTS.md`
- Modify: `CONTRIBUTING.md`
- Modify: `SUPPORT.md`
- Modify: `CLAUDE.md`
- Modify: `skills/README.md`
- Modify: `skills/document-qa/SKILL.md`
- Modify: `skills/ministry-news-daily/SKILL.md`
- Modify: `skills/policy-keyword-tracker/SKILL.md`
- Modify: `src/adapters/offline/README.md`
- Modify: `docs/references/{font-usage,layout-rules,style-rules,document-types}.md`
- Modify: `dist/README.md`

- [ ] **Step 1: 改写安装和硬依赖说明**

README 开头明确 Python 3.11+ 与 OfficeCLI ≥1.0.135；提供官方安装链接、`officecli --version` 验证、定位顺序和“不自动安装/升级”边界。不得修改用户 PATH、字体或系统 Office；错误信息只说明缺失依赖。

- [ ] **Step 2: 改写唯一生成与质检命令**

文档只保留：

```powershell
$documentJson | python -m src.officecli_export --doc-type 通知 --output 成稿.docx
python -m src.officecli_export --check 成稿.docx --doc-type 通知
officecli view 成稿.docx outline
```

`skills/document-qa` 改为检查现有 DOCX；采集类 Skill 直接输出临时模型并调用新入口。事实审计继续列出文号、日期、百分比、金额和数量供核对，但不要求 Markdown 文件。

- [ ] **Step 3: 更新 AGENTS 与贡献规则**

将单一信息源改为 `prompts/` + OfficeCLI 模板 batch；新增“OfficeCLI 唯一 DOCX 引擎”“运行 JSON 不落盘”“先 help 再属性”“DOM → dotted → raw-set”“修改模板必须重建 manifest”的仓库规则。删除旧模板同步与 Markdown 成稿约定。

- [ ] **Step 4: 全仓扫描旧措辞**

Run:

```powershell
rg -n "generate_docx|src/docgen|Markdown.?DOCX|Markdown 成稿|official-document-drafting|skills/docx-export|check_sections" -g '!docs/superpowers/**' -g '!*.docx'
```

Expected: no matches. `Markdown` 仍可出现在“规则/任务/素材/提示词可以是 Markdown”的明确说明中。

- [ ] **Step 5: 重建生成文档并运行同步测试**

Run:

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
python -m pytest tests/test_build_sync.py tests/test_skill_routers.py tests/test_reference_consistency.py -q
```

Expected: all pass.

- [ ] **Step 6: 提交文档切换**

```bash
git add README.md AGENTS.md CONTRIBUTING.md SUPPORT.md CLAUDE.md skills src/adapters/offline/README.md docs/references dist SKILL.md prompts
git commit -m "文档：统一为 OfficeCLI 直达 DOCX 流程"
```

## Task 10: 拆分 CI 并完成最终验收

**Files:**
- Modify: `.github/workflows/ci.yml`
- Create: `pytest.ini`
- Modify: `requirements-dev.txt`
- Modify: `tests/test_officecli_integration.py`

- [ ] **Step 1: 注册 OfficeCLI 测试标记**

```ini
[pytest]
markers =
    officecli: requires OfficeCLI 1.0.135 or newer
```

- [ ] **Step 2: 将 CI 拆成 unit 和 officecli-integration**

`unit` 在 Ubuntu 安装 `requirements-dev.txt`，执行 ruff、`build_all.py --check` 和 `pytest -m "not officecli"`。`officecli-integration` 使用官方安装脚本安装 OfficeCLI，打印版本并由项目 preflight 强制 `>=1.0.135`，执行六文种集成测试和 HTML 结构渲染；job 名称不得包含“Word 视觉通过”。

- [ ] **Step 3: 在 worktree 虚拟环境运行完整静态与单元门槛**

Run:

```powershell
.venv\Scripts\python -m ruff check .
.venv\Scripts\python src/scripts/build_all.py --check
.venv\Scripts\python -m pytest -m "not officecli" -q
```

Expected: all pass.

- [ ] **Step 4: 运行 OfficeCLI 集成门槛**

Run: `.venv\Scripts\python -m pytest -m officecli -q`

Expected: six representative documents pass schema, structure, content, field and issues gates.

- [ ] **Step 5: 验证自包含 Skill 包**

在临时目录仅复制 `dist/skill/`，从该目录运行：

```powershell
python -m src.officecli_export --help
officecli --version
```

再将 `tests/fixtures/models/notice.json` 内容通过 stdin 传入打包运行时，确认生成和 `--check` 均通过；临时 JSON 只从测试夹具读取，不复制到交付目录。

- [ ] **Step 6: 执行最终破坏性切换审计**

Run:

```powershell
git status --short
git ls-files | rg "(^src/docgen/|generate_docx|check_sections|^assets/templates/|^skills/docx-export/)"
rg -n "generate_docx|src/docgen|Markdown.?DOCX|Markdown 成稿|official-document-drafting" -g '!docs/superpowers/**' -g '!*.docx'
git diff --check origin/main...HEAD
```

Expected: second and third commands return no matches; diff check returns no whitespace errors; only intentional worktree changes are present.

- [ ] **Step 7: 提交 CI 与最终门槛**

```bash
git add .github/workflows/ci.yml pytest.ini requirements-dev.txt tests/test_officecli_integration.py
git commit -m "测试：增加 OfficeCLI 集成与破坏性切换门槛"
```

- [ ] **Step 8: 使用 verification-before-completion 复核并准备交付**

重新运行 Step 3–6 的命令，记录 OfficeCLI 实际版本、六个样例结果、contact sheet 渲染后端和自包含包测试结果。未经用户明确要求，不 push、不创建 PR。
