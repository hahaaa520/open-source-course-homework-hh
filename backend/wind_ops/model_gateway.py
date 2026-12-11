"""OpenAI 兼容模型网关：真实 HTTP 调用、超时、JSON 解析和引用白名单。"""

from dataclasses import dataclass
import json
from typing import Any
import httpx
from .config import Settings
from .schemas import BusinessError


@dataclass(frozen=True)
class ModelDraft:
    """保存模型草稿摘要及其引用的资料编号。"""

    summary: str
    citations: list[str]


class OpenAICompatibleModel:
    """调用 OpenAI 兼容 chat/completions；测试中可注入 MockTransport。"""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        """保存非敏感配置和可选测试传输；密钥只用于本次 Authorization 请求头。"""

        self.settings = settings
        self.transport = transport

    async def generate(self, query: str, evidence: list[dict[str, Any]]) -> ModelDraft:
        """请求模型生成 JSON 草稿；网络、格式或引用越界均抛出业务异常。"""

        allowed = [item["id"] for item in evidence]
        prompt = {
            "model": self.settings.model_name,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "你是风电巡检资料核对助手。只能依据给定证据生成中文只读草稿，不得控制设备、补写事实或许诺业务结果。必须区分基线、目标与实际结果：目标值不是实际值；资料未说明目标是否实现时，必须明确写“资料未说明是否已实现”，不得推断为已实现或未实现。资料没有答案时说明证据不足。输出 JSON：{\"summary\":字符串,\"citations\":资料编号数组}。"},
                {"role": "user", "content": json.dumps({"query": query, "allowed_citations": allowed, "evidence": [{"id": item["id"], "version": item["version"], "content": item["content"]} for item in evidence]}, ensure_ascii=False)},
            ],
        }
        headers = {"Authorization": f"Bearer {self.settings.model_api_key}"} if self.settings.model_api_key else {}
        try:
            async with httpx.AsyncClient(base_url=self.settings.model_base_url, timeout=self.settings.model_timeout_seconds, transport=self.transport) as client:
                response = await client.post("/chat/completions", json=prompt, headers=headers)
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise BusinessError("MODEL_UNAVAILABLE", "模型服务暂不可用，已保留规则降级路径。", 503) from exc
        return self._parse(content, allowed)

    def _parse(self, content: str, allowed: list[str]) -> ModelDraft:
        """解析模型 JSON 并校验引用白名单；多余文本按首个 JSON 对象截取。"""

        try:
            start = content.index("{")
            payload, _ = json.JSONDecoder().raw_decode(content[start:])
            summary = str(payload["summary"]).strip()
            citations = payload["citations"]
        except (ValueError, KeyError, TypeError) as exc:
            raise BusinessError("MODEL_OUTPUT_INVALID", "模型未返回规定的 JSON 草稿。", 502) from exc
        if not summary or not isinstance(citations, list) or not citations:
            raise BusinessError("MODEL_OUTPUT_INVALID", "模型摘要或引用为空。", 502)
        if any(not isinstance(item, str) or item not in allowed for item in citations):
            raise BusinessError("MODEL_CITATION_INVALID", "模型引用了未授权或不存在的资料。", 502)
        return ModelDraft(summary=summary[:2000], citations=list(dict.fromkeys(citations)))
