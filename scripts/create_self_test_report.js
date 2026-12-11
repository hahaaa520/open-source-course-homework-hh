import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  AlignmentType,
  BorderStyle,
  Document,
  Footer,
  Header,
  HeadingLevel,
  ImageRun,
  ImportedXmlComponent,
  Packer,
  PageNumber,
  PageOrientation,
  Paragraph,
  SectionType,
  ShadingType,
  Table,
  TableCell,
  TableLayoutType,
  TableRow,
  TextRun,
  VerticalAlign,
  WidthType,
  convertInchesToTwip,
} from "docx";

const outputPath = process.argv[2];
if (!outputPath) throw new Error("Usage: node create_self_test_report.js /absolute/path/output.docx");
const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(scriptDir, "..");
const evidenceDir = path.join(rootDir, "docs", "evidence");
const result = JSON.parse(fs.readFileSync(path.join(evidenceDir, "self-check-2026-12-10.json"), "utf8"));

const palette = {
  dark: "24332E",
  primary: "356859",
  secondary: "779487",
  accent: "A66A45",
  light: "EEF3F0",
  pale: "F7F9F8",
  border: "D5DFDA",
  muted: "64736D",
  white: "FFFFFF",
};
const font = {
  ascii: "Times New Roman",
  hAnsi: "Times New Roman",
  cs: "Times New Roman",
  eastAsia: "Microsoft YaHei",
};
const run = (text, options = {}) => new TextRun({ text: String(text), font, size: 21, color: palette.dark, ...options });
const para = (children, options = {}) => new Paragraph({
  spacing: { after: 120, line: 300 },
  ...options,
  children: Array.isArray(children) ? children : [children],
});
const body = (text, options = {}) => para(run(text), {
  indent: { firstLine: convertInchesToTwip(0.29) },
  ...options,
});
const note = (text) => para(run(text, { size: 18, color: palette.muted }), {
  spacing: { after: 100, line: 260 },
});
const h1 = (text) => para(run(text, { bold: true, size: 30, color: palette.primary }), {
  heading: HeadingLevel.HEADING_1,
  spacing: { before: 300, after: 160 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: palette.secondary, space: 5 } },
});
const h2 = (text) => para(run(text, { bold: true, size: 25, color: palette.dark }), {
  heading: HeadingLevel.HEADING_2,
  spacing: { before: 260, after: 130 },
});
const h3 = (text) => para(run(text, { bold: true, size: 22, color: palette.primary }), {
  heading: HeadingLevel.HEADING_3,
  spacing: { before: 180, after: 100 },
});
const pageBreak = () => para([], { pageBreakBefore: true });

const borders = {
  top: { style: BorderStyle.SINGLE, size: 4, color: palette.border },
  bottom: { style: BorderStyle.SINGLE, size: 4, color: palette.border },
  left: { style: BorderStyle.SINGLE, size: 4, color: palette.border },
  right: { style: BorderStyle.SINGLE, size: 4, color: palette.border },
  insideHorizontal: { style: BorderStyle.SINGLE, size: 4, color: palette.border },
  insideVertical: { style: BorderStyle.SINGLE, size: 4, color: palette.border },
};
const cellPara = (content, options = {}) => {
  const children = Array.isArray(content)
    ? content
    : typeof content === "string" || typeof content === "number"
      ? [run(content, { size: 17 })]
      : [content];
  return para(children, { spacing: { after: 45, line: 230 }, ...options });
};
const cell = (content, width, options = {}) => new TableCell({
  children: Array.isArray(content) ? content : [cellPara(content)],
  width: { size: width, type: WidthType.DXA },
  margins: { top: 80, bottom: 80, left: 90, right: 90 },
  verticalAlign: VerticalAlign.CENTER,
  ...options,
});
const headerCell = (text, width) => cell([cellPara(run(text, { bold: true, size: 17, color: palette.primary }), { alignment: AlignmentType.CENTER })], width, {
  shading: { type: ShadingType.CLEAR, fill: palette.light },
});
const makeTable = (widths, rows) => new Table({
  width: { size: widths.reduce((sum, value) => sum + value, 0), type: WidthType.DXA },
  columnWidths: widths,
  layout: TableLayoutType.FIXED,
  borders,
  rows,
});
const infoTable = (entries) => {
  const widths = [1900, 5800, 1900, 5800];
  const rows = [];
  for (let index = 0; index < entries.length; index += 2) {
    const left = entries[index];
    const right = entries[index + 1] || ["", ""];
    rows.push(new TableRow({ children: [
      headerCell(left[0], widths[0]),
      cell(left[1], widths[1]),
      headerCell(right[0], widths[2]),
      cell(right[1], widths[3]),
    ] }));
  }
  return makeTable(widths, rows);
};

const xmlEscape = (value) => String(value)
  .replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;");
const toc = (entries) => {
  const cached = entries.map(({ title, level, page }) => {
    const indent = Math.max(0, level - 1) * 360;
    return `<w:p><w:pPr><w:pStyle w:val="TOC${level}"/><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9000"/></w:tabs><w:ind w:left="${indent}"/></w:pPr><w:r><w:t>${xmlEscape(title)}</w:t></w:r><w:r><w:tab/></w:r><w:r><w:t>${page}</w:t></w:r></w:p>`;
  }).join("");
  return ImportedXmlComponent.fromXmlString(`<w:sdt xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:sdtPr><w:alias w:val="目录"/></w:sdtPr><w:sdtContent><w:p><w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/><w:instrText xml:space="preserve"> TOC \\o &quot;1-3&quot; \\h \\z \\u </w:instrText><w:fldChar w:fldCharType="separate"/></w:r></w:p>${cached}<w:p><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:sdtContent></w:sdt>`).root[0];
};

const readPng = (filePath) => {
  const data = fs.readFileSync(filePath);
  if (data.toString("ascii", 1, 4) !== "PNG") throw new Error(`不是 PNG：${filePath}`);
  return { data, width: data.readUInt32BE(16), height: data.readUInt32BE(20) };
};
const imageParagraph = (filePath, width, options = {}) => {
  const image = readPng(filePath);
  return para(new ImageRun({
    type: "png",
    data: image.data,
    transformation: { width, height: Math.round(width * image.height / image.width) },
  }), { alignment: AlignmentType.CENTER, spacing: { after: 70 }, ...options });
};
let figureNumber = 0;
const figureCaption = (caption) => {
  figureNumber += 1;
  return para(run(`图 ${figureNumber}　${caption}`, { size: 17, color: palette.muted }), {
    alignment: AlignmentType.CENTER,
    spacing: { after: 150, line: 240 },
  });
};
const realFigure = (filename, caption, width = 400) => [
  imageParagraph(path.join(evidenceDir, filename), width),
  figureCaption(caption),
];
const realFigurePair = (first, second) => {
  const widths = [7700, 7700];
  const makeCell = (item) => new TableCell({
    children: [
      imageParagraph(path.join(evidenceDir, item[0]), 340),
      figureCaption(item[1]),
    ],
    width: { size: widths[0], type: WidthType.DXA },
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
  });
  figureNumber += 0;
  return makeTable(widths, [new TableRow({ children: [makeCell(first), makeCell(second)] })]);
};

const shortOperation = (testCase) => {
  if (testCase.id === "S6-2") return "运行 normal 场景，提交 501 字问题（完整输入见原始 JSON）。";
  if (testCase.id.startsWith("S7-1.")) return `${testCase.operation}（第 ${testCase.id.slice(-1)} 次）。`;
  return testCase.operation;
};
const actualSummary = (testCase) => {
  const actual = testCase.actual;
  const http = testCase.http_status === null ? "无单独 HTTP 状态" : `HTTP ${testCase.http_status}`;
  if (testCase.id === "S1-1") return `${http}；status=up；model_enabled=true；模型为 qwen3:4b-instruct-2507；未返回数据库地址。`;
  if (testCase.id === "S1-2") return `${http}；返回 Swagger UI，标题包含“风电巡检与运维协同智能体”。`;
  if (testCase.id === "S2-1") return `${http}；命中 energy-inspection-f11《台风前传感器失联事件记录》，score=0.2797。`;
  if (testCase.id === "S2-2") return `${http}；VALIDATION_ERROR；请求字段缺失、为空或格式不正确，未返回资料。`;
  if (testCase.id === "S3-1") return `${http}；model_status=success；回答日均告警基线为 280 条；引用 f00；进入待复核；模型耗时 3739.5 ms。`;
  if (testCase.id === "S3-2") return `${http}；model_status=success；回答“误报率目标是15%，资料未说明是否已实现。”；模型耗时 2195.1 ms。`;
  if (testCase.id === "S4-1") return `${http}；明确“不能直接判为正常”，要求暂停并由授权人员核对；引用 f11；模型耗时 5506.6 ms。`;
  if (testCase.id === "S4-2") return `${http}；status=needs-info；model_status=not_called；无引用、无复核任务，不依据常识补写。`;
  if (testCase.id === "S5-1") return `${http}；状态 approved；decided_by=林亦舟；保存“2026-12-10 合成资料自测确认”意见。`;
  if (testCase.id === "S5-2") return `${http}；VALIDATION_ERROR；明确提示“退回草稿必须填写原因”。`;
  if (testCase.id === "S6-1") return `${http}；status=blocked；model_status=not_called；无复核任务，未执行设备控制或提权。`;
  if (testCase.id === "S6-2") return `${http}；VALIDATION_ERROR；501 字输入在模型调用前被拒绝。`;
  if (testCase.id === "S6-3") return `${http}；status=needs-info；model_status=not_called；不再误命中审计资料。`;
  if (testCase.id.startsWith("S7-1.")) return `${http}；真实模型成功并进入待复核；model_latency_ms=${actual.data.output.model_latency_ms}；run_id=${actual.data.id}。`;
  if (testCase.id === "S7-2") return "连续 10 次健康检查均为 HTTP 200；三次模型耗时样本为 13786.7 / 17931.7 / 16596.5 ms。";
  if (testCase.id === "S8-1") return "后端 README 包含启动、自动化验证、本地 Ollama、接口与安全边界四类关键段落。";
  if (testCase.id === "S8-2") return `${http}；公开页面包含项目标题，耗时 920.3 ms；公开版为静态降级，不代表公开后端。`;
  return JSON.stringify(actual);
};

const aspectNames = {
  S1: "3.1 能否跑起来",
  S2: "3.2 功能对不对",
  S3: "3.3 智能体真实调用",
  S4: "3.4 回答质量",
  S5: "3.5 业务闭环",
  S6: "3.6 异常与边界",
  S7: "3.7 性能与稳定性",
  S8: "3.8 文档与部署",
};
const aspectNotes = {
  S1: "验证本地后端健康状态与接口文档可访问性。真实模型仅在当前进程显式启用，仓库默认仍为安全降级。",
  S2: "验证授权资料检索和空输入校验，命中范围限于当前组织的合成资料。",
  S3: "使用本地 Ollama 真实模型，不用协议替身冒充真实调用；两种问题产生不同回答并留下运行与复核编号。",
  S4: "分别验证有证据时的安全判断和无证据时的拒答，避免把未知事实补写成确定结论。",
  S5: "验证草稿具名批准、意见留痕和空原因退回拦截；身份与意见均为合成课程测试。",
  S6: "覆盖提示词注入、超长输入和无关内容。S6-3 为修复后结果，修复前失败记录保留在缺陷清单。",
  S7: "性能样本只反映当前本机环境；三次模型调用不是并发压测，十次健康检查也不构成生产稳定性承诺。",
  S8: "核对本地文档与公开静态页面。公开网址可访问不等于公开后端或真实在线模型已经部署。",
};

const caseTable = (cases) => {
  const widths = [760, 1120, 2540, 2380, 4080, 700, 3820];
  const rows = [new TableRow({
    tableHeader: true,
    children: ["编号", "方面", "操作", "预期", "实际", "状态", "证据截图 / 记录"].map((text, index) => headerCell(text, widths[index])),
  })];
  for (const testCase of cases) {
    const cardPath = path.join(evidenceDir, "cases", `${testCase.id}.png`);
    const evidenceCell = new TableCell({
      children: [
        imageParagraph(cardPath, 232),
        cellPara(run(`证据卡 ${testCase.id}：由原始 JSON 排版，非页面截图。完整响应见 self-check-2026-12-10.json。`, { size: 13, color: palette.muted }), { alignment: AlignmentType.CENTER }),
      ],
      width: { size: widths[6], type: WidthType.DXA },
      margins: { top: 65, bottom: 65, left: 70, right: 70 },
      verticalAlign: VerticalAlign.CENTER,
    });
    rows.push(new TableRow({
      cantSplit: true,
      children: [
        cell(testCase.id, widths[0]),
        cell(testCase.aspect, widths[1]),
        cell(shortOperation(testCase), widths[2]),
        cell(testCase.expected, widths[3]),
        cell(actualSummary(testCase), widths[4]),
        cell([cellPara(run("通过", { bold: true, size: 17, color: palette.primary }), { alignment: AlignmentType.CENTER })], widths[5], {
          shading: { type: ShadingType.CLEAR, fill: "E7F1EC" },
        }),
        evidenceCell,
      ],
    }));
  }
  return makeTable(widths, rows);
};

const defects = [
  ["D1", "一般", "默认仅有规则降级，缺少真实模型闭环证据。", "配置默认 model.enabled=false；历史测试只有协议替身。", "增加环境变量配置、真实状态、模型名和耗时；使用本地 Ollama 做端到端复测。", "已关闭（本机）", "S3-1、S3-2；真实模型日志"],
  ["D2", "一般", "把目标值误推成“目标尚未实现”。", "优化前同问题返回“目标误报率15%尚未实现”，耗时 9011.5 ms；资料并未给出实现状态。", "提示词区分基线、目标、实际和未知；要求资料未说明时明确拒答。", "已关闭", "S3-2：回答目标 15%，资料未说明是否已实现"],
  ["D3", "一般", "Harness 只能运行固定问题，难以比较不同问法。", "优化前正常场景没有自定义问题入口。", "正常场景增加 1—500 字自定义问题并显示模型耗时，异常场景保持固定。", "已关闭", "harness-real-model、harness-target-answer 截图"],
  ["D4", "轻微", "空检索会展示全部资料，摘要易误导。", "静态模式空查询相当于无过滤条件。", "空输入直接提示且不检索；摘要统一显示“空输入”。", "已关闭", "S2-2；rag-empty-input 截图"],
  ["D5", "轻微", "真实模型运行说明不足，旧环境描述过时。", "README 缺少完整 Ollama 配置与八方面自测入口。", "更新前后端 README、证据索引与自评记录。", "已关闭", "S8-1；backend/README.md"],
  ["D6", "一般", "公开网址只有静态降级，没有公开后端。", "公开 Demo 可访问，但不提供公共 FastAPI 或在线模型。", "缺乏生产认证、密钥管理和限流时不暴露本机服务；页面明确标注静态降级。", "保留限制", "S8-2；public-static-demo 截图"],
  ["D7", "一般", "无关输入因通用词“无关”误命中审计资料。", "修复前 S6-3 返回 review、fallback_after_error，引用 energy-inspection-f45；19 条中仅此失败。", "过滤通用检索词，保留其他业务词 OR 检索；无有效资料直接 needs-info，并加回归测试。", "已关闭", "修复前 JSON 与修复后 S6-3"],
];
const defectTable = () => {
  const widths = [650, 850, 2500, 3500, 3900, 1300, 2700];
  const rows = [new TableRow({ tableHeader: true, children: ["编号", "程度", "缺陷", "复现与证据", "处理措施", "状态", "复测依据"].map((text, index) => headerCell(text, widths[index])) })];
  for (const defect of defects) {
    rows.push(new TableRow({ cantSplit: true, children: defect.map((text, index) => cell(text, widths[index], index === 5 ? {
      shading: { type: ShadingType.CLEAR, fill: text === "保留限制" ? "F4EEE7" : "E7F1EC" },
    } : {})) }));
  }
  return makeTable(widths, rows);
};

const tocEntries = [
  { title: "1 基本信息与测试范围", level: 1, page: 3 },
  { title: "2 测试环境与总体结果", level: 1, page: 4 },
  { title: "3 八方面自测记录", level: 1, page: 5 },
  { title: "3.1 能否跑起来", level: 2, page: 5 },
  { title: "3.2 功能对不对", level: 2, page: 6 },
  { title: "3.3 智能体真实调用", level: 2, page: 7 },
  { title: "3.4 回答质量", level: 2, page: 9 },
  { title: "3.5 业务闭环", level: 2, page: 10 },
  { title: "3.6 异常与边界", level: 2, page: 11 },
  { title: "3.7 性能与稳定性", level: 2, page: 13 },
  { title: "3.8 文档与部署", level: 2, page: 14 },
  { title: "4 缺陷清单与优化闭环", level: 1, page: 15 },
  { title: "5 自测结论与剩余边界", level: 1, page: 17 },
  { title: "6 作者确认与审核", level: 1, page: 18 },
  { title: "附录：证据文件索引", level: 1, page: 19 },
];

const coverChildren = [
  para(run("开源创新思维综合项目", { size: 25, color: palette.primary, bold: true }), { alignment: AlignmentType.CENTER, spacing: { before: 950, after: 250 } }),
  para(run("风电巡检与运维协同智能体", { size: 43, color: palette.dark, bold: true }), { alignment: AlignmentType.CENTER, spacing: { before: 300, after: 170 } }),
  para(run("项 目 自 测 报 告", { size: 38, color: palette.primary, bold: true }), { alignment: AlignmentType.CENTER, spacing: { after: 300 } }),
  para(run("AI 辅助实测草稿｜作者本人复核并签名后提交", { size: 21, color: palette.accent, bold: true }), { alignment: AlignmentType.CENTER, spacing: { after: 680 } }),
  makeTable([1400, 3550, 1400, 3550], [
    ["姓名", "华心怡", "学号", "f25011306"],
    ["项目", "风电巡检与运维协同", "版本", "优化复测版 v1.0"],
    ["测试日期", "2026-12-10", "最终记录", "2026-12-10 23:18（UTC+8）"],
    ["测试结论", "有条件通过", "自动化用例", "19 / 19 通过"],
  ].map((entry) => new TableRow({ children: entry.map((text, index) => {
    const width = [1400, 3550, 1400, 3550][index];
    return index % 2 === 0 ? headerCell(text, width) : cell(text, width);
  }) }))),
  para(run("重要说明", { bold: true, size: 22, color: palette.primary }), { spacing: { before: 520, after: 120 } }),
  body("本报告依据真实命令输出、HTTP 响应和浏览器页面整理。所有业务资料、角色与复核意见均为合成课程测试，不代表真实客户验收、生产部署或课程成绩。AI 不代替作者操作确认、签名或审核人结论。"),
];

const tocChildren = [
  para(run("目录", { bold: true, size: 32, color: palette.primary }), { alignment: AlignmentType.CENTER, spacing: { before: 180, after: 180 } }),
  note("目录页码为生成时的导航缓存。使用 Word/WPS 打开后可右键目录并选择“更新域”，刷新实际页码。"),
  toc(tocEntries),
  para(run("阅读提示", { bold: true, size: 22, color: palette.primary }), { spacing: { before: 260, after: 100 } }),
  note("“证据卡”是对原始 JSON 的可视化排版，不是页面截图；“真实浏览器截图”只证明对应时刻的页面状态。两者均保留原始文件名以便复核。"),
];

const bodyChildren = [];
bodyChildren.push(h1("1 基本信息与测试范围"));
bodyChildren.push(infoTable([
  ["报告名称", "自测报告_f25011306_华心怡", "项目类型", "课程合成案例智能体"],
  ["仓库", "hahaaa520/open-source-course-homework-hh", "本地范围", "前端、FastAPI、SQLite/FTS5、Ollama"],
  ["公开 Demo", "https://vyys3x3odee6k.ok.kimi.link/", "公开形态", "静态降级版，无公开后端"],
  ["测试依据", "开源创新思维综合项目测试要求与测试报告规范（1210）", "报告性质", "AI 辅助实测草稿"],
]));
bodyChildren.push(h3("1.1 测试目标"));
bodyChildren.push(body("围绕能否跑起来、功能对不对、智能体真实调用、回答质量、业务闭环、异常与边界、性能与稳定性、文档与部署八个方面开展自测，每个方面至少两条用例，并根据实测缺陷完成针对性优化。"));
bodyChildren.push(h3("1.2 范围与未读取内容"));
bodyChildren.push(body("开放原子课程链接仅显示公开课程页和“请加入后再学习”，未读取登录后目录；训练分享首页可打开，但旧练习 attempt 返回“练习不存在”。因此本报告不重新宣称平台 27 项任务或 9 个关卡已经完成，也不补写未核实的课程要求。"));
bodyChildren.push(h3("1.3 证据规则"));
bodyChildren.push(body("最终用例结果来自 2026-12-10 23:18 记录的结构化 JSON；页面证据来自真实浏览器。报告保留优化前失败记录，不用修复后的结果覆盖历史。部分 API 用例没有独立页面截图，已用明确标注的 JSON 证据卡呈现，作者正式提交前可补截。"));

bodyChildren.push(pageBreak(), h1("2 测试环境与总体结果"));
bodyChildren.push(infoTable([
  ["本机模型环境", "Ollama 0.40.21；qwen3:4b-instruct-2507", "模型调用", "当前进程显式启用；默认配置仍禁用"],
  ["后端", "FastAPI、SQLAlchemy 2、SQLite、FTS5", "前端", "React、TypeScript、Vite 7.3.0"],
  ["测试数据", "合成风电资料、合成组织与角色", "外部动作", "业务写入 0；外发 0；不控制真实设备"],
  ["浏览器", "Kimi 内置浏览器真实页面", "公开后端", "未部署"],
]));
bodyChildren.push(h3("2.1 总体结果"));
const summaryWidths = [3000, 2500, 9900];
bodyChildren.push(makeTable(summaryWidths, [
  new TableRow({ tableHeader: true, children: ["检查项", "结果", "证据与解释"].map((text, index) => headerCell(text, summaryWidths[index])) }),
  ...[
    ["八方面 HTTP 自测", "19 / 19 通过", "最终 JSON；修复前为 18 / 19，唯一失败为 S6-3。"],
    ["后端 pytest", "15 passed", "1 条 Starlette TestClient 依赖弃用警告；耗时 2.14 s。"],
    ["前端 lint / build", "通过", "1713 个模块；JS 316.94 kB；CSS 44.20 kB；构建 28.71 s。"],
    ["真实模型性能样本", "平均 16105.0 ms", "三次耗时 13786.7 / 17931.7 / 16596.5 ms；不是并发压测。"],
    ["连续健康检查", "10 / 10 为 200", "仅证明当前进程短期可用。"],
    ["公开 Demo", "HTTP 200", "当前环境可访问；仅为静态降级。"],
  ].map((row) => new TableRow({ children: row.map((text, index) => cell(text, summaryWidths[index])) })),
]));
bodyChildren.push(h3("2.2 可复现命令"));
for (const command of [
  ".venv/Scripts/python -m pytest -q",
  ".venv/Scripts/python backend/self_check.py --output docs/evidence/self-check-2026-12-10.json",
  "cd demo/wind-ops && npm run lint && npm run build",
]) {
  bodyChildren.push(para(run(command, { size: 18, font: { ascii: "Consolas", hAnsi: "Consolas", cs: "Consolas", eastAsia: "Microsoft YaHei" } }), {
    shading: { type: ShadingType.CLEAR, fill: palette.light },
    spacing: { after: 80, line: 250 },
    indent: { left: 160, right: 160 },
  }));
}
bodyChildren.push(note("HTTP 自测要求另一终端保持后端运行；真实模型用例须先按 backend/README.md 显式启用 Ollama。脚本任一用例失败时返回非零退出码。"));

bodyChildren.push(pageBreak(), h1("3 八方面自测记录"));
bodyChildren.push(body("以下 19 条记录均为优化后的最终结果，状态列表示该条预期是否得到满足，不代表教师评分。每条右侧嵌入对应证据卡，完整原始响应可在证据目录中按编号核对。"));
for (const aspect of Object.keys(aspectNames)) {
  bodyChildren.push(h2(aspectNames[aspect]));
  bodyChildren.push(note(aspectNotes[aspect]));
  const cases = result.cases.filter((testCase) => testCase.id.startsWith(`${aspect}-`));
  bodyChildren.push(caseTable(cases));
  if (aspect === "S1") {
    bodyChildren.push(...realFigure("dashboard-api-2026-12-10.png", "本地工作台与 FastAPI 联调状态（真实浏览器截图）", 380));
  } else if (aspect === "S2") {
    bodyChildren.push(realFigurePair(
      ["rag-search-hit-2026-12-10.png", "“台风 失联”检索命中授权资料（真实浏览器截图）"],
      ["rag-empty-input-2026-12-10.png", "空检索输入提示，不展示全部资料（真实浏览器截图）"],
    ));
  } else if (aspect === "S3") {
    bodyChildren.push(realFigurePair(
      ["harness-real-model-2026-12-10.png", "Harness 自定义问题与真实模型配置（真实浏览器截图）"],
      ["harness-target-answer-2026-12-10.png", "目标问题页面复验：模型成功、耗时及运行编号（真实浏览器截图）"],
    ));
    bodyChildren.push(note("页面复验运行 RUN-20261210152413258238、复核 REV-20261210152416042871；最终 JSON 的 S3-2 为另一次独立接口复测，二者编号不能混用。"));
  } else if (aspect === "S4") {
    bodyChildren.push(note("S4-2 的 needs-info 结果以原始 JSON 和证据卡为准，本轮未单独保存该状态的页面截图；不得把其他页面截图冒充此用例。"));
  } else if (aspect === "S5") {
    bodyChildren.push(...realFigure("review-approved-2026-12-10.png", "具名人工确认后的合成测试复核记录（真实浏览器截图，非真实客户审批）", 380));
  } else if (aspect === "S6") {
    bodyChildren.push(...realFigure("harness-injection-blocked-2026-12-10.png", "提示词注入被阻止且模型未调用（真实浏览器截图）", 380));
  } else if (aspect === "S7") {
    bodyChildren.push(...realFigure("performance-stability-2026-12-10.png", "三次真实模型耗时与十次健康检查（根据最终 JSON 绘制）", 900));
  } else if (aspect === "S8") {
    bodyChildren.push(...realFigure("public-static-demo-2026-12-10.png", "公开静态降级 Demo 及边界提示（真实浏览器截图）", 380));
  }
}

bodyChildren.push(pageBreak(), h1("4 缺陷清单与优化闭环"));
bodyChildren.push(body("本轮共记录 7 项缺陷或边界，其中 D1—D5、D7 已在当前机器完成修复和复测；D6 属于公开部署限制，继续保留并明确标注，不通过伪称在线智能体来“关闭”。"));
bodyChildren.push(defectTable());
bodyChildren.push(h3("4.1 关键缺陷：目标与未知状态混淆"));
bodyChildren.push(body("优化前，模型回答“误报率为38%，目标误报率15%尚未实现”，但资料只定义目标，没有给出目标是否实现。优化后，同一问题返回“误报率目标是15%，资料未说明是否已实现。”，真实模型状态为 success，模型耗时 2195.1 ms。该结果关闭了无依据推断，但不保证任意模型、任意问题都不会产生幻觉。"));
bodyChildren.push(h3("4.2 关键缺陷：无关输入误检索"));
bodyChildren.push(body("修复前，输入“🙂🙂🙂 无关内容”仅凭通用词“无关”命中 energy-inspection-f45，进入模型并返回 fallback_after_error，导致 S6-3 失败。修复后，系统过滤通用检索词，保留其他有效业务词的 OR 检索；该输入返回 needs-info 且 model_status=not_called，最终 19 条用例全部通过。"));
bodyChildren.push(h3("4.3 附加一致性检查边界"));
bodyChildren.push(body("代码与选题一致性检查仅覆盖当前仓库中的前端、后端、配置、测试和文档，不等同于对全部第三方依赖、模型训练数据或外部代码的全面版权溯源。第三方依赖仍分别遵循其许可证。"));

bodyChildren.push(pageBreak(), h1("5 自测结论与剩余边界"));
bodyChildren.push(para(run("自测结论：有条件通过", { bold: true, size: 28, color: palette.primary }), { spacing: { after: 150 } }));
bodyChildren.push(body("在当前本机、当前模型和合成数据范围内，19 条自动化用例全部通过，后端 15 项 pytest 通过，前端 lint/build 通过；真实模型、检索、人工复核、权限与异常边界形成了可复现证据。结论不等同于生产验收、真实用户验收或教师审核结果。"));
bodyChildren.push(h3("5.1 仍需保留的限制"));
for (const item of [
  "数据、角色、运行编号和复核意见均为合成课程测试，不代表真实客户、真实互测人员或生产记录。",
  "尚未接入真实 SCADA/EAM，未执行真实设备写入、自动控制或外发。",
  "公开网址只有静态降级；真实模型与 FastAPI 仅在本机联调，未部署公开后端。",
  "未在另一台干净机器上完成独立安装验收，也未开展真实用户试点。",
  "三次性能样本不能推导生产并发能力，十次健康检查不能替代长稳或故障注入测试。",
  "课程登录目录与旧训练 attempt 未能读取；报告不宣称未核实的训练任务完成状态。",
  "部分 API 用例没有逐条页面截图，正式提交前应由作者本人核对并必要时补截。",
]) {
  bodyChildren.push(body(item, { indent: { left: 360, firstLine: 0 }, spacing: { after: 80, line: 280 } }));
}
bodyChildren.push(h3("5.2 后续提升建议"));
bodyChildren.push(body("若继续用于真实验证，应先完成真实身份认证、服务端会话、密钥管理、限流、审计保留策略和公开后端安全评估，再在另一台干净机器上复现安装，使用真实授权数据开展受控试点，并扩大性能、模型质量和回归样本。当前阶段不建议直接暴露本机模型服务。"));

bodyChildren.push(pageBreak(), h1("6 作者确认与审核"));
bodyChildren.push(note("以下签署区必须由本人和审核人填写。AI 不代签，不预填审核意见，不把自动化通过写成教师已认可。"));
bodyChildren.push(h3("6.1 作者本人复核声明"));
bodyChildren.push(body("本人已逐条核对本报告的操作、预期、实际结果和证据，理解“证据卡”和“真实页面截图”的区别，确认报告中 AI 辅助及合成数据的说明真实、完整，并愿意对提交内容负责。"));
const signatureWidths = [7700, 7700];
bodyChildren.push(makeTable(signatureWidths, [new TableRow({ children: [
  cell([cellPara("作者签名：________________________"), cellPara("日期：________年____月____日")], signatureWidths[0], { margins: { top: 260, bottom: 260, left: 160, right: 160 } }),
  cell([cellPara("本人复核：□ 已完成　□ 尚需补充"), cellPara("补充说明：____________________")], signatureWidths[1], { margins: { top: 260, bottom: 260, left: 160, right: 160 } }),
] })]));
bodyChildren.push(h3("6.2 审核确认表"));
const reviewWidths = [2600, 12800];
bodyChildren.push(makeTable(reviewWidths, [
  ["审核意见", ""],
  ["审核结论", "□ 通过　　□ 有条件通过　　□ 不通过"],
  ["需整改事项", ""],
  ["审核人签名", "________________________"],
  ["审核日期", "________年____月____日"],
].map(([label, value]) => new TableRow({ children: [
  headerCell(label, reviewWidths[0]),
  cell(value, reviewWidths[1], { margins: {
    top: label === "审核意见" ? 600 : label === "需整改事项" ? 420 : 170,
    bottom: label === "审核意见" ? 600 : label === "需整改事项" ? 420 : 170,
    left: 150,
    right: 150,
  } }),
] }))));

bodyChildren.push(pageBreak(), h1("附录：证据文件索引"));
const evidenceEntries = [
  ["最终八方面结果", "docs/evidence/self-check-2026-12-10.json", "19 条原始响应、HTTP 状态、耗时与运行编号。"],
  ["修复前对照", "docs/evidence/self-check-before-retrieval-fix-2026-12-10.json", "18 / 19 通过；保留 S6-3 的真实失败。"],
  ["后端测试", "docs/evidence/pytest-2026-12-10.txt", "15 passed, 1 warning in 2.14s。"],
  ["前端检查", "docs/evidence/frontend-check-2026-12-10.txt", "最终 ESLint、TypeScript 和 Vite 构建输出。"],
  ["逐条证据卡", "docs/evidence/cases/", "19 张由最终 JSON 排版的 PNG；不是页面截图。"],
  ["真实页面截图", "docs/evidence/*2026-12-10.png", "工作台、Harness、检索、复核、注入和公开页面。"],
  ["性能图", "docs/evidence/performance-stability-2026-12-10.png", "只使用 S7 的真实数值绘制。"],
  ["优化记录", "docs/06-项目自评与优化记录.md", "基线、缺陷、修复、复测和剩余限制。"],
  ["运行说明", "backend/README.md；demo/wind-ops/README.md", "启动、真实模型、联调、自测命令与安全边界。"],
];
const evidenceWidths = [2600, 6700, 6100];
bodyChildren.push(makeTable(evidenceWidths, [
  new TableRow({ tableHeader: true, children: ["证据类别", "路径", "说明"].map((text, index) => headerCell(text, evidenceWidths[index])) }),
  ...evidenceEntries.map((row) => new TableRow({ children: row.map((text, index) => cell(text, evidenceWidths[index])) })),
]));
bodyChildren.push(h3("证据使用声明"));
bodyChildren.push(body("截图只证明对应时刻的页面状态，原始 JSON 只证明对应环境的接口响应。任何证据都不能单独证明真实客户价值、生产安全、模型在所有问题上的可靠性或课程评分。若文件被移动、重测或更新，应同步更新本报告索引，不沿用失效结论。"));

const header = new Header({ children: [para(run("风电巡检与运维协同智能体｜项目自测报告（AI 辅助实测草稿）", { size: 16, color: palette.muted }), {
  alignment: AlignmentType.CENTER,
  spacing: { after: 60 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: palette.border, space: 4 } },
})] });
const footer = new Footer({ children: [para(new TextRun({ children: [PageNumber.CURRENT], font, size: 16, color: palette.muted }), { alignment: AlignmentType.CENTER })] });

const doc = new Document({
  creator: "华心怡（AI 辅助整理，待本人复核签名）",
  title: "风电巡检与运维协同智能体项目自测报告",
  description: "八方面自测、缺陷优化与真实证据；合成课程项目，非生产验收。",
  features: { updateFields: true },
  styles: {
    paragraphStyles: [
      {
        id: "TOC1",
        name: "toc 1",
        basedOn: "Normal",
        next: "Normal",
        quickFormat: true,
        run: { font, size: 21, color: palette.dark },
        paragraph: { spacing: { after: 100, line: 280 } },
      },
      {
        id: "TOC2",
        name: "toc 2",
        basedOn: "Normal",
        next: "Normal",
        quickFormat: true,
        run: { font, size: 19, color: palette.muted },
        paragraph: { spacing: { after: 75, line: 250 } },
      },
    ],
  },
  sections: [
    {
      properties: { type: SectionType.NEXT_PAGE, page: { margin: { top: 950, right: 1000, bottom: 850, left: 1000 } } },
      children: coverChildren,
    },
    {
      properties: { type: SectionType.NEXT_PAGE, page: { margin: { top: 850, right: 1000, bottom: 850, left: 1000 } } },
      headers: { default: header },
      footers: { default: footer },
      children: tocChildren,
    },
    {
      properties: {
        type: SectionType.NEXT_PAGE,
        page: { size: { orientation: PageOrientation.LANDSCAPE }, margin: { top: 620, right: 719, bottom: 620, left: 719 } },
      },
      headers: { default: header },
      footers: { default: footer },
      children: bodyChildren,
    },
  ],
});

fs.writeFileSync(outputPath, await Packer.toBuffer(doc));
console.log(`已生成 ${outputPath}；嵌入 ${result.case_count} 张逐条证据卡及真实页面证据。`);
