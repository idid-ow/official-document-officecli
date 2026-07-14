# AGENTS.md

本仓库是“中文公文规则库 + 文种路由 + OfficeCLI DOCX 运行时”。默认使用中文沟通、写文档、写注释和提交信息。

## 唯一生成链路

- 输入是内存中的 schema v1 结构对象，通过 UTF-8 stdin 交给 `python -m src.officecli_export`。
- OfficeCLI 是唯一 DOCX 引擎，最低版本 1.0.135。不得新增其他 Word 渲染器、兼容入口或回退路径。
- 结构对象仅在运行时临时生成，不落盘；业务目录只保留用户素材和最终 DOCX。
- 生成或检查前先运行 `officecli --version`。本项目不自动安装、升级 OfficeCLI，不修改 PATH、字体或系统 Office 设置。
- OfficeCLI 定位顺序：`--officecli-bin` → `OFFICECLI_BIN` → PATH → Windows `%LOCALAPPDATA%\OfficeCLI\officecli.exe`。

## 单一信息源

- `prompts/` 是规则主源：`core/`、`doc-types/`、`font-profiles/`、`layout-profiles/`、`profiles/`。
- `prompts/font-profiles/*.toml` 和 `prompts/layout-profiles/*.toml` 是字体与版式数值的唯一主源；运行时直接读取 profile。
- `assets/officecli-templates/*.docx` 与 `manifest.toml` 共同构成特殊文种模板主源。修改模板后必须重建对应 SHA-256，再运行集成与视觉测试。
- `SKILL.md`、`dist/`和 `dist/skill/agents/openai.yaml` 是构建产物，不得手改。
- `docs/references/` 是读者说明；与 `prompts/` 冲突时以主源为准。
- `skills/*/SKILL.md` 是手写薄路由，只引用主源与现有入口，不复制长规则。

## OfficeCLI 实现约束

- 调用 OfficeCLI 前先查看对应子命令的 `--help`，不凭记忆猜参数。
- 操作 DOCX 时的优先级是：高层 DOM 操作 → dotted-property 修改 → 必要时使用 raw `set`。
- 子进程只传 argv，`shell=False`；批处理命令通过 stdin 传 JSON，不拼接 shell 字符串。
- Windows 下非 ASCII 批处理载荷使用 JSON Unicode 转义，避免代码页破坏。
- QA 顺序固定为 `validate` → `outline` → `text` → `issues` → `styles` → PAGE 字段。任一硬性检查失败不得交付。
- 真实分页视觉验证必须使用原生 Word 截图；HTML 回退仅供诊断。

## 业务素材和事实边界

- 一份文档的任务说明、素材摘要、图片和附件必须放在同一业务目录内。
- 图片和附件路径必须相对 `--base-dir`，不得使用 `..` 越级。运行时会拒绝越界路径。
- 成稿中的事实、数据、文件号、机关和人名、日期、会议结论、政策依据必须来自用户素材或可溯源公开来源。
- 信息不足时先请用户确认，不得虚构，不得把占位符交给最终运行时。

## 构建与验证

修改 `prompts/` 后重建所有在线和离线产物：

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
```

完成改动前至少运行：

```powershell
python -m pytest -q
python -m ruff check .
```

涉及 OfficeCLI 真实文件的改动还要运行标记为 `integration` 的测试；涉及样式、版式、模板或分页时要生成原生 Word 截图并人工检查。

## 仓库约定

- Python 3.11+；默认不引入第三方 Python 依赖。
- 未经用户明确要求不执行 `git push`。
- 保留用户的无关未提交改动，不使用破坏性 Git 命令。
- `CLAUDE.md` 仅指向本文件，不平行维护规则。
- 规则优先级：用户当次明确要求 > 本文件 > 其他说明文档。
