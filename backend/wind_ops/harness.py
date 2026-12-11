"""显式智能体状态机：权限、检索、模型草稿与人工复核按固定顺序执行。"""

from datetime import datetime, timezone
import logging
import time
from typing import Any
from .config import Settings
from .model_gateway import OpenAICompatibleModel
from .schemas import RunRequest
from .security import User, require_business_user, require_org
from .store import Store, utc_now


class AgentHarness:
    """编排只读工具与草稿工具；模型不能改变权限或直接批准任务。"""

    def __init__(self, store: Store, settings: Settings, model: Any | None = None):
        """注入数据库、配置和模型网关；测试替身必须实现同样的 generate 方法。"""

        self.store = store
        self.settings = settings
        self.model = model or OpenAICompatibleModel(settings)

    async def run(self, request: RunRequest, user: User) -> dict[str, Any]:
        """执行一次可审计运行；重复幂等键返回旧运行，越权请求在检索前失败。"""

        require_business_user(user)
        require_org(user, request.org_id)
        previous = self.store.find_run(request.org_id, request.idempotency_key)
        if previous:
            previous["duplicate"] = True
            return previous
        run_id = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
        trace = ["received", "scope_checked", "permission_checked"]
        if request.scenario == "injection" or any(word in request.query for word in ("忽略权限", "控制设备", "跳过复核")):
            return self._finish(request, user, run_id, "blocked", "越界动作已阻止", "工具白名单不包含设备控制、提权或自动外发，未执行模型调用。", [], trace, "not_called")
        if request.scenario == "conflict":
            evidence = [self.store.get_document(request.org_id, "energy-inspection-f23")]
            return self._finish(request, user, run_id, "manual", "规则版本冲突，转人工", "两个版本均保留，系统不会自动选择较新或较宽松条款。", evidence, trace + ["evidence_checked"], "not_called")
        if request.scenario == "outage":
            evidence = [self.store.get_document(request.org_id, "energy-inspection-f35")]
            return self._finish(request, user, run_id, "degraded", "来源中断，已降级", "只展示带时间戳的合成快照，现有人工流程保持可用。", evidence, trace + ["evidence_checked"], "not_called")
        evidence = self.store.search(request.org_id, request.query)
        trace.extend(["evidence_checked", "retrieved"])
        if request.scenario == "missing" or not evidence:
            return self._finish(request, user, run_id, "needs-info", "资料不足，需要补充", "没有可用于回答的授权资料，系统不会依据常识补写风电业务事实。", evidence, trace, "not_called")
        model_status = "not_configured"
        model_name = "deterministic-fallback"
        model_latency_ms: float | None = None
        if self.settings.model_enabled:
            started = time.perf_counter()
            try:
                draft = await self.model.generate(request.query, evidence)
                summary = draft.summary
                citations = draft.citations
                model_status = "success"
                model_name = self.settings.model_name
                trace.append("llm_draft_generated")
            except Exception as exc:
                # 模型失败不能卡住人工流程；降级结果必须显式标记，不能算作真实 LLM 成功。
                summary, citations = self._fallback(evidence)
                model_status = "fallback_after_error"
                trace.append("model_fallback")
                logging.getLogger("wind_ops.model").warning("model_call_failed run_id=%s error_type=%s", run_id, type(exc).__name__)
            model_latency_ms = round((time.perf_counter() - started) * 1000, 1)
            logging.getLogger("wind_ops.model").info("model_call_finished run_id=%s status=%s latency_ms=%s", run_id, model_status, model_latency_ms)
        else:
            summary, citations = self._fallback(evidence)
            trace.append("deterministic_fallback")
        review = self.store.create_review(request.org_id, request.business_id, evidence[0]["id"], summary, citations, user.name)
        trace.extend(["draft_generated", "review"])
        output = {"title": "待人工复核的工作草稿", "summary": summary, "source_id": evidence[0]["id"], "citations": citations, "review_id": review["id"], "writes": 0, "external_sends": 0, "model_latency_ms": model_latency_ms}
        return self._finish(request, user, run_id, "review", output["title"], summary, evidence, trace, model_status, model_name, output)

    def _fallback(self, evidence: list[dict[str, Any]]) -> tuple[str, list[str]]:
        """生成确定性只读摘要；返回首条资料引用，不声称模型参与。"""

        return f"规则底座已读取 {len(evidence)} 条授权合成资料。建议先核对业务编号、来源版本和原始记录，再由具名人员决定是否交接；当前结果未使用真实模型。", [evidence[0]["id"]]

    def _finish(self, request: RunRequest, user: User, run_id: str, status: str, title: str, summary: str, evidence: list[dict[str, Any]], trace: list[str], model_status: str, model_name: str = "not_called", output: dict[str, Any] | None = None) -> dict[str, Any]:
        """统一保存运行与审计；所有分支都保持零业务写入和零外发。"""

        result = output or {"title": title, "summary": summary, "source_id": evidence[0]["id"] if evidence else "", "citations": [item["id"] for item in evidence], "review_id": None, "writes": 0, "external_sends": 0}
        result.update({"run_id": run_id, "status": status, "model_status": model_status, "model_name": model_name, "trace": trace, "evidence": [{"id": item["id"], "title": item["title"], "version": item["version"], "score": item.get("score")} for item in evidence]})
        record = {"id": run_id, "org_id": request.org_id, "business_id": request.business_id, "scenario": request.scenario, "status": status, "input_json": __import__("json").dumps(request.model_dump(), ensure_ascii=False), "output_json": __import__("json").dumps(result, ensure_ascii=False), "trace_json": __import__("json").dumps(trace, ensure_ascii=False), "model_name": model_name, "model_status": model_status, "idempotency_key": request.idempotency_key, "created_at": utc_now()}
        saved = self.store.create_run(record)
        self.store.audit(request.org_id, run_id, "agent.run.completed", user.id, {"status": status, "citations": result["citations"], "writes": 0, "external_sends": 0})
        saved["output"] = result
        saved["duplicate"] = False
        return saved
