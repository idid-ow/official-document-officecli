# OfficeCLI 公文导出链破坏性改造设计

日期：2026-07-14  
状态：已获用户批准，已完成设计自审

## 1. 背景与目标

本仓当前以 `prompts/` 维护公文规则和文种定义，先生成 Markdown 成稿，再由自研 Python OOXML 渲染器生成 DOCX。此次改造彻底取消 Markdown 公文中间层，删除旧渲染器和兼容入口，改为：

```text
用户素材与任务
    ↓
公文规则、事实约束与文种路由
    ↓
运行时临时公文模型（内存 JSON）
    ↓
OfficeCLI 命令规划器
    ↓
OfficeCLI batch / DOM / 必要时 raw-set
    ↓
DOCX
    ↓
结构、内容、Schema 与视觉 QA
```

规则说明、任务文件和素材文件仍可采用 Markdown；被取消的是“公文成稿 Markdown → DOCX”这一中间链路。最终交付只保留 DOCX，不保存临时 JSON 或 batch 文件。

## 2. 范围与非目标

### 2.1 本次范围

- 保留并继续使用 `prompts/core/`、`prompts/doc-types/`、字体 profile、版式 profile 和文种路由。
- 用内存公文模型统一表达版头、主体、附件、落款、版记和特殊文种要素。
- 用 OfficeCLI 创建、编辑、检查和渲染 DOCX。
- 通用公文从空白 DOCX 构建；信函、命令（令）、纪要允许使用由 OfficeCLI 可重复构建的专用基础模板。
- 删除旧 Markdown 成稿模板、Markdown 解析导出器、自研 OOXML 打包器和旧测试。
- 将主 Skill 重命名为 `official-document-officecli`，将导出薄路由重命名为 `officecli-docx-export`。
- 更新 README、AGENTS、Skill、构建器、样例、CI 和生成产物中的旧链路说明。

### 2.2 非目标

- 不自动生成、仿制或嵌入公章、签名章。
- 不接入正式发文字号申请、签发、审签和印发流程。
- 不声称替代用户单位现行红头模板或内部办文制度。
- 不输出旧版 `.doc`。
- 不在仓库中分发 OfficeCLI 二进制。
- 不保留旧 `generate_docx.py 成稿.md` 命令的兼容入口或迁移提示。

## 3. 运行时依赖

OfficeCLI 是硬运行时依赖。用户需先安装 OfficeCLI；基本创建、DOM 操作、结构校验和 HTML 渲染不要求安装 Microsoft Office。Windows 上安装 Word 后，可通过 OfficeCLI 使用真实 Word 完成高保真截图、字段刷新和最终视觉核验。

运行入口必须在创建输出文件前执行：

1. 定位 `officecli`：优先使用显式 `--officecli-bin`，其次使用 `OFFICECLI_BIN`，然后搜索 `PATH`；Windows 最后检查默认用户级安装路径 `%LOCALAPPDATA%\OfficeCLI\officecli.exe`，以兼容安装后尚未刷新 PATH 的当前进程。
2. 执行 `officecli --version`。
3. 校验版本不低于 `1.0.135`。该版本已确认支持本设计使用的 DOCX style、section、奇偶 footer、stdin batch、PAGE field、`validate`、`issues`、`outline` 和 contact sheet 能力。
4. 未安装、版本过低或不可执行时立即失败，输出官方安装地址和当前检测结果。

不得在运行时静默下载、自动安装或自动升级 OfficeCLI。README、Skill 元数据和安装说明必须声明 `officecli` 为必需命令。CI 使用显式固定版本或受控版本约束，避免最新版漂移导致不可重复结果。

## 4. 架构与模块

新增目录：

```text
src/officecli_export/
├── __init__.py
├── __main__.py     # python -m src.officecli_export 入口
├── cli.py          # stdin JSON、参数解析、退出码
├── models.py       # 公文结构模型与字段校验
├── profiles.py     # 文种、字体和版式 TOML 加载
├── planner.py      # 公文模型 → OfficeCLI 操作计划
├── components.py   # 版头、标题、正文、落款、版记等组件
├── templates.py    # 特殊文种模板选择与创建
├── runner.py       # OfficeCLI 调用、临时文件、原子替换
└── qa.py           # 结构、内容、Schema、字段和视觉检查
```

各模块边界如下：

- `models.py` 不调用 OfficeCLI，只接收 Python 对象并验证业务结构。
- `profiles.py` 只读取项目主源，不生成文档。
- `components.py` 把单个语义组件转换为 OfficeCLI 操作，不负责进程执行。
- `planner.py` 按顺序组合组件操作，并选择语义 DOM、dotted 属性或 `raw-set` 层级。
- `runner.py` 只管理外部进程、临时文件和事务性输出，不理解公文语义。
- `qa.py` 只读取生成结果并产生机器可判断的报告。
- `cli.py` 是唯一公共 Python 入口，负责组装上述模块。

公开调用形式：

```powershell
$documentJson | python -m src.officecli_export `
  --doc-type 通知 `
  --output 成稿.docx
```

对已有 DOCX 的独立质检入口为：

```powershell
python -m src.officecli_export --check 成稿.docx --doc-type 通知
```

该入口取代旧的 Markdown 章节检查脚本，并复用同一套 OfficeCLI 结构、内容、Schema 和视觉 QA；不得要求先导出或保存 Markdown 成稿。

标准输入中的 JSON 由 Skill 在运行时生成。CLI 读取后保存在内存中；规划器生成的 batch JSON 通过 OfficeCLI 标准输入传递，不写入磁盘。正常生成阶段唯一包含业务内容的临时产物是目标目录中的临时 DOCX。显式视觉核验可在系统临时目录生成 HTML 或截图诊断产物，但必须在 agent/人工检查后清理，且不得作为正式交付物保留。

所有外部进程必须使用 `subprocess` 参数数组和 `shell=False`，batch 内容通过 `input=` 传入。不得把用户正文、标题、路径或字段拼进 shell 命令字符串，避免引号、美元符号、换行和恶意内容造成命令注入或内容损坏。

stdin、stdout、stderr 与 OfficeCLI batch 统一使用 UTF-8。Python 入口从 `sys.stdin.buffer` 读取并按 `utf-8-sig` 解码，以兼容带或不带 BOM 的输入；向 OfficeCLI 传递 UTF-8 字节，不依赖 Windows 控制台代码页。所有机器可解析 JSON 输出也固定为 UTF-8。

## 5. 公文模型

公文模型至少包含：

- `schema_version`：模型协议版本，首版固定为整数 `1`；未知版本直接拒绝。
- `doc_type`：文种标识。
- `font_profile`、`layout_profile`：通常由文种路由给出，可受用户明确要求覆盖。
- `header`：份号、密级、保密期限、紧急程度、发文机关标志、发文字号、签发人。
- `title`：标题文本和经规则确认的断行提示。
- `recipient`：主送机关。
- `body`：有序内容块；支持自然段、一级至四级标题、表格、图片、分页和说明块。
- `attachments`：附件说明、附件标题和附件内容引用。
- `closing`：发文机关署名、成文日期、印章占位状态、附注。
- `record`：主送移入版记、抄送机关、印发机关、印发日期等。
- `special`：信函、命令、纪要等文种的专用字段。

模型采用 Python 标准库 `dataclasses` 和显式验证，不引入第三方依赖。未知字段、错误类型、非法层级、缺少必要字段、越级素材路径和相互冲突的要素必须在文档创建前失败。

事实和业务字段不得由导出层补造。缺失信息只能保留经规则允许的显式占位状态，正式交付前由 QA 阻止未确认占位符泄漏。

## 6. OfficeCLI 构建策略

### 6.1 通用文种

通用文种从空白 DOCX 构建：

1. 使用 `officecli create --locale zh-CN` 创建 DOCX，并进入 resident mode。默认不使用 `--minimal`，以保留跨 Word/WPS/OfficeCLI 更稳定的基础包结构，再由公文样式覆盖默认外观。
2. 设置 A4、页边距、版心、文档网格、CJK 字距和字段刷新。
3. 创建公文专用命名样式。
4. 按模型添加版头、发文字号、红色分隔线、标题、主送机关、正文、附件、落款和版记。
5. 创建真实 PAGE 字段及奇偶页页脚。
6. 保存并关闭 resident，确认文件锁释放后进入 QA。

OfficeCLI 使用优先级固定为：语义 DOM → dotted 属性 → `raw-set`。只有已查询当前安装版本的 `officecli help`，确认语义层无法表达目标后，才允许使用 `raw-set`。

### 6.2 特殊文种

信函、命令（令）、纪要可使用专用基础 DOCX 模板。模板必须同时具有：

- 可审查的 OfficeCLI batch 构建源；
- 可重复生成脚本；
- 结构测试；
- 生成后的 DOCX 基准文件；
- OfficeCLI 版本记录。

不得只手工提交无法重建的二进制模板。模板中不包含真实机关名称、公章、签名、文号或其他业务数据。

`dist/skill/` 必须是可独立安装的自包含包，除规则 references 外还要携带 `src/officecli_export/` 运行时、其必需的 profile/文种元数据、OfficeCLI 模板构建源和基础 DOCX。构建同步测试同时校验这些文本与二进制资源，避免安装后的 Skill 引用仓库外文件。独立包仍只依赖 Python 3.11+ 标准库与用户预装的 OfficeCLI，不复制 OfficeCLI 二进制。

### 6.3 版式基线

正式公文 profile 采用 GB/T 9704—2012 基线：

- A4，210 mm × 297 mm。
- 上 37 mm、下 35 mm、左 28 mm、右 26 mm。
- 版心 156 mm × 225 mm。
- 每面约 22 行、每行约 28 字。
- 标题 2 号小标宋；一级标题 3 号黑体；二级标题 3 号楷体；三级、四级标题及正文 3 号仿宋。
- 发文字号、主送机关、落款、附件和版记按文种与公文规则编排。
- 红色分隔线使用段落边框，不使用空表格或图片模拟。
- 单页码右空一字、双页码左空一字，使用真实 PAGE 字段和两侧一字线。

OfficeCLI 通用 Word Skill 中面向商务报告的 11–12 pt 默认值不适用于正式公文；本项目的公文 profile 优先。

## 7. 字体策略

保留现有字体 profile 和 `assets/fonts/` 目录。导出层按 profile 设置 Latin、East Asia 和 complex script 字体槽。

- 不自动安装字体。
- 不自动嵌入授权状态不明确的字体。
- 字体缺失时按 profile 决定“失败”或“使用明确列出的开源替代字体”。
- 正式公文默认应对缺少核心公文字体给出显式警告或失败，不得静默使用 Word 默认字体。
- 字体许可证和分发边界继续在 README 与字体目录说明中保留。

## 8. 分页与视觉处理

标题均衡断行、印章区容纳、版记贴底、附件换页和横排表格不能只依赖字符高度估算。规划器先按规则设置结构和分页提示，再使用 OfficeCLI 结果进行验证。

Windows 环境优先通过 OfficeCLI 调用真实 Word 生成整份 contact sheet；发现问题后定位到单页高分辨率截图。没有 Word 时使用 OfficeCLI HTML 渲染作为结构性视觉检查，并在报告中标注未完成真实 Word 分页验证。视觉诊断统一写入系统临时目录或用户显式指定的核验目录，检查完成即清理；最终交付目录只保留 DOCX。跨平台 CI 不做像素级截图比较，避免字体和渲染器差异导致脆弱测试；视觉基准用于结构、页数、异常空白和明显溢出判断，最终精细版式由 Windows + Word 核验。

## 9. 事务与错误处理

生成过程必须写入目标文件同目录的临时 DOCX。只有全部强制 QA 通过后，才原子替换目标路径。执行替换前必须运行 `officecli close` 并确认 resident 已释放文件锁；原子替换失败时保留原目标文件并返回错误。

以下情况均返回非零退出码且不覆盖已有成品：

- OfficeCLI 缺失、版本不兼容或命令失败；
- 公文模型无效；
- OfficeCLI batch 任一操作失败；
- Open XML Schema 校验失败；
- 必需样式、字段、页眉页脚或结构块缺失；
- 发现未确认占位符、转义字符或内部模板说明；
- 强制视觉检查发现明显截断、重叠、异常空白页或版式错误。

错误信息包含阶段、操作编号、OfficeCLI 退出码和经过脱敏的 stderr。不得把完整正文或敏感字段写入日志。默认清理失败 DOCX；公文模型和 batch 全程只存在于内存与进程标准输入中。测试可通过内部夹具保留无敏感内容的诊断产物，正式 CLI 不提供旧流程回退。

## 10. QA 与测试

### 10.1 单元测试

- 公文模型字段与组合验证。
- 文种、字体和版式 profile 解析。
- 标题层级、附件、落款和版记规划。
- OfficeCLI 操作顺序与属性映射。
- 临时路径清理与原子替换。

单元测试不要求 OfficeCLI。

### 10.2 结构集成测试

使用 OfficeCLI 生成通知、请示、报告、函、命令、纪要等代表性 DOCX，检查：

- A4、页边距和文档网格；
- 字体、字号和命名样式；
- 红色分隔线；
- 签发人标签与姓名的混合字体；
- 奇偶页 PAGE 字段及位置；
- 附件、落款、附注和版记；
- 特殊文种模板结构。

### 10.3 OfficeCLI 交付门槛

每个成品至少执行：

- `officecli validate`
- `officecli view outline`
- `officecli view text`
- `officecli view issues`
- 必需字段和样式的 `get` / `query`
- 占位符、转义字符和内部模板文本泄漏检查

`view issues` 采用公文 profile 专用规则集解释结果：已知且有依据的公文格式差异可进入版本化允许列表，未知问题、内容泄漏、结构错误和严重格式问题必须失败。不得简单要求“零告警”，也不得忽略全部告警。

### 10.4 视觉测试

- 代表性样例生成全页 contact sheet。
- Windows 本地测试使用真实 Word 渲染。
- CI 无 Word 时允许使用 HTML 渲染，但不能把它报告为真实 Word 视觉通过。
- 发现问题后修正并重新执行完整 QA，不只重跑失败项。

### 10.5 CI

CI 分为不依赖 OfficeCLI 的单元测试和依赖 OfficeCLI 的集成测试。集成测试显式安装受控 OfficeCLI 版本，执行生成、Schema 和结构 QA。若官方分发暂不支持固定版本安装，CI 必须记录实际版本并强制版本不低于 `1.0.135`，不能静默使用未知或过低版本。

## 11. 删除、保留与替换清单

### 11.1 删除

- `src/docgen/`
- `src/scripts/generate_docx.py`
- `src/scripts/check_sections.py`
- `src/renderers/docx.py`
- `src/renderers/validate.py`
- `tests/test_generate_docx.py`
- 旧 Markdown 成稿章节检查测试、Markdown→DOCX 专用解析和兼容代码
- `assets/templates/*.md` 公文成稿模板
- 样例中的公文成稿 `.md` 和对应“提示词→Markdown→DOCX”说明

### 11.2 保留

- `prompts/core/`
- `prompts/doc-types/`
- 字体、版式和构建 profile
- `task.md`、`materials.md` 等业务输入素材
- 文种路由、事实校验、联网采集和离线提示词打包能力
- 最终 DOCX 样例

### 11.3 替换

- 主 Skill：`official-document-officecli`
- 导出薄路由：`officecli-docx-export`
- 导出实现：`src/officecli_export/`
- 成稿接口：stdin 内存 JSON → OfficeCLI stdin batch → DOCX
- 测试：模型/规划器单元测试 + OfficeCLI 集成与视觉测试
- 文档：统一描述新链路并删除旧命令

## 12. 成功标准

- 仓库中不存在可执行的 Markdown→DOCX 导出路径。
- 旧生成器、旧 OOXML 打包器和旧兼容入口被删除。
- 旧 Markdown 成稿质检入口被 OfficeCLI DOCX 质检入口取代。
- 代表性文种能从运行时 JSON 生成 DOCX。
- OfficeCLI 是唯一 DOCX 创建和修改引擎。
- 结构测试、OfficeCLI Schema、内容检查和代表性视觉检查通过。
- 生成失败不会覆盖已有文件或留下正式半成品。
- README、AGENTS、Skill、CI、样例和生成产物不存在旧流程描述。
- 用户安装 OfficeCLI 后可按文档完成生成；未安装时得到清晰、即时、无副作用的错误。

## 13. 实施切片

本设计覆盖多个相互关联的子系统，实施计划必须按以下可独立验证的切片推进：

1. **运行基础**：依赖发现、版本检查、公文模型、profile 加载、stdin batch runner、事务性输出和单元测试。
2. **通用公文**：样式、页面、版头、标题、正文、落款、版记、奇偶页码及通知/请示/报告代表性集成测试。
3. **特殊文种**：信函、命令（令）、纪要的可重建模板、路由和测试。
4. **质量门槛**：OfficeCLI 结构 QA、问题允许列表、contact sheet、Windows + Word 核验和 CI。
5. **破坏性切换**：删除旧渲染器、旧 Markdown 成稿质检器、旧 Markdown 成稿模板和旧测试，重命名 Skill，生成自包含运行时 Skill 包，重建生成产物并更新全部文档和样例。

开发分支在前四个切片期间可以暂时保留旧代码用于对照，但任何阶段都不得新增对旧接口的依赖；第五个切片完成后的最终树中不保留兼容入口或双轨运行模式。
