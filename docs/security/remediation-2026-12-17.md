# 安全整改复测记录（2026-12-17）

本记录是《风电巡检与运维协同项目安全报告》v1.0 的整改补充，不改写原报告的审计基线、原始 SBOM 或原始漏洞结果。原始结论对应提交 `db3c8c7cf309b441c728c1c775202bcaa7004ab2`；本记录对应当前尚未提交的本地整改工作区。

## 1. 整改前后对照

| 项目 | 原始基线 | 整改后实测 | 证据 |
| --- | --- | --- | --- |
| 前端 SCA | 18 个受影响包条目：2 严重、11 高危、4 中危、1 低危 | `npm audit`：**0 个已知漏洞** | `raw/npm-audit-after-2026-12-17.json` |
| 后端 SCA | pytest 与 Starlette 共 2 个包、8 个去重漏洞 | `pip-audit`：**No known vulnerabilities found** | `raw/pip-audit-after-2026-12-17.json` |
| 后端测试 | 15 项通过 | **21 项通过**，新增 6 项参数化展开用例 | `raw/pytest-after-2026-12-17.txt` |
| 前端质量 | 依赖升级前可构建 | 干净安装后 AJV 依赖树一致；lint、生产构建与高危审计通过 | `raw/frontend-verification-after-2026-12-17.txt` |
| npm SBOM | 505 个组件条目 | 503 个组件条目，CycloneDX 1.6 | `sbom-npm-current.cdx.json` |
| Python SBOM | 27 个组件条目 | 30 个组件条目，CycloneDX 1.6 | `sbom-python-current.cdx.json` |
| SBOM 结构 | 原报告已生成机读清单 | 两份整改后清单均通过独立 CycloneDX 1.6 JSON Schema 校验 | `raw/sbom-validation-after-2026-12-17.txt` |

“0 个已知漏洞”只表示本次工具、数据库和扫描范围未报告已知漏洞，不代表不存在未知漏洞，也不等于生产安全验收。

## 2. 已落地的修复

### 2.1 依赖与锁文件

- 前端直接修复基线：Vite 7.3.8、PostCSS 8.5.35、Zod 4.6.7；传递依赖通过锁文件同步更新。
- 显式加入开发依赖 AJV 8.20.0，使 `@hookform/resolvers` 的 AJV 8 peer 要求与 ESLint 所需 AJV 6 分别正确解析；`npm ls ajv` 不再报告 invalid。
- 后端直接修复基线：FastAPI 0.168.1、Starlette 1.10.0、pytest 9.2.0；其他声明保持原有兼容约束。
- Vite 说明文档中的开发服务器绑定地址统一为 `127.0.0.1`，不默认暴露到不受信网络。

### 2.2 应用可靠性

新增 `backend/tests/test_reliability.py`，验证：

1. 退回草稿保留 trimmed 原因与具名决定人，重复批准返回 409，且不覆盖原决定；
2. 相同幂等键回放保持运行 ID、输出和轨迹一致；
3. 其他组织读取运行审计返回统一 404；
4. 501 字查询返回 422 与 `VALIDATION_ERROR`，不会创建新业务草稿；
5. 非法 JSON、空摘要和空引用均返回 `MODEL_OUTPUT_INVALID`，不会进入复核草稿。

前端将自动运行从 effect 的同步调用改为可取消的异步回调，避免级联渲染，并在组件卸载时取消尚未开始的任务。

### 2.3 持续安全与治理

- 新增 CI：前端干净安装、lint、build、npm audit；后端 pytest、pip-audit。
- 新增 CodeQL：JavaScript / TypeScript 与 Python，包含每周定时扫描。
- 新增 Dependabot：npm、pip、GitHub Actions 三类更新。
- 新增 `SECURITY.md`：私密漏洞报告、响应目标与协调披露。
- 新增 `.github/CODEOWNERS`：明确当前仓库负责人。
- Actions 全部固定完整提交 SHA；顶层只读，仅 CodeQL job 获得必要安全事件写权限。

上述远程服务只有在配置推送并由 GitHub 实际执行后才算生效，本地文件存在不等于远程 CI 已通过。

## 3. 原始证据保留策略

- 原始扫描：`raw/npm-audit.json`、`raw/pip-audit.json`、`raw/npm-audit-fix-dry-run.json`。
- 原始 SBOM：`sbom-npm.cdx.json`、`sbom-python.cdx.json`。
- 整改后扫描：文件名带 `after-2026-12-17`。
- 整改后 SBOM：文件名带 `current`，与当前依赖和锁文件一致。

没有通过手工修改审计 JSON、删除受影响组件或覆盖旧结果来制造“清零”。依赖变化必须同时体现在 `package.json`、`package-lock.json`、`backend/requirements.txt` 和实际环境中。

## 4. 复测命令

```bash
# 前端：demo/wind-ops
npm ci
npm ls ajv
npm run lint
npm run build
npm audit --audit-level=high

# 后端：仓库根目录
.venv/Scripts/python -m pytest -q
D:/简历/.security-tools/venv/Scripts/python -m pip_audit \
  --path .venv/Lib/site-packages --format json \
  --output docs/security/raw/pip-audit-after-2026-12-17.json

# 两份 SBOM 的独立结构校验
D:/简历/.security-tools/venv/Scripts/check-jsonschema \
  --schemafile https://cyclonedx.org/schema/bom-1.6.schema.json \
  docs/security/sbom-npm-current.cdx.json \
  docs/security/sbom-python-current.cdx.json
```

后端测试存在一个上游 `StarletteDeprecationWarning`，内容涉及 TestClient 的 httpx 后端弃用提示；它不是测试失败，也未被隐藏。后续可在上游迁移稳定后单独处理，不在本次安全修复中扩大测试框架改动。

## 5. 仍未关闭的边界

- `X-User-Id` 仍是课程身份夹具；生产化前必须替换为真实认证，并增加 TLS、限流、请求大小限制和可信代理配置。
- 公开网址仍是静态降级演示；本地后端不应直接暴露到公网，本批构建也尚未重新发布公网 Demo。
- 分支保护、必需状态检查与至少一名非作者审核需要在 GitHub 仓库设置和真实协作流程中落实，不能由 CODEOWNERS 文件单独实现。
- 官方 OpenSSF Scorecard 尚未复测，原报告的官方总分仍为 N/A，人工预评分不能冒充官方成绩。
- 签名 Release、SLSA provenance、备份恢复演练、模糊测试和生产监控仍属于后续改进，不因本次依赖清零而自动完成。
