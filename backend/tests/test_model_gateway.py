"""模型网关测试：使用 httpx MockTransport 检查真实请求序列化与响应校验。"""

import asyncio
import json
import httpx
import pytest
from wind_ops.config import Settings
from wind_ops.model_gateway import OpenAICompatibleModel
from wind_ops.schemas import BusinessError


def settings():
    """返回指向无效域名的测试配置；MockTransport 保证不会发出外网请求。"""

    return Settings("测试", "test", "sqlite:///:memory:", (), True, "http://model.invalid/v1", "test-model", "test-secret", 2)


def evidence():
    """返回一条允许引用的合成资料。"""

    return [{"id": "energy-inspection-f00", "version": "v1", "content": "合成告警基线"}]


def test_openai_compatible_http_request_and_json_response():
    """验证真实 httpx 请求路径、鉴权头、模型名和合法 JSON 响应解析。"""

    def handler(request):
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-secret"
        payload = json.loads(request.content)
        assert payload["model"] == "test-model"
        assert payload["response_format"] == {"type": "json_object"}
        system_prompt = payload["messages"][0]["content"]
        assert "目标值不是实际值" in system_prompt
        assert "资料未说明是否已实现" in system_prompt
        content = json.dumps({"summary": "带引用的草稿", "citations": ["energy-inspection-f00"]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    model = OpenAICompatibleModel(settings(), httpx.MockTransport(handler))
    draft = asyncio.run(model.generate("告警", evidence()))
    assert draft.summary == "带引用的草稿"
    assert draft.citations == ["energy-inspection-f00"]


def test_model_cannot_invent_citation():
    """模型返回白名单外引用时必须失败，不能把幻觉引用写入复核草稿。"""

    def handler(_):
        content = json.dumps({"summary": "错误引用", "citations": ["not-authorized"]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    model = OpenAICompatibleModel(settings(), httpx.MockTransport(handler))
    with pytest.raises(BusinessError) as error:
        asyncio.run(model.generate("告警", evidence()))
    assert error.value.code == "MODEL_CITATION_INVALID"
