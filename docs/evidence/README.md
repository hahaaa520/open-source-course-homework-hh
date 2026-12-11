# 测试证据索引

下列文件分别于 2026-12-05 和 2026-12-10 从实际命令、浏览器响应或真实公开页面取得。截图只证明对应时刻的页面状态，不构成生产验收；文件名中的日期用于区分两轮结果，不能用后续修复倒填历史能力。

## 2026-12-10：八方面自测与优化复测

| 文件 | 证据内容 |
| --- | --- |
| `self-check-before-retrieval-fix-2026-12-10.json` | 修复前 19 条用例原始结果：18 条通过，`S6-3` 因通用词误检索失败 |
| `self-check-2026-12-10.json` | 修复后 19 条用例原始响应、HTTP 状态与真实耗时，19 条全部通过 |
| `pytest-2026-12-10.txt` | 15 项 pytest 原始输出及 1 条依赖弃用警告 |
| `frontend-check-2026-12-10.txt` | 最终 ESLint、TypeScript 与 Vite 构建日志 |
| `backend-ollama-before-retrieval-fix-2026-12-10.log` | 检索修复前真实模型后端日志 |
| `backend-ollama-after-retrieval-fix-2026-12-10.log` | 检索修复后真实模型后端日志 |
| `backend-ollama-ui-2026-12-10.log` | 页面验收期间的真实模型后端日志，不含模型密钥 |
| `dashboard-api-2026-12-10.png` | 本地工作台与真实 API 联调状态 |
| `harness-real-model-2026-12-10.png` | Harness 自定义问题表单及真实模型配置 |
| `harness-target-answer-2026-12-10.png` | 目标问题结果、`model_status=success`、模型名、耗时、运行及复核编号 |
| `harness-injection-blocked-2026-12-10.png` | 提示词注入被阻止，模型未调用 |
| `rag-search-hit-2026-12-10.png` | “台风 失联”检索命中授权资料 |
| `rag-empty-input-2026-12-10.png` | 空检索输入提示，不展示全部资料 |
| `review-approved-2026-12-10.png` | 具名人工确认后的合成测试复核记录 |
| `public-static-demo-2026-12-10.png` | 公开静态降级 Demo 的真实页面及边界提示 |
| `performance-stability-2026-12-10.png` | 根据最终 JSON 绘制的三次模型耗时和十次健康检查结果 |

## 2026-12-05：整改基线与开源协作

| 文件 | 证据内容 |
| --- | --- |
| `pytest-2026-12-05.txt` | 12 项 pytest 原始输出及 1 条依赖弃用警告 |
| `http-verify-2026-12-05.json` | 本地服务真实 HTTP 自测的 8 个通过环节 |
| `frontend-check-2026-12-05.txt` | 当日 ESLint、TypeScript 与 Vite 构建日志 |
| `browser-agent-run-200.json` | 浏览器 Harness 正常运行的 200 响应，含 run_id、轨迹和复核编号 |
| `browser-tenant-denied-403.json` | 浏览器跨组织请求的 403 与 `TENANT_MISMATCH` |
| `frontend-blog-desktop-2026-12-05.png` | 1440 × 1100 桌面技术博客，显示 FastAPI 联调与规则降级 |
| `frontend-mobile-2026-12-05.png` | 390 × 844 静态降级页面截图；用于版式记录，不代表完整移动端交互验收 |
| `github-issue-3-2026-12-05.png` | 外部仓库 Issue #3 的真实公开页面 |
| `github-pr-4-2026-12-05.png` | 外部仓库 PR #4 的真实公开页面，状态 Open |

## 可复现命令

```bash
.venv/Scripts/python -m pytest -q
# 另一个终端保持后端运行：
.venv/Scripts/python backend/verify.py --base-url http://127.0.0.1:8000
.venv/Scripts/python backend/self_check.py --output docs/evidence/self-check-2026-12-10.json
cd demo/wind-ops
npm run lint
npm run build
```

HTTP 自测要求另一个终端已启动本地后端。截图中的运行编号与合成身份只用于课程验证，不能写成真实互测人员或真实客户记录。部分 API 边界用例只有原始 JSON 而没有逐条页面截图，正式提交前应由作者本人核对，必要时补截。
