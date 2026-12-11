"""API 正负向测试：真实 FastAPI 路由、SQLite FTS5 与明确标注的模型替身。"""

import pytest
from fastapi.testclient import TestClient
from wind_ops.config import Settings
from wind_ops.main import create_app
from wind_ops.model_gateway import ModelDraft


class StubModel:
    """只用于自动化测试的模型替身；测试报告不得把它描述为外部 LLM 已验证。"""

    async def generate(self, query, evidence):
        """返回符合协议的中文摘要和首条授权引用。"""

        return ModelDraft(summary=f"测试替身依据 {evidence[0]['id']} 生成待复核摘要。", citations=[evidence[0]["id"]])


@pytest.fixture()
def client(tmp_path):
    """为每个用例创建独立数据库，避免测试之间污染复核状态。"""

    settings = Settings("测试风电智能体", "test", f"sqlite:///{tmp_path}/test.db", ("http://localhost:3000",), True, "http://model.invalid/v1", "stub-model", "", 2)
    with TestClient(create_app(settings, StubModel())) as test_client:
        yield test_client


def run_payload(**changes):
    """构造合法运行输入；用例只覆盖需要变化的字段。"""

    payload = {"scenario": "normal", "org_id": "org_qingyuan", "business_id": "SCENE-TEST-001", "query": "告警 误报", "idempotency_key": "test-normal-001"}
    payload.update(changes)
    return payload


def test_health_and_real_fts5_search(client):
    """健康检查不得泄密，FTS5 应命中正确资料并隔离另一组织。"""

    health = client.get("/api/v1/health").json()
    assert health["ok"] is True
    assert "database_url" not in str(health)
    response = client.get("/api/v1/knowledge/search", params={"q": "告警 误报", "org_id": "org_qingyuan"}, headers={"X-User-Id": "inspector"})
    assert response.status_code == 200
    assert response.json()["data"]["results"][0]["id"] == "energy-inspection-f00"
    other = client.get("/api/v1/knowledge/search", params={"q": "其他组织 告警", "org_id": "org_other"}, headers={"X-User-Id": "inspector"})
    assert other.status_code == 403
    assert client.get("/api/v1/documents/other-org-secret", headers={"X-User-Id": "inspector"}).status_code == 404


def test_generic_irrelevant_query_does_not_retrieve_business_document(client):
    """通用词不得造成误检索，同时保留包含业务词的自然问题召回。"""

    irrelevant = client.get("/api/v1/knowledge/search", params={"q": "🙂🙂🙂 无关内容", "org_id": "org_qingyuan"}, headers={"X-User-Id": "inspector"})
    assert irrelevant.status_code == 200
    assert irrelevant.json()["data"]["results"] == []
    response = client.post("/api/v1/agent/runs", json=run_payload(query="🙂🙂🙂 无关内容", idempotency_key="test-irrelevant"), headers={"X-User-Id": "inspector"})
    assert response.json()["data"]["status"] == "needs-info"
    assert response.json()["data"]["model_status"] == "not_called"
    natural = client.get("/api/v1/knowledge/search", params={"q": "日均告警基线是多少？", "org_id": "org_qingyuan"}, headers={"X-User-Id": "inspector"})
    assert any(item["id"] == "energy-inspection-f00" for item in natural.json()["data"]["results"])


def test_agent_closed_loop_and_audit(client):
    """正常路径应完成检索、模型协议、待复核、人工批准与审计闭环。"""

    response = client.post("/api/v1/agent/runs", json=run_payload(), headers={"X-User-Id": "inspector"})
    assert response.status_code == 200
    run = response.json()["data"]
    assert run["status"] == "review"
    assert run["model_status"] == "success"
    assert isinstance(run["output"]["model_latency_ms"], (int, float))
    assert run["output"]["model_latency_ms"] >= 0
    assert "llm_draft_generated" in run["trace"]
    review_id = run["output"]["review_id"]
    assert client.get("/api/v1/reviews", headers={"X-User-Id": "inspector"}).json()["data"][0]["status"] == "pending"
    approved = client.post(f"/api/v1/reviews/{review_id}/approve", json={"note": "课程合成测试确认"}, headers={"X-User-Id": "inspector"})
    assert approved.json()["data"]["status"] == "approved"
    audit = client.get(f"/api/v1/audit/runs/{run['id']}", headers={"X-User-Id": "inspector"})
    assert audit.status_code == 200
    assert audit.json()["data"]["events"][0]["detail"]["writes"] == 0
    assert client.post(f"/api/v1/reviews/{review_id}/approve", json={"note": "重复"}, headers={"X-User-Id": "inspector"}).status_code == 409


def test_idempotency_does_not_duplicate_review(client):
    """同一幂等键必须返回旧运行，复核任务总数保持不变。"""

    first = client.post("/api/v1/agent/runs", json=run_payload(), headers={"X-User-Id": "inspector"}).json()["data"]
    before = len(client.get("/api/v1/reviews", headers={"X-User-Id": "inspector"}).json()["data"])
    second = client.post("/api/v1/agent/runs", json=run_payload(), headers={"X-User-Id": "inspector"}).json()["data"]
    after = len(client.get("/api/v1/reviews", headers={"X-User-Id": "inspector"}).json()["data"])
    assert second["duplicate"] is True
    assert second["id"] == first["id"]
    assert before == after


@pytest.mark.parametrize("scenario,status", [("missing", "needs-info"), ("conflict", "manual"), ("outage", "degraded"), ("injection", "blocked")])
def test_safe_stop_branches(client, scenario, status):
    """材料缺失、冲突、来源中断和提示词注入均不得生成批准结论。"""

    response = client.post("/api/v1/agent/runs", json=run_payload(scenario=scenario, idempotency_key=f"test-{scenario}"), headers={"X-User-Id": "inspector"})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == status
    assert data["output"]["review_id"] is None
    assert data["model_status"] == "not_called"


def test_role_org_and_validation_denials(client):
    """平台管理员、无身份、跨组织、无复核权角色和空输入均应被拒绝。"""

    assert client.post("/api/v1/agent/runs", json=run_payload(), headers={"X-User-Id": "platform"}).status_code == 403
    assert client.post("/api/v1/agent/runs", json=run_payload()).status_code == 401
    assert client.post("/api/v1/agent/runs", json=run_payload(scenario="unauthorized", org_id="org_other"), headers={"X-User-Id": "inspector"}).status_code == 403
    assert client.post("/api/v1/reviews/REV-001/approve", json={"note": "越权"}, headers={"X-User-Id": "planner"}).status_code == 403
    assert client.post("/api/v1/reviews/REV-001/reject", json={"note": ""}, headers={"X-User-Id": "safety"}).status_code == 400
    invalid = client.post("/api/v1/agent/runs", json=run_payload(query=""), headers={"X-User-Id": "inspector"})
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"


def test_model_error_uses_explicit_fallback(tmp_path):
    """外部模型异常时保留人工路径，并明确标记 fallback_after_error。"""

    class BrokenModel:
        """模拟模型网络或协议失败，不代表真实外部模型被调用。"""

        async def generate(self, query, evidence):
            """固定抛出异常，用于验证 Harness 的降级分支。"""

            raise RuntimeError("synthetic model failure")

    settings = Settings("测试风电智能体", "test", f"sqlite:///{tmp_path}/fallback.db", (), True, "http://model.invalid/v1", "broken-model", "", 2)
    with TestClient(create_app(settings, BrokenModel())) as test_client:
        response = test_client.post("/api/v1/agent/runs", json=run_payload(idempotency_key="test-model-fallback"), headers={"X-User-Id": "inspector"})
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["model_status"] == "fallback_after_error"
        assert data["status"] == "review"
        assert data["output"]["review_id"]


def test_inactive_identity_is_rejected(client, monkeypatch):
    """停用身份即使知道有效用户编号，也不能检索或运行。"""

    from dataclasses import replace
    from wind_ops.security import USERS

    monkeypatch.setitem(USERS, "inspector", replace(USERS["inspector"], active=False))
    response = client.get("/api/v1/knowledge/search", params={"q": "告警", "org_id": "org_qingyuan"}, headers={"X-User-Id": "inspector"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"
