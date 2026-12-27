# Security Policy | 安全策略

English below the Chinese section.

## 中文

### 支持版本

| 版本 | 支持状态 |
|---|---|
| 0.5.x（当前开发线） | ✅ 支持 |
| 更早版本 | ❌ 不支持 |

项目处于 0.x 阶段，仅支持最新主线；请随版本升级。

### 报告漏洞

**请勿通过公开 issue 报告安全漏洞。**

请通过 GitHub Security Advisories（仓库 Security 标签页 → Report a
vulnerability）提交报告。若仓库尚未启用该入口，请在报告中注明，我们
会先建立私密渠道。报告时请尽量包含：受影响版本、复现步骤/最小样例
文件、影响面评估。我们会在 7 天内确认收悉，并在修复发布后公开致谢
（除非报告者要求匿名）。

### 仓库数据密级与发布门禁（2026-10-28 起）

本仓库为**内部受控资产**，当前包含真实世界语料与评测档案，其中有
可识别的企业/个人信息（发票影像与 OCR 文本、企业名称、税号、银行
账号等，集中于 `benchmarks/` 评测产物与 odp 真实语料桶，git 历史中
已散布多处）。在把本仓库配置任何 remote 之前，必须逐项完成：

1. **历史审计**：确认真实可识别信息的全部历史提交位置，做出
   脱敏或历史重写决策（重写会使全部既有哈希失效，属重大决策，
   须项目负责人批准）；
2. **密级声明**：评测产物与真实语料桶按 internal-only 处理，
   任何发布物（release 附件、文档截图、演示包）不得携带；
3. **默认私有**：remote 一律指向私有托管，公开镜像/公开 fork
   属违规操作。

在上述三项完成前，`.github/workflows/ci.yml` 无法在真实 remote 上
运行是**已知且被接受的状态**（六道门本地可复现：`ruff check .`、
`mypy`、`pytest`，见 pyproject dev extras）。

### 安全设计边界（供报告前参考）

- 解析不可信文档即攻击面：parser 层内置 24 格式不可见载体普查
  （零宽字符、双向控制符、ANSI 转义、C0 控制、tag 字符、variation
  selectors），**观察不阻断**，结果进证据层；拦截与缓解属下游策略，
  本层不承诺。
- 诚实失败契约：损坏/不支持文件响亮失败并附可审计诊断，绝不静默
  降级。
- 解析期零网络调用；外部模板/外部实体（XXE、billion-laughs 类）
  声明惰性化，绝不展开、绝不 fetch。
- REST 鉴权 opt-in：设 `PROVENDOC_API_KEY`（或 `create_app(api_key=)`）
  后所有 `/api/v1/*` 请求须携带匹配的 `X-API-Key`
  请求头（401，常量时间比较）；未设保持本地零配置行为。
- PDF/DOCX 等二进制后端的库级漏洞（如 PyMuPDF/AGPL 引擎 CVE）双轨
  跟踪：CI deps-audit job（pip-audit，全量安装面）+ 上游安全通告；
  extra 安装者仍应自行关注上游通告。

## English

### Supported versions

| Version | Supported |
|---|---|
| 0.5.x (current line) | ✅ |
| older | ❌ |

The project is 0.x: only the latest mainline is supported.

### Reporting a vulnerability

**Do not report security vulnerabilities through public issues.**

Please use GitHub Security Advisories (repo Security tab → Report a
vulnerability). If that channel is not yet enabled on the public repo,
say so in your report and we will set up a private channel first.
Include affected version, reproduction steps / a minimal sample file,
and an impact assessment where possible. We will acknowledge within
7 days and credit you in the fix release unless you prefer to remain
anonymous.

### Repository data classification & publication gate (since 2026-10-28)

This repository is an **internal controlled asset**. It currently contains
real-world corpora and evaluation archives that include personally /
corporately identifiable data (invoice scans and OCR text, company names,
tax IDs, bank accounts — concentrated in `benchmarks/` evaluation artifacts
and the odp real-corpus buckets, already spread across git history).
Before attaching ANY remote to this repository, all of the following must
be done:

1. **History audit**: locate every historical commit carrying real
   identifiable data and decide on redaction vs. history rewrite (a rewrite
   invalidates all existing hashes — a major decision requiring owner
   approval);
2. **Classification**: evaluation artifacts and real-corpus buckets are
   internal-only; no published artifact (release assets, doc screenshots,
   demo bundles) may carry them;
3. **Private by default**: remotes must point to private hosting; public
   mirrors/forks are prohibited.

Until those three are done, `.github/workflows/ci.yml` not running on a
real remote is a **known and accepted state** (all six gates are
reproducible locally: `ruff check .`, `mypy`, `pytest` — see pyproject
dev extras).

### Security design boundaries (context for reporters)

- Parsing untrusted documents is the attack surface: an invisible-carrier
  census (zero-width characters, bidi controls, ANSI escapes, C0
  controls, tag characters, variation selectors) runs across 24 formats
  at the parser layer — **observation-only**, results recorded in the
  evidence layer; blocking and mitigation are downstream policy and are
  not promised by this layer.
- Honest-failure contract: corrupt or unsupported files fail loudly with
  auditable diagnostics, never silently degrade.
- Zero network calls at parse time; external templates / external
  entities (XXE, billion-laughs class) are recorded but never expanded
  and never fetched.
- REST authentication is opt-in: setting `PROVENDOC_API_KEY` (or
  `create_app(api_key=...)`) requires a matching `X-API-Key` header on
  every `/api/v1/*` request (401 otherwise, constant-time comparison);
  unset keeps the zero-config local behavior.
- Library-level CVEs in optional binary backends (e.g. the PyMuPDF PDF
  engine) are tracked on two rails: the CI deps-audit job (pip-audit
  over the full install surface) plus upstream advisories; installers
  of those extras should still follow upstream notices.
