请按上面的固定规则和模板处理本次任务。

## 配置项（已是默认值，想改哪项就改哪项，其余保持默认即可）
- 任务类型：起草成稿（可改：提纲 / 改写 / 摘要 / 规范化整理）
- 目标文种：决定（decision）
- 当前 profile：default
- 语域：中央·国家部委正式行文（可改：省级机关 / 一般单位）
- 篇幅：完整结构（可改：只要提纲 / 精简）
- 输出：schema v1 JSON（将临时 pipe 到 OfficeCLI，不保存 JSON）

## 本文种起草要点（按此准备下面的「需你提供」，缺哪项就补哪项）
```markdown
- 先定用途：部署决策 / 表彰奖励 / 处分 / 修改废止。
- 必给：决定缘由与依据、决定事项、执行要求或生效日期。
- 表彰、处分须给事实与政策依据。
- 说明是否经会议表决（决定可由机关直接作出，区别于决议）。
- 典型取材来源：以本机关职权与会议表决结果为准；联网查决定依据的法规/上级决定、被修改废止文件清单（.gov.cn）。
```

## 需你提供
- 主送对象：[填写收文机关；公布性文种可留空，未定写 [主送单位]]
- 任务说明：[填写要写什么、主题与目的、时间要求]
- 原始材料：[逐条粘贴已确认的事实，带来源/日期；较长先压成要点；未确认的留占位、标待核实]

## 输出要求
- 只输出一个符合 schema v1 的 JSON 对象，不要输出代码围栏、说明或正文预览。
- 不要输出分析过程、思维链或与正文无关的解释。
- 信息不足时先请求补充；不得把占位符、待核实标记或模板说明写入最终对象。
- 未经材料明确支持的事实不得擅自补写。

## schema v1 字段契约
# OfficeCLI schema v1 结构契约

只输出一个 JSON 对象，不要输出代码围栏、解释文字或 Markdown 正文。`doc_type` 使用文种英文 ID；业务素材路径必须相对 `--base-dir` 且不得包含 `..`。

```json
{
  "schema_version": 1,
  "doc_type": "notice",
  "title": "公文标题",
  "title_breaks": [],
  "header": {
    "copy_number": "",
    "secrecy": "",
    "secrecy_period": "",
    "urgency": "",
    "agency": "发文机关",
    "document_number": "发文字号",
    "signer": ""
  },
  "recipient": "主送机关：",
  "body": [
    {"kind": "heading", "level": 1, "text": "一、事项"},
    {"kind": "paragraph", "text": "正文内容。"}
  ],
  "attachments": [],
  "closing": {
    "agency": "发文机关",
    "date": "2026年7月14日",
    "seal": "none",
    "note": ""
  },
  "record": {
    "primary_recipient": "",
    "copies": [],
    "printing_agency": "",
    "printing_date": ""
  },
  "special": {}
}
```

正文块 `kind` 只允许 `paragraph`、`heading`、`table`、`image`、`page_break`、`note`。标题层级只允许 1–4。函、命令（令）、纪要分别使用其 `special` 字段；其他文种保持空对象。不要在最终对象中保留占位符、`待核实`、模板说明或字面转义串；缺少事实时先向用户补充确认，不得虚构。
