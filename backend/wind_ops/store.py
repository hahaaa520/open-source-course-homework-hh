"""SQLite 持久化与 FTS5 检索；所有业务查询都带组织过滤。"""

from datetime import datetime, timezone
import json
import re
from typing import Any
from sqlalchemy import create_engine, text, Engine
from .schemas import BusinessError


def utc_now() -> str:
    """返回带时区的 UTC 时间；数据库不保存含糊的本地时间。"""

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


GENERIC_SEARCH_TOKENS = frozenset({"无关", "内容", "多少", "什么", "是否", "实现", "资料"})


def search_tokens(value: str) -> list[str]:
    """把中英文转换成检索词；过滤通用二元词，避免无关问题误命中业务资料。"""

    tokens: list[str] = []
    for part in re.findall(r"[\u4e00-\u9fff]+|[a-z0-9_-]+", value.lower()):
        if not re.fullmatch(r"[\u4e00-\u9fff]+", part):
            tokens.append(part)
        elif len(part) == 1:
            tokens.append(part)
        else:
            # “无关内容”不能仅凭“无关”命中审计资料；业务词仍保留 OR 检索，避免自然问题召回不足。
            tokens.extend(part[index:index + 2] for index in range(len(part) - 1) if part[index:index + 2] not in GENERIC_SEARCH_TOKENS)
    return list(dict.fromkeys(tokens))


class Store:
    """封装课程 MVP 的数据库操作；测试可传入独立临时数据库。"""

    def __init__(self, database_url: str):
        """创建 SQLAlchemy 引擎；SQLite 允许测试客户端跨线程访问。"""

        self.engine: Engine = create_engine(database_url, connect_args={"check_same_thread": False})

    def initialize(self) -> None:
        """建立表、FTS5 索引和合成资料；SQLite 不支持 FTS5 时明确报错。"""

        with self.engine.begin() as conn:
            conn.execute(text("""CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY, org_id TEXT NOT NULL, title TEXT NOT NULL,
                doc_type TEXT NOT NULL, version TEXT NOT NULL, updated TEXT NOT NULL,
                content TEXT NOT NULL, scope TEXT NOT NULL)"""))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS agent_runs (
                id TEXT PRIMARY KEY, org_id TEXT NOT NULL, business_id TEXT NOT NULL,
                scenario TEXT NOT NULL, status TEXT NOT NULL, input_json TEXT NOT NULL,
                output_json TEXT NOT NULL, trace_json TEXT NOT NULL, model_name TEXT NOT NULL,
                model_status TEXT NOT NULL, idempotency_key TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL)"""))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS review_tasks (
                id TEXT PRIMARY KEY, org_id TEXT NOT NULL, business_id TEXT NOT NULL,
                source_id TEXT NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL,
                citations_json TEXT NOT NULL, status TEXT NOT NULL, owner TEXT NOT NULL,
                decision_note TEXT NOT NULL, decided_by TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"""))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, org_id TEXT NOT NULL, run_id TEXT NOT NULL,
                action TEXT NOT NULL, actor TEXT NOT NULL, detail_json TEXT NOT NULL, created_at TEXT NOT NULL)"""))
            conn.execute(text("CREATE VIRTUAL TABLE IF NOT EXISTS document_fts USING fts5(chunk_id, org_id, search_tokens, content)"))
            if conn.execute(text("SELECT COUNT(*) FROM documents")).scalar_one() == 0:
                self._seed_documents(conn)
            if conn.execute(text("SELECT COUNT(*) FROM review_tasks")).scalar_one() == 0:
                self._seed_review(conn)

    def _seed_documents(self, conn: Any) -> None:
        """写入明确标注的合成资料；另一组织资料只用于跨租户负向测试。"""

        documents = [
            ("energy-inspection-f00", "org_qingyuan", "运维目标与告警基线", "访谈事实", "合成记录 v1", "2026-11-12 13:52", "顾明岚提供的合成访谈基线：日均告警 280 条、误报率 38%。误报率 15% 与有效告警响应 20 分钟均为待验证目标。重复告警需要先按业务编号归并，原始记录全部保留。", "A 区"),
            ("energy-inspection-f11", "org_qingyuan", "台风前传感器失联事件记录", "业务事件", "合成记录 v1", "2026-11-12 13:58", "台风前出现传感器失联，趋势图表面稳定并不代表设备正常。建议必须暂停，由授权人员核对后继续，错误结果不得覆盖原记录。", "A 区"),
            ("energy-inspection-f23", "org_qingyuan", "检修交接与责任确认规则", "执行条件", "合成记录 v1", "2026-11-12 13:55", "交接至少包含业务编号、当前版本、处理状态、未解决事项和接手人。只有具名人员确认接手后才结束上一岗位待办。", "A 区"),
            ("energy-inspection-f35", "org_qingyuan", "接口中断与快照恢复说明", "验证反馈", "合成记录 v1", "2026-11-12 13:56", "来源不可用时显示暂未更新，现有人工流程继续运行。重连后按业务编号幂等去重，不反复触发同一待办。", "A 区"),
            ("energy-inspection-f45", "org_qingyuan", "审计字段与追溯要求", "验证反馈", "合成记录 v1", "2026-11-12 13:57", "每次建议保留完整来源、版本、事实引用、输出、人工改动和签核人，能够重建一次处理链路，不记录口令或无关个人信息。", "A 区"),
            ("other-org-secret", "org_other", "其他组织内部记录", "负向测试", "合成记录 v1", "2026-11-12 14:00", "该记录包含告警与巡检词，但属于其他组织，任何青原用户都不得检索或按编号读取。", "其他"),
        ]
        for item in documents:
            conn.execute(text("INSERT INTO documents VALUES (:id,:org,:title,:type,:version,:updated,:content,:scope)"), dict(zip(("id", "org", "title", "type", "version", "updated", "content", "scope"), item)))
            terms = " ".join(search_tokens(f"{item[2]} {item[6]}"))
            conn.execute(text("INSERT INTO document_fts VALUES (:chunk,:org,:terms,:content)"), {"chunk": item[0], "org": item[1], "terms": terms, "content": item[6]})

    def _seed_review(self, conn: Any) -> None:
        """创建一条待复核合成草稿，便于首次启动即可验证人工关卡。"""

        now = utc_now()
        conn.execute(text("""INSERT INTO review_tasks VALUES
            ('REV-001','org_qingyuan','SCENE-energy-inspection-001','energy-inspection-f00',
            'QY-A03 重复振动告警归并草稿','建议将同一业务编号下的 7 条告警归并为一个核对任务，原始记录保持不变。',
            :citations,'pending','林亦舟','','',:now,:now)"""), {"citations": json.dumps(["energy-inspection-f00", "energy-inspection-f45"]), "now": now})

    def search(self, org_id: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """在当前组织内执行 FTS5 检索；无有效词或无命中时返回空列表。"""

        tokens = search_tokens(query)
        if not tokens:
            return []
        match = " OR ".join(f'"{token}"' for token in tokens[:24])
        sql = text("""SELECT d.*, bm25(document_fts) AS rank FROM document_fts
            JOIN documents d ON d.id=document_fts.chunk_id
            WHERE document_fts MATCH :match AND d.org_id=:org
            ORDER BY rank LIMIT :limit""")
        with self.engine.connect() as conn:
            rows = conn.execute(sql, {"match": match, "org": org_id, "limit": limit}).mappings().all()
        return [{**dict(row), "score": round(1 / (1 + abs(float(row["rank"]))), 4)} for row in rows]

    def get_document(self, org_id: str, document_id: str) -> dict[str, Any]:
        """按组织与编号读取原分块；不存在和跨组织统一返回未找到，避免泄露存在性。"""

        with self.engine.connect() as conn:
            row = conn.execute(text("SELECT * FROM documents WHERE id=:id AND org_id=:org"), {"id": document_id, "org": org_id}).mappings().first()
        if row is None:
            raise BusinessError("SOURCE_MISSING", "资料不存在或不属于当前组织。", 404)
        return dict(row)

    def find_run(self, org_id: str, idempotency_key: str) -> dict[str, Any] | None:
        """按组织和幂等键读取旧运行；组织条件防止跨租户猜测键值后读取结果。"""

        with self.engine.connect() as conn:
            row = conn.execute(text("SELECT * FROM agent_runs WHERE idempotency_key=:key AND org_id=:org"), {"key": idempotency_key, "org": org_id}).mappings().first()
        return self._run_dict(row) if row else None

    def create_run(self, run: dict[str, Any]) -> dict[str, Any]:
        """持久化运行、状态轨迹和模型状态；返回可安全展示的字典。"""

        with self.engine.begin() as conn:
            conn.execute(text("""INSERT INTO agent_runs VALUES
                (:id,:org_id,:business_id,:scenario,:status,:input_json,:output_json,:trace_json,
                :model_name,:model_status,:idempotency_key,:created_at)"""), run)
        return self._run_dict(run)

    def _run_dict(self, row: Any) -> dict[str, Any]:
        """把数据库 JSON 字段反序列化；损坏数据会明确失败而不是静默忽略。"""

        data = dict(row)
        for key in ("input_json", "output_json", "trace_json"):
            data[key.removesuffix("_json")] = json.loads(data.pop(key))
        return data

    def create_review(self, org_id: str, business_id: str, source_id: str, summary: str, citations: list[str], owner: str) -> dict[str, Any]:
        """创建待人工复核草稿；该操作不等于正式业务写入或外发。"""

        review_id = f"REV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
        now = utc_now()
        values = {"id": review_id, "org": org_id, "business": business_id, "source": source_id, "summary": summary, "citations": json.dumps(citations, ensure_ascii=False), "owner": owner, "now": now}
        with self.engine.begin() as conn:
            conn.execute(text("""INSERT INTO review_tasks VALUES
                (:id,:org,:business,:source,'风电巡检智能核对草稿',:summary,:citations,'pending',:owner,'','',:now,:now)"""), values)
        return self.get_review(org_id, review_id)

    def list_reviews(self, org_id: str) -> list[dict[str, Any]]:
        """列出当前组织的复核任务；其他组织任务不会被读取。"""

        with self.engine.connect() as conn:
            rows = conn.execute(text("SELECT * FROM review_tasks WHERE org_id=:org ORDER BY created_at DESC"), {"org": org_id}).mappings().all()
        return [self._review_dict(row) for row in rows]

    def get_review(self, org_id: str, review_id: str) -> dict[str, Any]:
        """读取单个复核任务；跨组织编号与不存在编号返回相同错误。"""

        with self.engine.connect() as conn:
            row = conn.execute(text("SELECT * FROM review_tasks WHERE id=:id AND org_id=:org"), {"id": review_id, "org": org_id}).mappings().first()
        if row is None:
            raise BusinessError("REVIEW_NOT_FOUND", "复核任务不存在或不属于当前组织。", 404)
        return self._review_dict(row)

    def _review_dict(self, row: Any) -> dict[str, Any]:
        """转换复核任务并展开引用列表。"""

        data = dict(row)
        data["citations"] = json.loads(data.pop("citations_json"))
        return data

    def decide_review(self, org_id: str, review_id: str, decision: str, note: str, actor: str) -> dict[str, Any]:
        """仅允许 pending 任务被具名人员确认或退回；退回必须保留原因。"""

        current = self.get_review(org_id, review_id)
        if current["status"] != "pending":
            raise BusinessError("INVALID_STATE", "该任务已完成复核，不能重复改变状态。", 409)
        if decision == "rejected" and not note.strip():
            raise BusinessError("VALIDATION_ERROR", "退回草稿必须填写原因。")
        with self.engine.begin() as conn:
            conn.execute(text("UPDATE review_tasks SET status=:status,decision_note=:note,decided_by=:actor,updated_at=:now WHERE id=:id AND org_id=:org"), {"status": decision, "note": note.strip(), "actor": actor, "now": utc_now(), "id": review_id, "org": org_id})
        return self.get_review(org_id, review_id)

    def audit(self, org_id: str, run_id: str, action: str, actor: str, detail: dict[str, Any]) -> None:
        """追加审计事件；审计表只插入，不提供更新或删除接口。"""

        with self.engine.begin() as conn:
            conn.execute(text("INSERT INTO audit_logs(org_id,run_id,action,actor,detail_json,created_at) VALUES (:org,:run,:action,:actor,:detail,:now)"), {"org": org_id, "run": run_id, "action": action, "actor": actor, "detail": json.dumps(detail, ensure_ascii=False), "now": utc_now()})

    def get_audit(self, org_id: str, run_id: str) -> dict[str, Any]:
        """读取当前组织的运行与审计；先校验运行归属再返回任何事件。"""

        with self.engine.connect() as conn:
            run = conn.execute(text("SELECT * FROM agent_runs WHERE id=:id AND org_id=:org"), {"id": run_id, "org": org_id}).mappings().first()
            if run is None:
                raise BusinessError("RUN_NOT_FOUND", "运行记录不存在或不属于当前组织。", 404)
            logs = conn.execute(text("SELECT * FROM audit_logs WHERE run_id=:id AND org_id=:org ORDER BY id"), {"id": run_id, "org": org_id}).mappings().all()
        return {"run": self._run_dict(run), "events": [{**dict(item), "detail": json.loads(item["detail_json"])} for item in logs]}
