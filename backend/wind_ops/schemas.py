"""对外请求模型与统一响应结构。"""

from typing import Any, Literal
from pydantic import BaseModel, Field, ConfigDict


Scenario = Literal["normal", "missing", "conflict", "outage", "unauthorized", "injection"]


class RunRequest(BaseModel):
    """校验智能体运行输入；空白编号会在进入业务逻辑前被拒绝。"""

    model_config = ConfigDict(str_strip_whitespace=True)
    scenario: Scenario = "normal"
    org_id: str = Field(min_length=2, max_length=80)
    business_id: str = Field(min_length=3, max_length=120)
    query: str = Field(min_length=1, max_length=500)
    idempotency_key: str = Field(min_length=3, max_length=160)


class ReviewDecision(BaseModel):
    """校验人工复核意见；是否必须填写原因由退回接口继续约束。"""

    note: str = Field(default="", max_length=1000)


def success(data: Any) -> dict[str, Any]:
    """包装成功响应；错误字段保持为空对象，便于前端统一解析。"""

    return {"ok": True, "data": data, "error": {"code": "", "msg": ""}}


def failure(code: str, message: str) -> dict[str, Any]:
    """包装失败响应；数据固定为空，避免错误响应泄漏部分业务内容。"""

    return {"ok": False, "data": None, "error": {"code": code, "msg": message}}


class BusinessError(Exception):
    """携带稳定错误码与 HTTP 状态的业务异常。"""

    def __init__(self, code: str, message: str, status_code: int = 400):
        """初始化异常；调用方负责通过统一异常处理器返回 JSON。"""

        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
