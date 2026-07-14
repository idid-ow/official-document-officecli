---
name: ministry-news-daily
description: 浏览中央国家部委官网的最新动态，核实并汇总为每日《报告》DOCX。Use when the user requests a verified ministry or government news daily, policy update digest, or current national-affairs report.
---

# 部委新闻动态日报

从官方公开来源采集当日动态，核实后按《报告》文种生成 DOCX。

## 必读入口

- `skills/_common/web-collection.md`
- `prompts/doc-types/report-报告/spec.md`
- `prompts/core/doc-type-guardrails.md`
- `src/officecli_export/__main__.py`

## 流程

1. 确认统计日期、部委范围和输出路径。
2. 按共享采集规则低频检索官方页面，记录标题、发布时间、要点和原文链接。
3. 去重、核实日期与发布机关，没有来源的信息不写入成稿。
4. 在内存中形成 `doc_type=report` 的 schema v1 对象，直接通过 stdin 交给：

```powershell
$documentJson | python -m src.officecli_export --doc-type 报告 --output .\部委动态日报.docx --json
```

5. 只在 OfficeCLI QA 通过且文件存在时交付。

OfficeCLI 1.0.135+ 是硬依赖；本 Skill 不自动安装或升级它。
