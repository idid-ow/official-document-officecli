---
name: policy-keyword-tracker
description: 围绕关键词跨部委检索、核实政策和动态，汇总为《情况专报》DOCX。Use when the user wants verified cross-ministry policy tracking, thematic policy analysis, or a special policy brief.
---

# 关键词政策跟踪

给定一个主题，从官方公开来源检索相关政策、措施和动态，按《情况专报》文种生成 DOCX。

## 必读入口

- `skills/_common/web-collection.md`
- `prompts/doc-types/special-report-情况专报/spec.md`
- `prompts/core/doc-type-guardrails.md`
- `src/officecli_export/__main__.py`

## 流程

1. 确认关键词、时间范围、部委范围、分析角度和输出路径。
2. 按共享采集规则低频检索官方页面，保留标题、文号、日期、发布机关、要点和链接。
3. 按效力、时间和主题去重，区分事实摘要与研判，不得虚构政策口径。
4. 在内存中形成 `doc_type=special-report` 的 schema v1 对象，直接通过 stdin 交给：

```powershell
$documentJson | python -m src.officecli_export --doc-type 情况专报 --output .\政策专报.docx --json
```

5. 只在 OfficeCLI QA 通过且文件存在时交付。

OfficeCLI 1.0.135+ 是硬依赖；本 Skill 不自动安装或升级它。
