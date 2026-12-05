# 测试证据索引

所有文件于 2026-12-05 从实际命令、浏览器响应或真实公开页面取得。截图只证明对应时刻的页面状态，不构成生产验收。

| 文件 | 证据内容 |
| --- | --- |
| `pytest-2026-12-05.txt` | 12 项 pytest 原始输出及 1 条依赖弃用警告 |
| `http-verify-2026-12-05.json` | 本地服务真实 HTTP 自测的 8 个通过环节 |
| `frontend-check-2026-12-05.txt` | 最终 ESLint、TypeScript 与 Vite 构建日志 |
| `browser-agent-run-200.json` | 浏览器 Harness 正常运行的 200 响应，含 run_id、轨迹和复核编号 |
| `browser-tenant-denied-403.json` | 浏览器跨组织请求的 403 与 `TENANT_MISMATCH` |
| `frontend-blog-desktop-2026-12-05.png` | 1440 × 1100 桌面技术博客，显示 FastAPI 联调与规则降级 |
| `frontend-mobile-2026-12-05.png` | 390 × 844 静态降级页面截图；用于版式记录，不代表完整移动端交互验收 |
| `github-issue-3-2026-12-05.png` | 外部仓库 Issue #3 的真实公开页面 |
| `github-pr-4-2026-12-05.png` | 外部仓库 PR #4 的真实公开页面，状态 Open |

## 可复现命令

```bash
.venv/Scripts/python -m pytest -q
.venv/Scripts/python backend/verify.py --base-url http://127.0.0.1:8000
cd demo/wind-ops
npm run lint
npm run build
```

HTTP 自测要求另一个终端已启动本地后端。截图中的运行编号与合成身份只用于课程验证，不能写成真实互测人员或真实客户记录。
