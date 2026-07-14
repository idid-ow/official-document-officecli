---
name: officecli-docx-export
description: Use when generating, validating, inspecting, or delivering Chinese official-document Word DOCX files with OfficeCLI, including 通知、请示、报告、函、命令、纪要 and other supported formal document types.
---

# OfficeCLI 公文 DOCX 导出

## Overview

将 schema v1 结构对象直接交给项目运行时生成 DOCX。不要创建或接受 Markdown 中间稿；OfficeCLI 1.0.135 或更高版本是硬依赖。

## Workflow

1. 在工作目录运行 `officecli --version`，确认版本不低于 1.0.135；找不到命令时停止并请用户先安装 OfficeCLI。
2. 阅读 `prompts/core/fallback-template.md` 的 schema v1 契约，以及目标文种 `prompts/doc-types/<id>-<文种>/meta.toml`。
3. 在内存中形成一个 JSON 对象。事实缺失时先补充确认；不得虚构，也不得保留占位符、`待核实`、模板说明或字面转义串。
4. 将 UTF-8 JSON 直接 pipe 到运行时，不保存 JSON：

```powershell
$model | ConvertTo-Json -Depth 20 -Compress |
  python -m src.officecli_export --doc-type 通知 --output .\通知.docx --base-dir . --json
```

5. 仅在退出码为 0、报告中 `passed` 为 `true` 且输出文件存在时交付 DOCX。不要交付 JSON、HTML 或临时截图。
6. 对现有文件运行 `python -m src.officecli_export --doc-type 通知 --check .\通知.docx --json`。需要真实分页核验时再运行 `scripts/verify_officecli_visual.ps1`，检查后删除临时图片。

## Input boundaries

- 只接受 schema v1 对象或现有 `.docx`；收到 Markdown 草稿时先转换为结构对象，不把 Markdown 传给导出器。
- 图片与附件路径必须位于 `--base-dir` 内，禁止 `..` 越级。
- 函、命令（令）、纪要分别填写其 `special` 字段；其他文种使用空对象。
- `--doc-type` 必须与 JSON 中的 `doc_type` 一致。

## Common mistakes

- OfficeCLI 未安装：停止生成并给出官方安装前置条件，不退回旧渲染器。
- QA 失败仍覆盖旧文件：运行时使用事务输出；不要绕过退出码或 `passed`。
- 把 HTML 当 Word 视觉通过：只有原生 Word screenshot 可标记为真实分页核验。
- 保存中间 JSON：使用管道临时传输，业务目录只保留最终 DOCX 和用户明确要求的素材。
