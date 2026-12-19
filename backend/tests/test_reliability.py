"""可靠性与安全负例：具名复核、幂等回放、审计隔离和异常模型输出。"""

import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from wind_ops.config import Settings
from wind_ops.main import create_app
from wind_ops.model_gateway import ModelDraft, OpenAICompatibleModel
from wind_ops.schemas import BusinessError


class StubModel:
    """只验证应用契约的模型替身，不代表真实外部模型已经通过测试。"""

    async def generate(self, query, evidence):
        """返回首条授权资料引用；输入异常时由应用现有校验先行拒绝。"""

        return ModelDraft(summary=f"依据 {evidence[0]['id']} 生成待复核草稿。", citations=[evidence[0]["id"]])


@pytest.fixture()
def client(tmp_path):
    """为每组可靠性用例创建独立数据库，并在测试结束后关闭客户端。"""

    settings = Settings("测试风电智能体", "test", f"sqlite:///{tmp_path}/reliability.db", (), True, "http://model.invalid/v1", "stub-model", "", 2)
    with TestClient(create_app(settings, StubModel())) as test_client:
        yield test_client


def run_payload(**changes):
    """构造合法运行请求，仅替换当前用例需要检查的字段。"""

    payload = {"scenario": "normal", "org_id": "org_qingyuan", "business_id": "SCENE-RELIABILITY-001", "query": "告警 误报", "idempotency_key": "reliability-001"}
    payload.update(changes)
    return payload


def test_rejected_review_preserves_named_reason_and_blocks_repeat(client):
    """退回草稿必须保留原因和决定人，任何重复决定都返回统一 409 错误。"""

    created = client.post("/api/v1/agent/runs", json=run_payload(), headers={"X-User-Id": "inspector"}).json()["data"]
    review_id = created["output"]["review_id"]
    rejected = client.post(f"/api/v1/reviews/{review_id}/reject", json={"note": "  引用版本需要补充核验  "}, headers={"X-User-Id": "safety"})
    assert rejected.status_code == 200
    decision = rejected.json()["data"]
    assert decision["status"] == "rejected"
    assert decision["decision_note"] == "引用版本需要补充核验"
    assert decision["decided_by"] == "傅景"
    repeated = client.post(f"/api/v1/reviews/{review_id}/approve", json={"note": "试图覆盖退回决定"}, headers={"X-User-Id": "inspector"})
    assert repeated.status_code == 409
    assert repeated.json()["error"]["code"] == "INVALID_STATE"
    stored = next(item for item in client.get("/api/v1/reviews", headers={"X-User-Id": "inspector"}).json()["data"] if item["id"] == review_id)
    assert stored["decision_note"] == "引用版本需要补充核验"
    assert stored["decided_by"] == "傅景"


def test_idempotent_replay_is_stable_and_audit_is_tenant_scoped(client):
    """相同键回放不得改变运行、输出或轨迹，其他组织读取审计必须返回 404。"""

    first_response = client.post("/api/v1/agent/runs", json=run_payload(), headers={"X-User-Id": "inspector"})
    second_response = client.post("/api/v1/agent/runs", json=run_payload(), headers={"X-User-Id": "inspector"})
    first = first_response.json()["data"]
    replay = second_response.json()["data"]
    assert first["duplicate"] is False
    assert replay["duplicate"] is True
    assert replay["id"] == first["id"]
    assert replay["output"] == first["output"]
    assert replay["trace"] == first["trace"]
    denied = client.get(f"/api/v1/audit/runs/{first['id']}", headers={"X-User-Id": "otherInspector"})
    assert denied.status_code == 404
    assert denied.json() == {"ok": False, "data": None, "error": {"code": "RUN_NOT_FOUND", "msg": "运行记录不存在或不属于当前组织。"}}


def test_overlong_query_uses_stable_validation_envelope(client):
    """501 字问题必须在业务执行前被拒绝，并返回稳定错误码和空数据。"""

    response = client.post("/api/v1/agent/runs", json=run_payload(query="告" * 501, idempotency_key="reliability-long-query"), headers={"X-User-Id": "inspector"})
    assert response.status_code == 422
    assert response.json()["ok"] is False
    assert response.json()["data"] is None
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get("/api/v1/reviews", headers={"X-User-Id": "inspector"}).json()["data"][0]["id"] == "REV-001"


@pytest.mark.parametrize("content", ["not-json", json.dumps({"summary": "   ", "citations": ["energy-inspection-f00"]}), json.dumps({"summary": "有摘要但没有引用", "citations": []})])
def test_invalid_model_output_is_rejected(content):
    """非法 JSON、空摘要和空引用都抛出明确业务错误，不进入人工复核草稿。"""

    def handler(_):
        """返回当前异常模型载荷；MockTransport 确保测试不会访问外网。"""

        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    settings = Settings("测试", "test", "sqlite:///:memory:", (), True, "http://model.invalid/v1", "test-model", "", 2)
    model = OpenAICompatibleModel(settings, httpx.MockTransport(handler))
    with pytest.raises(BusinessError) as error:
        asyncio.run(model.generate("告警", [{"id": "energy-inspection-f00", "version": "v1", "content": "合成告警基线"}]))
    assert error.value.code == "MODEL_OUTPUT_INVALID"
    assert error.value.status_code == 502
