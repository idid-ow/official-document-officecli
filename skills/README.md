# 手写薄路由 Skills

`skills/` 下的 Skill 只负责把具体任务路由到 `prompts/` 主源和既有运行时，不复制完整规则。

| Skill | 用途 | 主要入口 |
|---|---|---|
| `officecli-docx-export` | 生成、检查和交付 DOCX | `src/officecli_export/` |
| `document-qa` | 检查现有 DOCX 的结构、文字、样式和分页字段 | `src/officecli_export/qa.py` |
| `doc-type-routing` | 根据行文方向、目的和是否需要回应选文种 | `prompts/doc-types/` |
| `offline-prompt-packager` | 构建离线 schema v1 提示词 | `src/adapters/offline/build.py` |
| `skill-build` | 构建根 Skill 和自包含发布包 | `src/adapters/skill/build.py` |
| `ministry-news-daily` | 采集部委动态并生成《报告》DOCX | `prompts/doc-types/report-报告/` |
| `policy-keyword-tracker` | 跨部委跟踪专题政策并生成《情况专报》DOCX | `prompts/doc-types/special-report-情况专报/` |

OfficeCLI 1.0.135+ 是 DOCX 相关 Skill 的硬依赖，Skill 不会代为安装、升级或修改系统环境。运行前先执行 `officecli --version`。

薄路由由 `tests/test_skill_routers.py` 守护入口存在性；构建产物同步性由 `tests/test_build_sync.py` 守护。
