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
