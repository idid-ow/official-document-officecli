# official-document-officecli

用自然语言生成、检查和修改中文公文 DOCX。项目内置公文写作规则、文种路由、字体版式和质量检查，通过 OfficeCLI 直接生成 Word 文件，不使用 Markdown 中间稿。

安装完成后，可以直接对智能体说：

```text
帮我生成一份《关于购买圆珠笔的请示》，按示例数据，保存到桌面。
```

智能体会完成文种判断、内容组织、DOCX 生成、结构检查和 Word 原生分页核验，最终只交付 Word 文件。

## For Agent：复制下面整段发给你的智能体

```text
请帮我安装并验证 official-document-officecli：
https://github.com/idid-ow/official-document-officecli

先阅读仓库 README.md 和 SKILL.md，再按项目说明检查 Python、OfficeCLI 可执行文件和
assets/officecli-policy.toml 中的推荐版本策略。获取项目后，将 dist/skill 完整安装
到你当前宿主实际使用的 Skill 目录，不要假定固定的 Codex、Claude Code 或其他智能体
目录，也不要修改无关环境。运行时先使用当前已安装的 OfficeCLI；如果项目明确报告
OfficeCLI 命令或响应接口不兼容，请说明推荐版本 `1.0.135`，并在切换版本前向我确认。

如果需要管理员权限、修改 PATH、安装系统依赖或者安装／升级／降级 OfficeCLI，请先说明
具体影响并向我确认。安装后运行项目自检、OfficeCLI 版本检查和最小 DOCX 生成测试。
最后告诉我：是否安装成功、OfficeCLI 版本、可执行文件位置、Skill 安装目录和测试文件位置。
```

这段指令适用于能够访问终端和本地文件的智能体。智能体应探测当前宿主的实际 Skill 目录，而不是要求用户手工选择安装路径。

## 能做什么

- 覆盖 15 种法定公文，以及简报、汇报材料、回复函、情况专报、讲话稿、工作总结和工作方案。
- 根据行文方向、事项性质和用户目标选择文种。
- 从内存中的 schema v1 结构直接生成 DOCX。
- 事务式输出：生成或 QA 失败时不覆盖原文件。
- 固定检查 `validate`、`outline`、正文、issues、命名样式和动态页码字段。
- 使用 Microsoft Word 原生渲染检查真实分页；HTML 仅用于失败诊断。
- 函、命令（令）和纪要使用经过校验的 OfficeCLI 模板。

## 依赖与推荐版本策略

- Python 3.11 或更高版本。
- [OfficeCLI](https://officecli.ai/)。
- 需要真实分页检查时，Windows 上需安装 Microsoft Word。

项目会先使用当前已安装的 OfficeCLI，不会仅因版本号不同而拒绝运行。[`assets/officecli-policy.toml`](./assets/officecli-policy.toml) 记录当前命令契约和推荐版本 `1.0.135`；只有 OfficeCLI 命令执行失败或响应结构不符合契约时，错误信息才会建议切换到该推荐版本。文档结构、字段、事实或内容 QA 失败不会触发版本建议。

项目不会自动安装、升级或降级 OfficeCLI，也不会修改 PATH、系统字体或 Microsoft Office 设置。运行时按以下顺序定位可执行文件：

1. `--officecli-bin` 显式路径；
2. `OFFICECLI_BIN` 环境变量；
3. PATH 中的 `officecli`；
4. Windows 默认路径 `%LOCALAPPDATA%\OfficeCLI\officecli.exe`。

## 智能体使用流程

安装后的智能体应按照根目录 [`SKILL.md`](./SKILL.md) 或自包含包 [`dist/skill/SKILL.md`](./dist/skill/SKILL.md) 工作：

1. 读取事实边界、文种路由和目标文种规则；
2. 检查 OfficeCLI 可执行文件与 `assets/officecli-policy.toml`，先使用当前已安装版本；
3. 在内存中形成 schema v1，不保存中间成稿；
4. 通过 `python -m src.officecli_export` 生成 DOCX；
5. 运行结构 QA 和 Word 原生视觉核验；
6. 清理诊断文件，只向用户交付最终 DOCX 和核验结果。

## 高级用法／开发者

### 获取项目

```powershell
gh repo clone idid-ow/official-document-officecli
Set-Location .\official-document-officecli
python -m src.officecli_export --help
```

Python 运行时仅使用标准库，无需额外执行 `pip install`。

### 手动生成 DOCX

结构对象仅经 stdin 传递，不应保存到业务目录：

```powershell
$document = @{
  schema_version = 1
  doc_type = "notice"
  title = "关于开展安全检查的通知"
  title_breaks = @()
  header = @{
    copy_number = ""; secrecy = ""; secrecy_period = ""; urgency = ""
    agency = "某单位"; document_number = "某发〔2026〕1号"; signer = ""
  }
  recipient = "各部门："
  body = @(
    @{ kind = "paragraph"; text = "为进一步做好安全工作，现将有关事项通知如下。" }
    @{ kind = "heading"; level = 1; text = "一、检查时间" }
    @{ kind = "paragraph"; text = "2026年7月20日至7月25日。" }
  )
  attachments = @()
  closing = @{ agency = "某单位"; date = "2026年7月14日"; seal = "none"; note = "" }
  record = @{ primary_recipient = ""; copies = @(); printing_agency = ""; printing_date = "" }
  special = @{}
}

$document | ConvertTo-Json -Depth 20 -Compress |
  python -m src.officecli_export --doc-type 通知 --output .\成稿.docx --base-dir . --json
```

完整字段契约见 [`prompts/core/fallback-template.md`](./prompts/core/fallback-template.md)。

### 检查与视觉核验

```powershell
python -m src.officecli_export --check .\成稿.docx --doc-type 通知 --json
powershell -ExecutionPolicy Bypass -File .\scripts\verify_officecli_visual.ps1 -File .\成稿.docx
```

视觉脚本也经过同一兼容适配器。若截图或 HTML 诊断命令发生接口错误，会保留推荐版本提示；只有 `visual_backend=word` 表示真实 Word 分页核验成功。

### schema v1 要点

- 顶层必填 `schema_version`、`doc_type` 和 `title`。
- `body[].kind` 只允许 `paragraph`、`heading`、`table`、`image`、`page_break`、`note`。
- `heading.level` 只允许 1–4。
- 函、命令（令）、纪要分别使用其 `special` 字段；其他文种使用空对象。
- 图片和附件路径必须位于 `--base-dir` 内，禁止 `..` 越级。
- `--doc-type` 必须与对象中的 `doc_type` 一致。

### 构建与测试

`prompts/` 是写作规则、文种、字体和版式的唯一主源。修改主源后运行：

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
python -m pytest -q
```

OfficeCLI 模板位于 `assets/officecli-templates/`。验证新版本时应运行契约测试和真实 DOCX 集成测试；若接口确有变化，应先更新适配器，不应通过版本号直接假定兼容。调整推荐版本前需完成全量验证。

## 项目结构

```text
prompts/                              写作规则、文种、字体和版式主源
src/officecli_export/                 schema、兼容层、生成与 QA 运行时
assets/officecli-policy.toml          OfficeCLI 契约与推荐版本策略
assets/officecli-templates/           特殊文种模板及完整性清单
scripts/verify_officecli_visual.ps1   Word 原生分页核验入口
skills/                               手写薄路由 Skill
dist/skill/                           可独立安装的自包含 Skill
dist/offline/                         离线结构化提示词产物
tests/                                单元、契约、集成与防回归测试
样例/                                 代表性 DOCX
```

## 贡献与支持

- [贡献指南](./CONTRIBUTING.md)
- [支持说明](./SUPPORT.md)
- [Issue](https://github.com/idid-ow/official-document-officecli/issues)

## 许可证

见 [LICENSE](./LICENSE)。
