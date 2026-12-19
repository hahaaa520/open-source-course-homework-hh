# 《开源创新思维》课程作业

本仓库保存华心怡的课程报告、风电巡检项目文档、商业化测算、可运行的前后端实现和静态交互 Demo。项目材料均基于合成案例，不代表真实客户授权、生产部署或业务验收。

## 风电巡检与运维协同

- **公开 Demo**：<https://vyys3x3odee6k.ok.kimi.link>
- **公开技术博客**：<https://vyys3x3odee6k.ok.kimi.link/#blog>
- **前端源码**：[`demo/wind-ops/`](demo/wind-ops/)
- **本地后端**：[`backend/`](backend/)
- **运行说明**：[`demo/wind-ops/README.md`](demo/wind-ops/README.md)、[`backend/README.md`](backend/README.md)

前端使用 React、TypeScript 和 Vite，展示业务工作台、RAG 检索、Wiki 与知识图谱、Harness 场景、人工复核、权限管理和技术博客。本地后端使用 FastAPI、SQLAlchemy 2、SQLite 与 FTS5，提供真实服务端检索、显式运行状态、组织与角色校验、人工复核和追加式审计。

公开网址默认是**静态降级版**，修改只保存到当前浏览器，不访问访客的 localhost。本地设置 `VITE_API_BASE_URL` 后才连接 FastAPI。默认未配置外部模型，系统明确显示规则降级；不连接或控制真实设备。

### 整改文档索引

| 文件 | 内容 |
| --- | --- |
| [`docs/01-业务挖掘报告.md`](docs/01-业务挖掘报告.md) | 机会、基线、决策链和合成证据边界 |
| [`docs/02-六角色访谈记录.md`](docs/02-六角色访谈记录.md) | 六个合成角色的事实、冲突与待核实项 |
| [`docs/03-现场调研报告.md`](docs/03-现场调研报告.md) | 现状流程、异常路径和四来源收敛 |
| [`docs/04-需求定义与验收追踪.md`](docs/04-需求定义与验收追踪.md) | P0 范围、验收条件和拒绝条件 |
| [`docs/风电巡检与运维协同-技术方案.md`](docs/风电巡检与运维协同-技术方案.md) | MVP 范围、技术栈、Harness、RAG、权限与安全边界 |
| [`docs/风电巡检与运维协同-智能体开发提示词.md`](docs/风电巡检与运维协同-智能体开发提示词.md) | 可复用的完整约束与交付提示词 |
| [`docs/风电巡检与运维协同-训练成果与核验记录.md`](docs/风电巡检与运维协同-训练成果与核验记录.md) | 已观察到的训练结果与未验证事项 |
| [`docs/测试工具使用报告.md`](docs/测试工具使用报告.md) | 测试环境、命令、结果、证据和限制 |
| [`docs/自测报告_f25011306_华心怡.docx`](docs/自测报告_f25011306_华心怡.docx) | 八方面 19 条用例、缺陷清单、真实证据与待本人签署的审核表 |
| [`docs/06-项目自评与优化记录.md`](docs/06-项目自评与优化记录.md) | 优化前基线、实际缺陷、修复内容、复测结果和剩余边界 |
| [`docs/ai-review/README.md`](docs/ai-review/README.md) | Ollama 本地模型双报告评审、原始输出与独立校验 |
| [`docs/evidence/self-check-2026-12-10.json`](docs/evidence/self-check-2026-12-10.json) | 真实本地服务与 Qwen 模型的 19 条 HTTP 自测原始记录 |
| [`docs/evidence/`](docs/evidence/) | 原始命令输出、19 条 HTTP 自测、真实页面截图和证据索引 |
| [`docs/风电巡检与运维协同-商业化测算.md`](docs/风电巡检与运维协同-商业化测算.md) | 首年成本、人天单价、报价区间及 ROI |
| [`docs/commercialization/`](docs/commercialization/) | 项目一页纸、成本拆解表、单价推导表 |
| [`docs/风电巡检与运维协同-安全报告.md`](docs/风电巡检与运维协同-安全报告.md) | 原始 SBOM、SCA、OpenSSF 预评估与安全建议 |
| [`docs/security/remediation-2026-12-17.md`](docs/security/remediation-2026-12-17.md) | 依赖升级、整改后 SBOM、零漏洞复扫与持续安全证据 |
| [`docs/07-评分整改与满分核验.md`](docs/07-评分整改与满分核验.md) | 两份教师报告的扣分映射、整改进度和远程核验边界 |
| [`SECURITY.md`](SECURITY.md) | 私密漏洞报告、响应时限、协调披露与课程数据边界 |

商业化训练口径：首年内部成本 274,000 元，训练报价区间 361,680～460,320 元。该区间高于合成访谈的 250,000 元首期预算上限，且保守收益假设下首年 ROI 为负，因此只支持受控验证，不构成正式报价或采购建议。

### 核心闭环快速核验

| 核验点 | 代码与证据入口 |
| --- | --- |
| 真实模型接入 | [`docs/ai-review/README.md`](docs/ai-review/README.md)、[`docs/evidence/self-check-2026-12-10.json`](docs/evidence/self-check-2026-12-10.json)；协议替身不冒充真实模型 |
| 人工确认与具名留痕 | `POST /api/v1/reviews/{review_id}/approve` 与 `/reject`；回归见 [`backend/tests/test_api.py`](backend/tests/test_api.py) 和 [`backend/tests/test_reliability.py`](backend/tests/test_reliability.py) |
| 负例拒答与安全停止 | 缺失、冲突、来源中断、提示词注入、越权、超长输入和异常模型输出测试；公开静态版不伪称在线智能体 |
| 幂等回放与审计追踪 | 相同幂等键保持运行、输出与轨迹一致；`GET /api/v1/audit/runs/{run_id}` 按组织隔离，跨组织读取返回 404 |
| 开源协作 | [Issue 截图](docs/evidence/github-issue-3-2026-12-05.png)、[PR 截图](docs/evidence/github-pr-4-2026-12-05.png)及下方原始链接 |
| 持续安全 | [`CI`](.github/workflows/ci.yml)、[`CodeQL`](.github/workflows/codeql.yml)、[`Dependabot`](.github/dependabot.yml) 和 [`CODEOWNERS`](.github/CODEOWNERS) |

当前后端自动化共 **21 项测试**（参数化展开计数），覆盖 FTS5、组织与角色权限、人工复核、幂等、审计、异常降级和模型协议。工作流配置只有推送后才可在 GitHub 上实际运行；本地通过不等于远程 CI 已通过。

## 开源协作记录

互评项目：[`Mireya-mm/talent-dispatch-1105`](https://github.com/Mireya-mm/talent-dispatch-1105)（MIT License）。

- [Issue #3：token 校验失败后登录流程读取空用户并崩溃](https://github.com/Mireya-mm/talent-dispatch-1105/issues/3)：记录线上复现环境、接口响应、代码原因和修复边界。
- [PR #4：处理登录初始化期间的 token 失效](https://github.com/Mireya-mm/talent-dispatch-1105/pull/4)：仅修改 `index.html`，增加 4 行状态保护与明确提示；已验证 token 失效和正常登录两条模拟路径。

PR 当前等待仓库维护者审核，尚未合并。修复范围是前端空值崩溃与误导性提示，不包含线上 token 签名配置本身。真实页面截图见证据目录。

## 作业 1：开源项目介绍与许可证测试方案

- **测试对象**：[代码仓鼠 · Repo Hamster](https://github.com/hahaaa520/kiro-repo-hamster)
- **测试工具**：ScanCode Toolkit 32.5.0
- **测试范围**：许可证、版权、包信息与文件扫描结果
- **报告文件**：[F250117-f25011306-华心怡-作业1.docx](F250117-f25011306-华心怡-作业1.docx)

本次采用“固定版本 → 工具全扫 → 零命中复核 → 风险分级 → 整改复扫”的策略，记录安装环境、原始命令、扫描摘要与剩余风险。测试时项目根目录缺少许可证，不能将扫描零命中理解为进入公有领域；本仓库新增代码采用根目录 [`LICENSE`](LICENSE) 中的 MIT License，第三方依赖仍分别遵循其许可证。

> 文件名沿用课程提交格式。公开展示时请注意其中包含的课程与个人标识信息。
