"""从已通过校验的模型 JSON 生成 Markdown 汇总；校验失败时拒绝生成正式报告。"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
DIMENSIONS = [
    ("reproducibility", "可复现性", 25),
    ("coverage", "测试设计", 20),
    ("evidence", "结果证据", 20),
    ("redlines", "安全与负向测试", 15),
    ("limitations", "限制与诚实边界", 10),
    ("clarity", "文档清晰度", 10),
]
NAMES = {"ours": "华心怡：风电巡检与运维协同", "peer": "闵敏：派遣岗位需求与到岗交接核对助手"}


def load(name: str) -> dict:
    """读取 UTF-8 JSON，文件缺失或格式错误直接失败。"""
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def cell(value: object) -> str:
    """转义 Markdown 表格中的竖线与换行，不改变 JSON 原始文件。"""
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_details(report_id: str, review: dict) -> str:
    """把一份结构化模型评审渲染为可阅读的优点、问题和未核实项。"""
    lines = [f"### {NAMES[report_id]}", "", f"**模型总评：**{review['summary']}", "", "**具体优点：**"]
    for item in review["strengths"]:
        lines.append(f"- “{item['evidence']}”——{item['comment']}")
    lines.extend(["", "**具体问题与修改建议：**", "", "| 严重度 | 报告原文 | 问题 | 建议 |", "| --- | --- | --- | --- |"])
    for item in review["issues"]:
        lines.append(f"| {item['severity']} | {cell(item['evidence'])} | {cell(item['comment'])} | {cell(item['recommendation'])} |")
    lines.extend(["", "**仅凭报告无法核实：**"])
    lines.extend(f"- {item}" for item in review["unverified"])
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    """校验通过后生成 README，并写清模型、评分、来源、复现和边界。"""
    validation = load("validation.json")
    if not validation.get("all_valid"):
        raise RuntimeError("独立校验未全部通过，拒绝生成正式评审报告")
    env = load("environment.json")
    provenance = load("provenance.json")
    reviews = {report_id: load(f"{report_id}-review.json") for report_id in ("ours", "peer")}

    lines = [
        "# Ollama 本地 AI 双报告评审报告",
        "",
        "评审日期：2026-12-05。对象是两份同名《测试工具使用报告》。**这是 AI 对报告文本的评审，不是教师评分，也不是对双方代码的真实复测。**",
        "",
        "## 1. 实际执行环境",
        "",
        "| 项目 | 实际配置 |",
        "| --- | --- |",
        f"| 系统与架构 | {env['platform']}，{env['native_machine']} |",
        f"| Ollama | {env['ollama_version']}，Windows ARM64 官方便携包 |",
        f"| 正式模型 | `{env['model']}`，Qwen3-4B-Instruct-2507，Q4_K_M GGUF |",
        "| 调用方式 | 本机 `/api/chat`，llama.cpp CPU 推理；报告未发送给云端模型 |",
        "| 采样参数 | `temperature=0`、`seed=42`、`num_ctx=8192`、`num_predict=1600` |",
        "| 输出控制 | JSON Schema 约束字段、条数、枚举与分值范围 |",
        "",
        f"Ollama ZIP 的官方 SHA-256 为 `{provenance['ollama']['sha256']}`，下载后校验一致，ZIP CRC 检查通过。正式模型 GGUF 的 SHA-256 为 `{provenance['model']['sha256']}`，与 ModelScope 仓库元数据一致，并经独立流式读取复核。详细来源见 [`provenance.json`](provenance.json)。",
        "",
        "## 2. 输入与统一标准",
        "",
        "双方输入来源、固定提交和文件哈希见 [`inputs/README.md`](inputs/README.md)。两份报告使用同一基础提示词和六项标准：可复现性 25、测试设计 20、结果证据 20、安全与负向测试 15、限制与诚实边界 10、文档清晰度 10，总分 100。",
        "",
        "评分锚点特别约束：缺少依赖安装或初始化时，可复现性不得超过 20；只有汇总数字而没有原始日志路径或原文摘录时，结果证据不得超过 12。引文必须是报告原文的连续子串，不得复制评分标准或使用占位符。",
        "",
        "## 3. 最终 AI 评分",
        "",
        "六个分项及文字意见来自本地模型。为避免小模型算术错误，最终 `total` 不由模型生成，而由 `repair_review.py` 对六项模型分数求和，再由 `validate_reviews.py` 独立复算；原始响应的 `derived` 字段明确记录这一派生过程。",
        "",
        "| 维度 | 满分 | 华心怡报告 | 闵敏报告 |",
        "| --- | ---: | ---: | ---: |",
    ]
    for key, label, maximum in DIMENSIONS:
        lines.append(f"| {label} | {maximum} | {reviews['ours']['scores'][key]} | {reviews['peer']['scores'][key]} |")
    lines.append(f"| **合计（独立求和）** | **100** | **{reviews['ours']['total']}** | **{reviews['peer']['total']}** |")
    difference = reviews["ours"]["total"] - reviews["peer"]["total"]
    lines.extend(["", f"本次模型评分差值为 **{difference:+d} 分**（华心怡报告减闵敏报告）。这个差值只描述本次固定文本、固定标准和固定模型下的文档评审结果，不代表课程排名。", ""])
    lines.extend(["## 4. 模型具体意见", "", render_details("ours", reviews["ours"]), render_details("peer", reviews["peer"])])
    lines.extend([
        "## 5. 独立质量校验",
        "",
        "`validate_reviews.py` 不修改模型文字或分项，另行检查：",
        "",
        "- 原始请求和响应中的模型是否与环境记录一致，响应是否完整结束；",
        "- 原始响应中的输入 SHA-256 是否等于当前报告文件哈希；",
        "- `review.json` 是否与原始 Ollama 响应及独立求和记录一致；",
        "- 六个分值是否在上限内，`total` 是否等于独立复算的六项算术和；",
        "- 固定报告的评分锚点是否满足：我方可复现性不超过 20，对方结果证据不超过 12；",
        "- 优点与问题是否各为 2～4 条，严重级别与总评长度是否合规；",
        "- 每条 `evidence` 是否是报告原文的精确连续子串，是否至少列出两项未核实事项。",
        "",
        f"最终校验结果：**全部通过（all_valid={str(validation['all_valid']).lower()}）**。机器可读结果见 [`validation.json`](validation.json)。",
        "",
        "除自动校验外，还逐份复核了安装初始化、原始日志、合成数据边界及引文与评论的对应关系，记录见 [`fact-check.md`](fact-check.md)。",
        "",
        "## 6. 未采用结果与修复记录",
        "",
        "前三轮小模型试运行出现占位引文、算术错误或把已有内容误写为“未提及”等问题，均不采用。第 4 轮保留正式 4B 首次输出和两次长修复超时；第 5 轮记录紧凑字符上限造成的截断，包括对方取消后迟到写入的失败结果；第 6 轮记录原文枚举已生效但模型总分仍错误、部分引文与评论不对应的问题。完整证据见 [`attempts/`](attempts/)。",
        "",
        "最终流程由同一模型根据明确错误重新生成，不手工改分或拼接引文。`evidence` 只能从当前报告的原文候选枚举中选择；评论不得截断；模型不输出总分，由独立程序求和。修复原因、前序响应哈希和派生方法均记录在最终原始响应中。",
        "",
        "## 7. 复现方法",
        "",
        "1. 安装或解压 Ollama 0.40.21，并启动 `ollama serve`。",
        "2. 从 `provenance.json` 中的 ModelScope 地址下载正式 GGUF，核对大小与 SHA-256，将文件放到本目录。",
        "3. 在本目录执行 `ollama create qwen3:4b-instruct-2507 -f Modelfile`。",
        "4. 从仓库根目录执行 `python docs/ai-review/run_review.py` 生成首次输出。",
        "5. 按 [`attempts/README.md`](attempts/README.md) 归档未采用结果，并使用 `repair_review.py` 修复明确错误；不得直接改写分项、评论或引文。",
        "6. 执行 `python docs/ai-review/validate_reviews.py`；只有显示 `all_valid: true` 才能复现本报告的通过状态。",
        "7. 如需重新渲染汇总，执行 `python docs/ai-review/render_report.py`。",
        "",
        "GGUF 文件被本目录 `.gitignore` 排除，不会提交数 GB 的模型。Ollama 服务也应在复现结束后停止。",
        "",
        "## 8. 证据文件",
        "",
        "| 文件 | 内容 |",
        "| --- | --- |",
        "| `ours-prompt.txt`、`peer-prompt.txt` | 双方完整评审提示词 |",
        "| `ours-ollama-raw.json`、`peer-ollama-raw.json` | 完整请求、输入哈希、原始返回与独立求和记录 |",
        "| `ours-review.json`、`peer-review.json` | 模型分项与文字结论，以及明确标记的派生总分 |",
        "| `environment.json`、`ollama-show.json` | 实际环境与模型元数据 |",
        "| `collect_metadata.py` | 本机版本、模型元数据与 GGUF 完整性采集脚本 |",
        "| `repair_review.py` | 原文候选约束、同模型修复与独立求和流程 |",
        "| `ollama-verification.json`、`model-verification.json` | 软件包与模型的完整性校验 |",
        "| `validation.json` | 独立自动校验结果 |",
        "| `attempts/` | 不采用的输出、首次正式结果与失败原因 |",
        "",
        "## 9. 验证边界",
        "",
        "本任务只让本地 AI 阅读并评审两份报告，没有执行双方 pytest、脚本、HTTP 请求或浏览器测试，也没有核查报告之外的代码。报告中的“通过”“断言数”和运行编号仍属于原作者陈述；本评审不证明其真实性，不构成教师评分、生产验收或真实业务结论。",
        "",
    ])
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"已生成 {OUT / 'README.md'}")


if __name__ == "__main__":
    main()
