# 贡献指南

感谢你改进 `official-document-officecli`。提交问题前请先搜索 [Issues](https://github.com/idid-ow/official-document-officecli/issues)；提交修改时请说明目标、验证方法与可能的兼容性影响。

## 开发环境

- Python 3.11+
- OfficeCLI 1.0.135+

```powershell
python --version
officecli --version
python -m src.officecli_export --help
```

项目不负责安装或升级 OfficeCLI，也不应在构建或测试中修改 PATH、系统字体或 Microsoft Office 设置。

## 改动规则

- 写作、文种、字体和版式规则修改 `prompts/` 主源，不手改构建产物。
- DOCX 只能由 `src/officecli_export/` 调用 OfficeCLI 生成，不得引入第二套渲染引擎或兼容入口。
- schema v1 对象通过 stdin 临时传递，不将中间 JSON 提交到仓库。
- OfficeCLI 模板修改后重建 `assets/officecli-templates/manifest.toml` 中的 SHA-256，再运行集成与视觉验证。
- 调用 OfficeCLI 前查看子命令帮助；编辑优先使用 DOM，其次 dotted property，最后才是 raw `set`。

## 构建与测试

```powershell
python src/scripts/build_all.py
python src/scripts/build_all.py --check
python -m pytest -q
python -m ruff check .
```

改动生成或 QA 逻辑时，必须运行 OfficeCLI 集成测试。改动样式、版式或模板时，还必须检查原生 Word 截图。

## Pull Request

PR 请保持单一目标，附上实际运行的命令与结果。不要提交业务机密、个人信息、未授权字体或 OfficeCLI 可执行文件。
