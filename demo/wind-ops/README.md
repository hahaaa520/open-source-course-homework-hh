# 风电巡检与运维协同 Demo

- 公开访问：<https://vyys3x3odee6k.ok.kimi.link>
- 技术博客：<https://vyys3x3odee6k.ok.kimi.link/#blog>

这是“风电巡检与运维协同”课程项目的前端，使用 React 19、TypeScript 和 Vite。页面展示业务工作台、RAG 检索、Wiki 与知识图谱、Harness 场景运行、人工复核、权限管理和工程博客。

## 两种运行模式

### 公开静态降级

默认构建不配置 API，使用合成数据和浏览器内确定性模拟，明确标注“静态演示”。不会访问访客电脑上的 localhost，不声称具备在线后端或真实模型能力。

### 本地 FastAPI 联调

配置 `VITE_API_BASE_URL=http://127.0.0.1:8000` 后，知识检索调用服务端 SQLite FTS5，Harness 使用 FastAPI 返回的真实 `run_id/status/trace/model_status`，复核决定持久化到本地 SQLite。403、401 等错误直接显示，不包装成成功。

正常业务场景支持输入 1—500 字的自定义问题，便于比较不同问法的模型输出。按 `../../backend/README.md` 显式启用 Ollama 后，页面还显示真实模型名和 `model_latency_ms`；未启用时仍明确显示规则降级。空检索会直接提示，不再展示全部资料。

## 边界

- 全部数据均为合成课程内容，不对应真实客户或设备。
- 不连接真实 SCADA、EAM 或客户数据库，不控制设备。
- Wiki、知识图谱和账号管理仍属于界面演示；服务端核心业务包括检索、Harness、复核和审计。
- 默认未配置外部模型；测试替身通过不等于真实大模型已验证。
- 不提供正式工单写入或自动外发能力。

## 本地运行

建议使用 Node.js 20.19+ 或 22.12+；本次整改使用 Node.js 24 验证。

```bash
npm ci
npm run dev -- --host 127.0.0.1 --port 7100
```

如需联调，先按 `../../backend/README.md` 启动后端，再执行：

```bash
cp .env.example .env.local
npm run dev -- --host 127.0.0.1 --port 7100
```

## 构建与检查

```bash
npm run lint
npm run build
npm run preview
```

公开部署使用未设置 `VITE_API_BASE_URL` 的 `dist/`。

## 主要文件

```text
wind-ops/
├── public/favicon.svg
├── src/
│   ├── App.tsx          # 页面、交互、Harness 与技术博客
│   ├── api.ts           # FastAPI 客户端与统一错误处理
│   ├── App.css          # 响应式样式
│   ├── demoData.ts      # 合成数据与类型
│   ├── index.css        # 全局基础样式
│   └── main.tsx         # React 入口
├── .env.example
├── index.html
├── package.json
└── vite.config.ts
```

完整设计约束见 `../../docs/风电巡检与运维协同-技术方案.md`，测试范围见 `../../docs/测试工具使用报告.md`。
