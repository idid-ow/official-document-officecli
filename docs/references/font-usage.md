# 字体使用说明

> 本文是读者摘要。字体名称、字号与缺失策略以 `prompts/font-profiles/*.toml` 主源为准；与其他说明冲突时以主源为准。

## 默认公文字体

`official-standard` profile 的核心口径：

- 版头与标题：小标宋系列；
- 一级标题：黑体；
- 次级标题：楷体_GB2312；
- 正文：仿宋_GB2312。

精确字号及字体 family 映射直接由 profile 与 `assets/fonts/catalog.toml` 读取，不在代码或散文中重复硬编码。

## 安装与分发边界

- OfficeCLI 运行时只向 DOCX 写入字体名称，不将本地字体二进制文件嵌入交付物。
- 项目不自动安装系统字体，不修改字体注册表或 Microsoft Office 设置。
- 发布 Skill 时不应捆绑未明确授权的字体文件；使用者应在本地合法准备。
- `missing_font_policy = "error"` 时，缺少必需字体应停止生成，不得静默替换后声称版式合格。

## 核验

```powershell
python -m src.officecli_export --check .\成稿.docx --doc-type 通知 --json
officecli view .\成稿.docx styles
```

样式检查只能证明 DOCX 中写入了目标字体名称。最终视觉效果还取决于打开文件的电脑是否安装相应字体，重要交付应用原生 Word 截图复核。
