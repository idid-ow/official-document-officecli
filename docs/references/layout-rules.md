# 公文版式说明

> 本文是读者摘要。精确数值以 `prompts/layout-profiles/*.toml` 和 `prompts/font-profiles/*.toml` 主源为准；与其他说明冲突时以主源为准。

## official-standard 口径

- A4 纸张，默认页边距：上 37mm、下 35mm、左 28mm、右 26mm。
- 正文固定行距 579 twips，标题与主送机关的段前段后值也由 profile 统一提供。
- 正文首行缩进 2 个汉字；段落两端对齐。
- 公文标题使用 2 号小标宋体，一级标题用黑体，正文使用仿宋系列。
- 文号、主送机关、落款、附件说明和版记均由语义组件生成，不用空格或空段落猜位置。

上述数值只为便于读者核对，运行时会直接读取 TOML profile，不从本文档解析数值。

## 分页与页码

- 新章节是否换页由结构对象中的 `page_break` 明确表达，不使用大量空行推页。
- 页码必须是 Word PAGE 字段，不得写成静态数字。
- 表格、附件、长标题和图片易影响分页，修改后必须重新检查。

## 验证

```powershell
python -m src.officecli_export --check .\成稿.docx --doc-type 通知 --json
officecli view .\成稿.docx outline
powershell -ExecutionPolicy Bypass -File .\scripts\verify_officecli_visual.ps1 -DocxPath .\成稿.docx
```

OfficeCLI 结构检查用于发现属性与节点问题；真实分页、字体替换、孤行和跨页表格必须以原生 Word 截图为准。
