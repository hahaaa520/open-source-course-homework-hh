"""独立校验 AI 评审的分值、总分、必填字段与原文引文，不修改模型输出。"""

import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
LIMITS = {
    "reproducibility": 25,
    "coverage": 20,
    "evidence": 20,
    "redlines": 15,
    "limitations": 10,
    "clarity": 10,
}
REPORTS = {
    "ours": ROOT / "docs" / "测试工具使用报告.md",
    "peer": OUT / "inputs" / "peer-test-report.md",
}


def validate(report_id: str, report_path: Path) -> dict[str, object]:
    """返回一份校验结果；缺少文件或 JSON 无法解析时明确记为失败。"""

    errors: list[str] = []
    review_path = OUT / f"{report_id}-review.json"
    try:
        review = json.loads(review_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"report_id": report_id, "valid": False, "errors": [f"无法读取评审：{exc}"]}

    report = report_path.read_text(encoding="utf-8")
    raw_path = OUT / f"{report_id}-ollama-raw.json"
    try:
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
        environment = json.loads((OUT / "environment.json").read_text(encoding="utf-8"))
        expected_model = environment.get("model")
        if raw.get("request", {}).get("model") != expected_model:
            errors.append("原始请求模型与正式环境记录不一致")
        expected_hash = hashlib.sha256(report_path.read_bytes()).hexdigest()
        if raw.get("input_sha256") != expected_hash:
            errors.append("原始响应中的输入 SHA-256 与当前报告不一致")
        raw_response = raw.get("response", {})
        if not isinstance(raw_response, dict) or not raw_response.get("done") or raw_response.get("model") != expected_model:
            errors.append("原始响应未完成或响应模型与正式环境记录不一致")
        content = raw_response.get("message", {}).get("content") if isinstance(raw_response, dict) else None
        if content is None and isinstance(raw_response, dict):
            content = raw_response.get("response")
        raw_review = json.loads(content)
        derived = raw.get("derived")
        if isinstance(derived, dict):
            if "total" in raw_review:
                errors.append("独立求和模式的原始模型响应不应包含 total")
            derived_total = sum(raw_review.get("scores", {}).values())
            if derived.get("total") != derived_total:
                errors.append("原始响应派生记录中的 total 与模型分项不一致")
            expected_review = dict(raw_review)
            expected_review["total"] = derived_total
        else:
            expected_review = raw_review
        if expected_review != review:
            errors.append("review.json 与原始模型响应及独立求和记录不一致")
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        errors.append(f"无法核对原始响应：{exc}")

    scores = review.get("scores", {})
    calculated_total = 0
    for dimension, maximum in LIMITS.items():
        score = scores.get(dimension)
        if not isinstance(score, (int, float)) or isinstance(score, bool):
            errors.append(f"{dimension} 不是数值")
            continue
        if not 0 <= score <= maximum:
            errors.append(f"{dimension}={score} 超出 0～{maximum}")
        calculated_total += score

    # 两份固定报告的评分锚点也自动核验，避免模型只在表面上满足数值范围。
    if report_id == "ours" and scores.get("reproducibility", 0) > 20:
        errors.append("我方报告缺少具体依赖安装命令和初始化步骤，reproducibility 不得超过 20")
    if report_id == "peer" and scores.get("evidence", 0) > 12:
        errors.append("对方报告只有汇总与断言举例、没有原始日志路径或原文摘录，evidence 不得超过 12")

    if review.get("report_id") != report_id:
        errors.append("report_id 与输入不一致")
    if review.get("total") != calculated_total:
        errors.append(f"total={review.get('total')}，分项求和={calculated_total}")

    evidence_count = 0
    for section in ("strengths", "issues"):
        entries = review.get(section, [])
        if not isinstance(entries, list):
            errors.append(f"{section} 不是数组")
            continue
        if not 2 <= len(entries) <= 4:
            errors.append(f"{section} 应有 2～4 条，实际为 {len(entries)} 条")
        for index, entry in enumerate(entries):
            evidence = entry.get("evidence", "") if isinstance(entry, dict) else ""
            evidence_count += 1
            if not evidence or evidence not in report:
                errors.append(f"{section}[{index}] 的 evidence 不是报告原文精确子串")
            if section == "issues" and (not isinstance(entry, dict) or entry.get("severity") not in {"high", "medium", "low"}):
                errors.append(f"issues[{index}] 的 severity 无效")

    summary = review.get("summary")
    if not isinstance(summary, str) or not summary or len(summary) > 100:
        errors.append("summary 缺失、不是字符串或超过 100 字")
    unverified = review.get("unverified")
    if not isinstance(unverified, list) or len(unverified) < 2:
        errors.append("unverified 至少需要两项")
    if evidence_count == 0:
        errors.append("没有任何可核对的原文引文")

    return {
        "report_id": report_id,
        "valid": not errors,
        "reported_total": review.get("total"),
        "calculated_total": calculated_total,
        "evidence_count": evidence_count,
        "errors": errors,
    }


def main() -> None:
    """校验双方结果，保存机器可读结论；存在错误时以非零状态退出。"""

    results = [validate(report_id, path) for report_id, path in REPORTS.items()]
    output = {
        "scope": "仅校验 AI 文档评审结构与引文，不代表测试执行或教师评分",
        "results": results,
        "all_valid": all(result["valid"] for result in results),
    }
    (OUT / "validation.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    if not output["all_valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
