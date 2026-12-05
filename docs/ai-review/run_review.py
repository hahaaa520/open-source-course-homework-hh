"""使用本机 Ollama 对两份测试报告执行同标准文档评审并保存原始证据。"""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

RUBRIC = """你是严格的软件测试文档评审员。只评审用户消息中的报告，不运行代码，不把报告声明当作你亲自验证的事实。
按以下六个维度分别给整数分，不得突破上限：
- reproducibility 可复现性，25：环境、依赖安装、初始化、命令和版本。缺少依赖安装或初始化步骤时不能超过 20。
- coverage 测试设计，20：正常、异常、边界、权限和核心业务是否具体。只写概括而没有具体场景时不能超过 12。
- evidence 结果证据，20：原始输出、日志路径、断言明细、运行编号或截图是否可核对。只有汇总数字而没有原始日志路径或原文摘录时不能超过 12。
- redlines 安全与负向测试，15：越权、人工关卡、失败降级等是否有具体测试场景。只有原则没有场景时不能超过 8。
- limitations 限制与诚实边界，10：合成/真实、模型替身、技术/业务验收和未测项是否明确。
- clarity 文档清晰度，10：结构、术语、数字口径与读者操作是否清楚。

必须遵守：
1. evidence 字段只能逐字复制用户消息中“待评审报告”的连续短句，禁止复制本评审标准，禁止改写原文或标点。禁止把“待评审报告”“报告原文连续短句”等占位文字填进 evidence。
2. 评论必须针对报告里的具体内容，不得只复述评分标准，不得在 comment 中照抄“不能超过”等扣分规则，不得声称执行了测试或读取了其他代码。
3. 写出 2～4 条具体优点和 2～4 条具体问题；若某维度有可改进项，该维度不得满分。不要迎合作者，不要给教师评分或课程成绩。
4. total 必须等于六项 scores 的算术和。输出前逐项相加复核，例如 20+15+12+10+10+10=77，不要把 total 固定为 100。
5. unverified 至少列出两项仅凭报告无法核实的事项。
6. 只输出一个 JSON 对象，不要 Markdown。结构如下：
{
  "report_id": "输入给定 ID",
  "scores": {"reproducibility": 0, "coverage": 0, "evidence": 0, "redlines": 0, "limitations": 0, "clarity": 0},
  "total": 0,
  "summary": "100 字以内总评",
  "strengths": [{"evidence": "", "comment": "具体优点"}],
  "issues": [{"severity": "high|medium|low", "evidence": "", "comment": "具体问题", "recommendation": "可执行修改建议"}],
  "unverified": ["仅凭报告无法核实的事项"]
}
"""

SCORE_LIMITS = {
    "reproducibility": 25,
    "coverage": 20,
    "evidence": 20,
    "redlines": 15,
    "limitations": 10,
    "clarity": 10,
}
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "report_id": {"type": "string"},
        "scores": {
            "type": "object",
            "properties": {name: {"type": "integer", "minimum": 0, "maximum": maximum} for name, maximum in SCORE_LIMITS.items()},
            "required": list(SCORE_LIMITS),
            "additionalProperties": False,
        },
        "total": {"type": "integer", "minimum": 0, "maximum": 100},
        "summary": {"type": "string", "minLength": 1, "maxLength": 100},
        "strengths": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {
                "type": "object",
                "properties": {"evidence": {"type": "string", "minLength": 2}, "comment": {"type": "string", "minLength": 2}},
                "required": ["evidence", "comment"],
                "additionalProperties": False,
            },
        },
        "issues": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["high", "medium", "low"]},
                    "evidence": {"type": "string", "minLength": 2},
                    "comment": {"type": "string", "minLength": 2},
                    "recommendation": {"type": "string", "minLength": 2},
                },
                "required": ["severity", "evidence", "comment", "recommendation"],
                "additionalProperties": False,
            },
        },
        "unverified": {"type": "array", "minItems": 2, "items": {"type": "string", "minLength": 2}},
    },
    "required": ["report_id", "scores", "total", "summary", "strengths", "issues", "unverified"],
    "additionalProperties": False,
}

TARGETS = [
    {
        "id": "ours",
        "path": ROOT / "docs" / "测试工具使用报告.md",
        "source": "hahaaa520/open-source-course-homework-hh/docs/测试工具使用报告.md",
    },
    {
        "id": "peer",
        "path": OUT / "inputs" / "peer-test-report.md",
        "source": "Mireya-mm/talent-dispatch-1105/测试工具使用报告.md@0facb4cd35bbdb4932cacda15cd9c5aa71517064",
    },
]


def review(model: str, target: dict[str, object]) -> None:
    """调用本地聊天接口；网络失败或未完成响应直接抛错，不写成功结论。"""

    report_path = target["path"]
    assert isinstance(report_path, Path)
    report = report_path.read_text(encoding="utf-8")
    report_id = str(target["id"])
    user_prompt = f"report_id: {report_id}\n来源：{target['source']}\n\n--- 待评审报告开始 ---\n{report}\n--- 待评审报告结束 ---"
    (OUT / f"{report_id}-prompt.txt").write_text(f"【系统评审规则】\n{RUBRIC}\n【用户输入】\n{user_prompt}", encoding="utf-8")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": RUBRIC},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "format": OUTPUT_SCHEMA,
        "options": {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 1600},
    }
    request = Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=900) as response:
        raw = json.loads(response.read().decode("utf-8"))
    if not raw.get("done"):
        raise RuntimeError(f"{report_id} 模型响应未完成：{raw}")
    envelope = {
        "target": target["source"],
        "input_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
        "request": payload,
        "response": raw,
    }
    (OUT / f"{report_id}-ollama-raw.json").write_text(json.dumps(envelope, ensure_ascii=False, indent=2), encoding="utf-8")
    parsed = json.loads(raw["message"]["content"])
    (OUT / f"{report_id}-review.json").write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"report": report_id, "model": model, "total": parsed.get("total"), "eval_count": raw.get("eval_count")}, ensure_ascii=False), flush=True)


def main() -> None:
    """解析模型名称并依次评审，避免本地小模型并发导致资源争用。"""

    parser = argparse.ArgumentParser(description="Ollama 双报告同标准评审")
    parser.add_argument("--model", default="qwen3:4b-instruct-2507")
    args = parser.parse_args()
    for target in TARGETS:
        review(args.model, target)


if __name__ == "__main__":
    main()
