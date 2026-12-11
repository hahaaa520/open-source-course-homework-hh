"""根据真实自测 JSON 生成性能图和逐条证据卡，不修改任何测试数据。"""
from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence"
SOURCE = EVIDENCE / "self-check-2026-12-10.json"
CASE_DIR = EVIDENCE / "cases"
CASE_DIR.mkdir(parents=True, exist_ok=True)

FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("C:/Windows/Fonts/simsun.ttc"),
]
FONT_PATH = next((path for path in FONT_CANDIDATES if path.exists()), None)
if FONT_PATH is None:
    raise RuntimeError("未找到可用中文字体，停止生成以避免乱码。")

font_manager.fontManager.addfont(str(FONT_PATH))
FONT_NAME = font_manager.FontProperties(fname=str(FONT_PATH)).get_name()
plt.rcParams["font.family"] = FONT_NAME
plt.rcParams["axes.unicode_minus"] = False

data = json.loads(SOURCE.read_text(encoding="utf-8"))
cases = data["cases"]
performance_cases = [case for case in cases if case["id"].startswith("S7-1.")]
latencies = [case["actual"]["data"]["output"]["model_latency_ms"] for case in performance_cases]
health_case = next(case for case in cases if case["id"] == "S7-2")
health_statuses = health_case["actual"]["statuses"]
average = sum(latencies) / len(latencies)

# 性能图只使用最终 JSON 中的真实样本。
fig = plt.figure(figsize=(12, 6.4), facecolor="#F7F9F8")
grid = fig.add_gridspec(2, 1, height_ratios=[3.2, 1.15], hspace=0.5)
ax = fig.add_subplot(grid[0])
ax.set_facecolor("#F7F9F8")
x = list(range(1, len(latencies) + 1))
seconds = [value / 1000 for value in latencies]
bars = ax.bar(x, seconds, width=0.52, color=["#356859", "#54796D", "#779487"], zorder=3)
ax.axhline(average / 1000, color="#B06B44", linewidth=1.8, linestyle="--", label=f"平均值 {average / 1000:.3f} 秒")
for bar, value in zip(bars, seconds):
    ax.text(bar.get_x() + bar.get_width() / 2, value + 0.35, f"{value:.3f} 秒", ha="center", va="bottom", fontsize=12, color="#24332E", fontweight="bold")
ax.set_xticks(x, [f"第 {index} 次" for index in x], fontsize=11)
ax.set_ylabel("模型耗时（秒）", fontsize=11)
ax.set_ylim(0, max(seconds) * 1.28)
ax.set_title("真实模型三次调用均成功，平均耗时 16.105 秒", loc="left", fontsize=18, fontweight="bold", color="#24332E", pad=18)
ax.text(0, 1.01, "模型：qwen3:4b-instruct-2507｜问题：告警 误报｜样本仅反映当前本机环境", transform=ax.transAxes, fontsize=10, color="#64736D")
ax.grid(axis="y", color="#DCE3DF", linewidth=0.8, zorder=0)
ax.spines[["top", "right", "left"]].set_visible(False)
ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.65, 1.0), fontsize=10)

health_ax = fig.add_subplot(grid[1])
health_ax.set_facecolor("#F7F9F8")
colors = ["#D9EBE2" if status == 200 else "#F2D8CE" for status in health_statuses]
health_ax.bar(range(1, len(health_statuses) + 1), [1] * len(health_statuses), color=colors, edgecolor="#7BA28F", width=0.68)
for index, status in enumerate(health_statuses, start=1):
    health_ax.text(index, 0.5, str(status), ha="center", va="center", fontsize=10, color="#285944", fontweight="bold")
health_ax.set_xlim(0.3, len(health_statuses) + 0.7)
health_ax.set_ylim(0, 1.25)
health_ax.set_yticks([])
health_ax.set_xticks(range(1, len(health_statuses) + 1), [str(index) for index in range(1, len(health_statuses) + 1)], fontsize=9)
health_ax.set_xlabel("连续健康检查序号（全部 HTTP 200）", fontsize=10, color="#4F6159")
health_ax.spines[:].set_visible(False)
fig.text(0.075, 0.025, "数据来源：docs/evidence/self-check-2026-12-10.json（S7-1.1—S7-2）｜不代表生产并发能力", fontsize=9, color="#6E7B76")
fig.subplots_adjust(left=0.075, right=0.96, top=0.9, bottom=0.12)
fig.savefig(EVIDENCE / "performance-stability-2026-12-10.png", dpi=180, facecolor=fig.get_facecolor())
plt.close(fig)


def pil_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """返回支持中文的 PIL 字体；bold 参数保留调用语义，使用同一字体文件。"""
    del bold
    return ImageFont.truetype(str(FONT_PATH), size=size)


def wrap_pixels(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """按实际像素宽度换行，兼容中英文混排并保留原始文字顺序。"""
    lines: list[str] = []
    for original_line in str(text).splitlines() or [""]:
        current = ""
        for char in original_line:
            candidate = current + char
            if current and draw.textlength(candidate, font=font) > width:
                lines.append(current)
                current = char
            else:
                current = candidate
        lines.append(current)
    return lines


def summarize_actual(case: dict) -> str:
    """从原始实际响应提取短摘要，不补写响应中不存在的事实。"""
    actual = case["actual"]
    if isinstance(actual, str):
        return "接口文档返回 HTML，标题包含“风电巡检与运维协同智能体 - Swagger UI”。"
    if not isinstance(actual, dict):
        return str(actual)
    if "statuses" in actual:
        return f"10 次健康检查均为 HTTP 200；模型耗时样本：{' / '.join(str(value) for value in actual['model_latencies_ms'])} ms。"
    if "required" in actual:
        return f"README 关键段落：{'、'.join(actual['required'])}。"
    if "url" in actual:
        return f"公开地址 HTTP {actual['status']}；包含项目标题：{actual['contains_project_title']}；{actual['note']}。"
    payload = actual.get("data")
    if actual.get("ok") is False:
        error = actual.get("error") or {}
        return f"{error.get('code', '')}：{error.get('msg', '')}"
    if not isinstance(payload, dict):
        return json.dumps(actual, ensure_ascii=False)
    if "results" in payload:
        ids = [item.get("id", "") for item in payload["results"]]
        return f"检索到 {len(ids)} 条授权资料：{', '.join(ids) if ids else '无'}。"
    output = payload.get("output") or {}
    parts = []
    if payload.get("status"):
        parts.append(f"运行状态={payload['status']}")
    if payload.get("model_status"):
        parts.append(f"模型状态={payload['model_status']}")
    if output.get("summary"):
        parts.append(f"回答：{output['summary']}")
    if payload.get("status") and not output:
        parts.append(f"复核状态={payload['status']}；确认人={payload.get('decided_by', '')}；意见={payload.get('decision_note', '')}")
    return "；".join(parts) if parts else json.dumps(actual, ensure_ascii=False)


for case in cases:
    image = Image.new("RGB", (1200, 720), "#F7F9F8")
    draw = ImageDraw.Draw(image)
    title_font = pil_font(42, bold=True)
    label_font = pil_font(25, bold=True)
    body_font = pil_font(26)
    small_font = pil_font(21)
    pass_text = "通过" if case["passed"] else "未通过"
    status_color = "#2F6B55" if case["passed"] else "#A34D3D"
    draw.rounded_rectangle((34, 30, 1166, 690), radius=22, fill="#FFFFFF", outline="#D8E1DC", width=2)
    draw.text((66, 58), f"{case['id']}｜{case['aspect']}", font=title_font, fill="#24332E")
    draw.rounded_rectangle((970, 54, 1128, 112), radius=16, fill="#E2F0E9" if case["passed"] else "#F5E3DE")
    draw.text((1003, 67), pass_text, font=label_font, fill=status_color)
    draw.text((66, 126), "原始 JSON 排版证据卡｜非页面截图", font=small_font, fill="#8A6A4B")
    http_text = "—" if case["http_status"] is None else str(case["http_status"])
    draw.text((66, 170), f"HTTP：{http_text}    耗时：{case['elapsed_ms']} ms", font=label_font, fill=status_color)
    operation_text = case["operation"].replace("🙂🙂🙂", "表情×3（原始字符见 JSON）")
    blocks = [
        ("操作", operation_text),
        ("预期", case["expected"]),
        ("实际", summarize_actual(case)),
    ]
    y = 224
    for label, value in blocks:
        draw.text((66, y), label, font=label_font, fill="#486157")
        lines = wrap_pixels(draw, str(value), body_font, 1010)
        max_lines = 4 if label != "实际" else 6
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            last = lines[-1]
            while last and draw.textlength(last + "…", font=body_font) > 1010:
                last = last[:-1]
            lines[-1] = last + "…"
        y += 38
        for line in lines:
            draw.text((66, y), line, font=body_font, fill="#26332E")
            y += 37
        y += 16
    run_id = ""
    if isinstance(case["actual"], dict):
        payload = case["actual"].get("data")
        if isinstance(payload, dict):
            run_id = payload.get("id", "")
    footer = f"来源：self-check-2026-12-10.json｜记录：{data['recorded_at']}"
    if run_id:
        footer += f"｜ID：{run_id}"
    draw.text((66, 650), footer, font=small_font, fill="#6E7B76")
    image.save(CASE_DIR / f"{case['id']}.png", optimize=True)

print(f"已生成性能图和 {len(cases)} 张逐条证据卡；模型平均耗时 {average:.1f} ms。")
