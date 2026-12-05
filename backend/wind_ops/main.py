"""FastAPI 入口：统一响应、CORS、业务接口和异常处理。"""

from typing import Any
from fastapi import FastAPI, Depends, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from .config import Settings, load_settings
from .harness import AgentHarness
from .schemas import BusinessError, ReviewDecision, RunRequest, failure, success
from .security import User, current_user, require_business_user, require_org, require_reviewer
from .store import Store


def create_app(settings: Settings | None = None, model: Any | None = None) -> FastAPI:
    """创建可测试应用；允许测试注入独立数据库和模型替身。"""

    config = settings or load_settings()
    store = Store(config.database_url)
    store.initialize()
    harness = AgentHarness(store, config, model)
    app = FastAPI(title=config.app_name, version="1.0.0", docs_url="/docs")
    app.state.store = store
    app.state.settings = config
    app.add_middleware(CORSMiddleware, allow_origins=list(config.cors_origins), allow_credentials=False, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Content-Type", "X-User-Id"])

    @app.exception_handler(BusinessError)
    async def business_error_handler(_: Request, exc: BusinessError) -> JSONResponse:
        """把预期业务失败转换为统一错误结构。"""

        return JSONResponse(status_code=exc.status_code, content=failure(exc.code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, __: RequestValidationError) -> JSONResponse:
        """隐藏内部校验堆栈，只返回稳定的输入错误码。"""

        return JSONResponse(status_code=422, content=failure("VALIDATION_ERROR", "请求字段缺失、为空或格式不正确。"))

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        """把 404、405 等框架错误也转换为统一结构。"""

        return JSONResponse(status_code=exc.status_code, content=failure("HTTP_ERROR", str(exc.detail)))

    @app.get("/api/v1/health")
    async def health() -> dict[str, Any]:
        """返回可公开的健康状态；不返回密钥、完整模型地址或数据库路径。"""

        return success({"status": "up", "environment": config.environment, "model_enabled": config.model_enabled, "model_name": config.model_name if config.model_enabled else "deterministic-fallback", "business_writes": 0, "external_sends": 0})

    @app.get("/api/v1/knowledge/search")
    async def search(q: str = Query(min_length=1, max_length=500), org_id: str = "org_qingyuan", user: User = Depends(current_user)) -> dict[str, Any]:
        """在服务端完成身份、组织和 FTS5 检索，不返回其他组织命中数。"""

        require_business_user(user)
        require_org(user, org_id)
        return success({"query": q, "org_id": org_id, "results": store.search(org_id, q)})

    @app.get("/api/v1/documents/{document_id}")
    async def document(document_id: str, user: User = Depends(current_user)) -> dict[str, Any]:
        """按编号读取当前组织原分块，用于核对模型引用。"""

        require_business_user(user)
        return success(store.get_document(user.org_id, document_id))

    @app.post("/api/v1/agent/runs")
    async def run_agent(request: RunRequest, user: User = Depends(current_user)) -> dict[str, Any]:
        """执行受限 Harness；响应包含状态轨迹、模型状态和人工任务编号。"""

        return success(await harness.run(request, user))

    @app.get("/api/v1/reviews")
    async def reviews(user: User = Depends(current_user)) -> dict[str, Any]:
        """列出当前组织的草稿及具名决定。"""

        require_business_user(user)
        return success(store.list_reviews(user.org_id))

    @app.post("/api/v1/reviews/{review_id}/approve")
    async def approve(review_id: str, decision: ReviewDecision, user: User = Depends(current_user)) -> dict[str, Any]:
        """由授权人员确认课程草稿；不写正式工单或设备系统。"""

        require_reviewer(user)
        result = store.decide_review(user.org_id, review_id, "approved", decision.note, user.name)
        store.audit(user.org_id, "", "review.approved", user.id, {"review_id": review_id, "business_writes": 0})
        return success(result)

    @app.post("/api/v1/reviews/{review_id}/reject")
    async def reject(review_id: str, decision: ReviewDecision, user: User = Depends(current_user)) -> dict[str, Any]:
        """退回课程草稿并强制保留原因。"""

        require_reviewer(user)
        result = store.decide_review(user.org_id, review_id, "rejected", decision.note, user.name)
        store.audit(user.org_id, "", "review.rejected", user.id, {"review_id": review_id, "reason": decision.note})
        return success(result)

    @app.get("/api/v1/audit/runs/{run_id}")
    async def audit(run_id: str, user: User = Depends(current_user)) -> dict[str, Any]:
        """读取当前组织某次运行的完整轨迹与审计事件。"""

        require_business_user(user)
        return success(store.get_audit(user.org_id, run_id))

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("wind_ops.main:app", host="127.0.0.1", port=8000, reload=False)
