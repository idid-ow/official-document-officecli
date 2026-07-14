# official-document-officecli

中文公文写作规则库、文种路由与 OfficeCLI DOCX 生成工具。项目从内存中的 schema v1 结构对象直接生成 Word 文件，OfficeCLI 是唯一 DOCX 引擎。

## 特性

- 15 种法定公文及简报、汇报材料、回复函、情况专报、讲话稿、工作总结、工作方案。
- 文种路由、事实边界、写作思路、字体与版式 profile 均由 `prompts/` 统一管理。
- schema v1 严格校验，支持段落、分级标题、表格、图片、换页和注释。
- 事务式输出：生成或 QA 失败时不覆盖原文件。
- 固定 QA 流程：`validate` → `outline` → `text` → `issues` → `styles` → 分页字段检查。
- 函、命令（令）、纪要使用校验过的 OfficeCLI 模板。

## 前置条件

- Python 3.11 或更高版本。
- [OfficeCLI](https://officecli.ai/) 1.0.135 或更高版本。

先按 OfficeCLI 官方说明安装，然后验证：

```powershell
python --version
officecli --version
```

本项目不会自动安装或升级 OfficeCLI，也不会修改 PATH、系统字体或 Microsoft Office 设置。运行时按以下顺序定位可执行文件：

1. `--officecli-bin` 显式路径；
2. `OFFICECLI_BIN` 环境变量；
3. PATH 中的 `officecli`；
4. Windows 默认路径 `%LOCALAPPDATA%\OfficeCLI\officecli.exe`。

若 OfficeCLI 缺失或版本过低，运行时会停止并返回错误，不会改用其他引擎。

## 安装项目

```powershell
gh repo clone idid-ow/official-document-officecli
Set-Location .\official-document-officecli
python -m src.officecli_export --help
```

本项目 Python 运行时仅使用标准库，无需额外 `pip install`。

## 快速生成 DOCX

在 PowerShell 中构造临时对象，通过管道交给运行时：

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

结构对象只经 stdin 传递，不应保存到业务目录。完整字段契约见 [fallback-template.md](./prompts/core/fallback-template.md)。

## 检查现有 DOCX

```powershell
python -m src.officecli_export --check .\成稿.docx --doc-type 通知 --json
officecli view .\成稿.docx outline
```

需要真实分页视觉核验时：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify_officecli_visual.ps1 -DocxPath .\成稿.docx
```

只有原生 Word 截图可作为真实分页核验依据；HTML 回退预览不算通过。

## schema v1 要点

- 顶层必填 `schema_version`、`doc_type` 和 `title`。
- `body[].kind` 只允许 `paragraph`、`heading`、`table`、`image`、`page_break`、`note`。
- `heading.level` 只允许 1–4。
- 函、命令（令）、纪要分别使用它们的 `special` 字段；其他文种使用空对象。
- 图片和附件路径必须位于 `--base-dir` 内，禁止 `..` 越级。
- `--doc-type` 必须与对象中的 `doc_type` 一致。

## Skill 使用

根目录 [SKILL.md](./SKILL.md) 是完整项目入口；[dist/skill](./dist/skill) 是可独立复制的精简包，内含运行时、规则、profile、OfficeCLI 模板和 QA 脚本。两者都不捆绑 OfficeCLI 可执行文件或字体二进制文件，使用者仍需先安装 OfficeCLI。

将 `dist/skill` 整体复制到宿主的 skill 目录即可，例如：

```powershell
Copy-Item -Recurse -Force .\dist\skill "$env:USERPROFILE\.codex\skills\official-document-officecli"
```

## 维护与测试

`prompts/` 是写作规则、文种、字体和版式的唯一主源。修改主源后运行：

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
python -m pytest -q
```

OfficeCLI 模板位于 `assets/officecli-templates/`，修改后必须重建 `manifest.toml` 中的 SHA-256，并运行集成测试。

## 项目结构

```text
prompts/                      写作规则与 profile 主源
src/officecli_export/         结构模型、规划、OfficeCLI 调用与 QA
assets/officecli-templates/   特殊文种模板及完整性清单
skills/                       手写薄路由 Skill
dist/skill/                   自包含 Skill 产物
dist/offline/                 离线结构化提示词产物
tests/                        单元、集成与防回归测试
样例/                         由 OfficeCLI 生成的代表性 DOCX
```

## 贡献与支持

- [贡献指南](./CONTRIBUTING.md)
- [支持说明](./SUPPORT.md)
- [Issue](https://github.com/idid-ow/official-document-officecli/issues)

## 许可证

见 [LICENSE](./LICENSE)。
