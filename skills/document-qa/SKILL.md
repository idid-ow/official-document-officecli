---
name: document-qa
description: 对已有中文公文 DOCX 执行 OfficeCLI 结构、文字、问题、样式和分页字段检查。Use when the user asks to check, review, lint, validate, inspect, or visually verify a Chinese official-document Word file rather than draft new content.
---

# 公文 DOCX 质检

只检查已有 `.docx`，不改写内容、不自动修复。

## 入口

- `src/officecli_export/qa.py`：固定 QA 编排。
- `docs/references/style-rules.md`：人工质量清单。
- `prompts/core/doc-type-guardrails.md`：文种边界。

## 流程

1. 确认目标文种和文件路径。
2. 运行 `officecli --version`，要求 1.0.135 或更高版本。若未安装，停止并告知用户先按官方说明安装。
3. 执行：

```powershell
python -m src.officecli_export --check .\成稿.docx --doc-type 通知 --json
officecli view .\成稿.docx outline
```

4. 按运行时固定顺序检查 `validate`、`outline`、`text`、`issues`、`styles` 和 PAGE 字段。
5. 需要真实分页时运行 `scripts/verify_officecli_visual.ps1`；只有原生 Word 截图算视觉通过。
6. 报告具体问题、定位与建议，但不在未获授权时修改文件。

不绕过非零退出码或 `passed=false`，不用其他引擎代替 OfficeCLI。
