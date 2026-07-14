# 离线提示词适配器

本适配器为 WebUI、AnythingLLM、Qwen 本地前端、Claude.ai 等不直接安装 Skill 的宿主构建提示词。模型的输出契约是 schema v1 JSON 对象，该对象随后通过 stdin 交给 OfficeCLI 运行时。

## 主源与产物

- `prompts/core/`：共享政策、流程、写作和 schema 契约。
- `prompts/doc-types/`：各文种 `spec.md`、`meta.toml` 和示例。
- `prompts/profiles/default.toml`：默认构建 profile。
- `build.py`：离线产物构建入口。
- `dist/offline/default/`：可用的预构建产物。

修改主源后运行：

```powershell
python src/adapters/offline/build.py --all-profiles
python src/adapters/offline/build.py --all-profiles --check
```

或同时重建在线 Skill：

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
```

## 使用流程

1. 选择 `dist/offline/default/doc-types/<文种>/prompt.md`，或将 `system_prompt.md` 配置为系统提示词。
2. 将已核实的任务要求和素材提供给离线模型。
3. 要求模型只输出 schema v1 JSON 对象，不附带解释或代码围栏。
4. 人工检查事实、文种和字段；最终对象不得含占位符或未核实事实。
5. 不保存中间 JSON，直接用管道生成 DOCX：

```powershell
$documentJson | python -m src.officecli_export --doc-type 通知 --output .\成稿.docx --base-dir . --json
```

6. 检查现有文件：

```powershell
python -m src.officecli_export --check .\成稿.docx --doc-type 通知 --json
officecli view .\成稿.docx outline
```

`assets/officecli-policy.toml` 记录接口契约和推荐版本。适配器先使用当前已安装的 OfficeCLI；只有命令或响应接口失败时才建议切换到推荐版本 `1.0.135`。适配器不会自行安装、升级或降级 OfficeCLI，也不修改 PATH、字体或 Microsoft Office 设置；切换版本前必须向用户说明影响并取得确认。
