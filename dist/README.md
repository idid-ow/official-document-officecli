# dist：自动构建产物

本目录中的文件由 `prompts/` 主源和构建脚本生成，请勿手动编辑。修改主源后运行：

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
```

- `offline/default/`：面向离线模型的 schema v1 结构化提示词。
- `skill/`：可独立复制的 Skill 包，包含 Python 运行时、规则、profile、OfficeCLI 模板与 QA 脚本。

`dist/skill` 需要 Python 3.11+。它会先使用当前已安装的 OfficeCLI；`assets/officecli-policy.toml` 记录接口契约和推荐版本 `1.0.135`，只有命令或响应接口失败时才建议切换。它不捆绑 OfficeCLI 可执行文件、不自动安装、升级或降级 OfficeCLI，也不修改 PATH、字体或 Microsoft Office 设置；切换版本前应先向用户说明影响并取得确认。
