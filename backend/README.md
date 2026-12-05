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
```

测试替身只验证模型网关契约、引用白名单和异常降级，不代表真实外部模型已通过。当前默认返回 `model_status=not_configured`。

## 本地前端联调

```bash
cd demo/wind-ops
cp .env.example .env.local
npm ci
npm run dev -- --host 0.0.0.0 --port 7100
```

公开部署时不要设置 `VITE_API_BASE_URL`，公开版保持静态降级，避免访问访客的 localhost。

## 接口与安全边界

- 统一返回 `{"ok": bool, "data": ..., "error": {"code": str, "msg": str}}`。
- `X-User-Id` 是本地课程身份夹具，不是生产认证；公开部署前必须替换为真实认证与服务端会话。
- 平台管理员默认不能读取业务正文；业务角色按组织隔离。
- 正常草稿必须进入人工复核；退回必须填写原因。
- 模型没有审批、业务写入、设备控制或外发工具。
- `writes=0`、`external_sends=0` 指外部业务写入和外发，不否认课程数据库会保存运行与审计记录。
