# 风电巡检智能体本地后端

这是课程项目的本地 FastAPI 实现，使用 SQLite 持久化与 FTS5 全文检索。默认禁用外部模型，使用明确标注的确定性降级；不是生产服务，不连接真实风电设备或客户系统。

## 启动

在仓库根目录执行：

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.txt
.venv/Scripts/python -m uvicorn wind_ops.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

接口文档：`http://127.0.0.1:8000/docs`。默认数据库 `wind_ops.db` 创建在启动命令的工作目录，已被 Git 忽略。

## 自动化验证

```bash
.venv/Scripts/python -m pytest -q
# 另一个终端保持后端运行，再执行：
.venv/Scripts/python backend/verify.py --base-url http://127.0.0.1:8000
# 覆盖八个方面的 19 条记录；任一失败时返回非零退出码：
.venv/Scripts/python backend/self_check.py --output docs/evidence/self-check-2026-12-10.json
```

`self_check.py` 同样要求另一个终端保持后端运行；如需验证真实模型，须先按下一节显式启用 Ollama。脚本会保存每条用例的实际响应、HTTP 状态和耗时，不能用静态截图代替原始 JSON。

测试替身只验证模型网关契约、引用白名单和异常降级，不代表真实外部模型已通过。当前默认返回 `model_status=not_configured`。

当前共有 **21 项自动化测试**（按参数化用例展开计数）。除正常闭环外，`tests/test_reliability.py` 还集中验证：退回原因与决定人留痕、重复决定返回 409、幂等回放保持输出与轨迹一致、跨组织审计返回 404、501 字查询返回统一校验错误，以及非法 JSON、空摘要和空引用不会进入复核草稿。真实模型证据仍以 `docs/evidence/self-check-2026-12-10.json` 和 `docs/ai-review/` 为准。

## 可选：接入本地 Ollama 真实模型

默认配置仍然安全降级。以下 Bash 命令只在当前进程显式启用模型，不修改 `backend/config.yaml`，也不需要密钥：

```bash
# 先安装并启动 Ollama，准备已拉取的模型；可用 ollama list 核对名称。
export WIND_OPS_MODEL_ENABLED=true
export WIND_OPS_MODEL_BASE_URL=http://127.0.0.1:11434/v1
export WIND_OPS_MODEL_NAME=qwen3:4b-instruct-2507
export WIND_OPS_MODEL_TIMEOUT_SECONDS=90
.venv/Scripts/python -m uvicorn wind_ops.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Windows PowerShell 可使用 `$env:WIND_OPS_MODEL_ENABLED="true"` 等语法设置同名变量。模型名必须替换为本机实际已安装的模型。真实运行时响应包含 `model_status=success`、`model_name` 和 `model_latency_ms`，服务日志记录运行编号、状态与耗时，不记录密钥。模型失败时明确返回 `fallback_after_error`，不能当作真实模型成功。

真实模型自测应至少比较两个不同问题，并检查“资料未说明的事实”是否被编造。协议替身通过的 pytest 不能替代这一步。

## 本地前端联调

```bash
cd demo/wind-ops
cp .env.example .env.local
npm ci
npm run dev -- --host 127.0.0.1 --port 7100
```

公开部署时不要设置 `VITE_API_BASE_URL`，公开版保持静态降级，避免访问访客的 localhost。

## 接口与安全边界

- 统一返回 `{"ok": bool, "data": ..., "error": {"code": str, "msg": str}}`。
- `X-User-Id` 是本地课程身份夹具，不是生产认证；公开部署前必须替换为真实认证与服务端会话。
- 平台管理员默认不能读取业务正文；业务角色按组织隔离。
- 正常草稿必须进入人工复核；退回必须填写原因。
- 模型没有审批、业务写入、设备控制或外发工具。
- `writes=0`、`external_sends=0` 指外部业务写入和外发，不否认课程数据库会保存运行与审计记录。
