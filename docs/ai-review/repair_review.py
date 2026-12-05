"""使用同一本地模型修复明确校验错误，保留修复请求与完整原始响应。"""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

from run_review import OUTPUT_SCHEMA, RUBRIC, TARGETS
from validate_reviews import REPORTS, validate

OUT = Path(__file__).resolve().parent


def main() -> None:
    """针对一份报告重新生成完整 JSON；失败时保留旧文件并直接抛错。"""
    parser = argparse.ArgumentParser(description="修复 Ollama 评审中的明确错误")
    parser.add_argument("report_id", choices=["ours", "peer"])
    parser.add_argument("--model", default="qwen3:4b-instruct-2507")
    parser.add_argument("--extra-error", action="append", default=[])
    args = parser.parse_args()

    report_id = args.report_id
    report_path = REPORTS[report_id]
    report = report_path.read_text(encoding="utf-8")
    previous_path = OUT / f"{report_id}-ollama-raw.json"
    previous_raw_text = previous_path.read_text(encoding="utf-8")
    previous_raw = json.loads(previous_raw_text)
    previous_content = previous_raw["response"]["message"]["content"]
    validation = validate(report_id, report_path)
    errors = list(validation["errors"]) + args.extra_error
    if not errors:
        raise RuntimeError("没有校验错误或额外错误，拒绝无依据重评")

    target = next(item for item in TARGETS if item["id"] == report_id)
    original_input = f"report_id: {report_id}\n来源：{target['source']}\n\n--- 待评审报告开始 ---\n{report}\n--- 待评审报告结束 ---"
    correction_input = (
        f"{original_input}\n\n--- 上一轮未采用的模型 JSON ---\n{previous_content}\n"
        f"--- 上一轮结束 ---\n\n必须修复以下明确错误：\n"
        + "\n".join(f"{index}. {error}" for index, error in enumerate(errors, 1))
        + "\n\n请重新阅读报告并输出完整修正 JSON。evidence 必须从 JSON Schema 的 enum 原文候选中选择，"
        "不得自行拼接、删减或增加标点，且必须与对应评论直接相关。评论和建议写完整句子，不得截断。"
        "只保留最重要的 2 条优点和 2 条问题，语言简洁。不要输出 total 字段，独立程序会根据六项 scores 计算总分。"
        "不要修改报告原文，也不要把合理意见反向改成迎合作者。"
    )
    system_prompt = RUBRIC + "\n本次引文只能从原文候选枚举中选择，评论必须完整；不输出 total，覆盖前述 total 输出要求，由独立程序求和。"
    repair_schema = json.loads(json.dumps(OUTPUT_SCHEMA))
    repair_schema["properties"].pop("total")
    repair_schema["required"].remove("total")
    candidates = []
    for raw_line in report.splitlines():
        line = raw_line.strip()
        if line.startswith("- "):
            line = line[2:]
        if len(line) < 8 or line.startswith(("#", "```")) or set(line) <= set("|-: "):
            continue
        candidates.append(line)
    candidates = list(dict.fromkeys(candidates))
    if not candidates:
        raise RuntimeError("报告没有可用的原文引文候选")
    for section in ("strengths", "issues"):
        repair_schema["properties"][section]["minItems"] = 2
        repair_schema["properties"][section]["maxItems"] = 2
        repair_schema["properties"][section]["items"]["properties"]["evidence"]["enum"] = candidates
    repair_schema["properties"]["unverified"]["maxItems"] = 2
    payload = {
        "model": args.model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": correction_input},
        ],
        "stream": False,
        "format": repair_schema,
        "options": {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 1600},
    }
    prompt_text = f"【系统评审规则】\n{system_prompt}\n【用户输入】\n{correction_input}"
    # 请求发出前单独保存修复提示词，超时后也能复核实际输入。
    (OUT / f"{report_id}-repair-prompt.txt").write_text(prompt_text, encoding="utf-8")
    request = Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=1800) as response:
        raw = json.loads(response.read().decode("utf-8"))
    if not raw.get("done"):
        raise RuntimeError(f"{report_id} 修复响应未完成：{raw}")
    parsed = json.loads(raw["message"]["content"])
    derived_total = sum(parsed["scores"].values())
    review = dict(parsed)
    review["total"] = derived_total

    # 只有完整响应成功解析后才替换根目录结果；上一轮已另行归档到 attempts。
    (OUT / f"{report_id}-prompt.txt").write_text(prompt_text, encoding="utf-8")
    envelope = {
        "target": target["source"],
        "input_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
        "repair": {
            "previous_raw_sha256": hashlib.sha256(previous_raw_text.encode("utf-8")).hexdigest(),
            "errors": errors,
            "archive": "attempts/",
        },
        "derived": {"total": derived_total, "method": "独立程序对六项模型分数求和；模型不输出 total"},
        "request": payload,
        "response": raw,
    }
    (OUT / f"{report_id}-ollama-raw.json").write_text(json.dumps(envelope, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / f"{report_id}-review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"report": report_id, "model": args.model, "total": derived_total, "total_derived": True}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
