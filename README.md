# Provendoc

[![PyPI](https://img.shields.io/pypi/v/provendoc)](https://pypi.org/project/provendoc/)
[![Python](https://img.shields.io/pypi/pyversions/provendoc)](https://pypi.org/project/provendoc/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**不要再给大模型喂垃圾了，它应该吃高级饲料。**
Stop feeding your LLM garbage. Feed it the good stuff.

纯中文版 README：[README.zh-CN.md](README.zh-CN.md)。

把真实世界的文件（PDF、Word、PowerPoint、电子表格、代码、日志、配置、
电子书）喂给它，得到面向 RAG 的语义切块——并附带收据：**确切知道每个
块从哪来、管道在哪里不确定**。

Point it at real-world files (PDF, Word, PowerPoint, spreadsheets, code,
logs, configs, ebooks), get back semantically chunked text for RAG —
with receipts: know exactly where every chunk came from and where the
pipeline is unsure.

为什么这件事重要：多数摄取工具会静默弄坏文档——表格被从行中间切开、
标题被吞掉、扫描页退化成垃圾块。Provendoc 要么正确解析，要么带可审计
诊断地响亮失败；每一次清洗动作都被披露，每个块都携带溯源证据（源
偏移、解析器、事实码），检索阶段的错误可以一路追回源文件。

Why that matters, in one paragraph: most ingest tools silently mangle
documents — tables split mid-row, headings swallowed, scanned pages
degraded into garbage chunks. Provendoc either parses it correctly
or fails loudly with auditable diagnostics; every sanitization action is
disclosed, and every chunk carries provenance (source offsets, parser,
fact codes) so retrieval mistakes can be traced back to the source.

每个文件由统一的域注册表（`core/domain/domain_registry.py`）路由到五个
摄取域之一：`narrative`（叙事文本）、`structured_config`（结构化配置）、
`spreadsheet`（电子表格）、`code`（代码）、`record_stream`（记录流）。
每个域独立定义解析、表示、评估与诊断行为。

Every file is routed by a single domain registry
(`core/domain/domain_registry.py`) into one of five active ingestion
domains: `narrative`, `structured_config`, `spreadsheet`, `code`, and
`record_stream`. Each domain defines its own parsing, representation,
evaluation, and diagnostic behavior.

New here? Jump to [Install](#install--安装), [Quickstart](#quickstart-sdk--快速上手),
or the [REST API](#rest-api). Evaluation terminology is explained in
[Terminology (RSE)](#terminology-rse--术语), further down.
中文用户可先看 [中文文档](docs/zh/)。

## 30 秒看懂（不看术语） | In 30 seconds (no jargon)

```python
from provendoc import Provendoc

res = Provendoc().chunk("任何文件.pdf")   # pdf / docx / xlsx / py / log / yaml ...

for text in res.texts:        # 只想要文本 → 字符串列表
    print(text)

for unit in res.chunks:       # 想要偏移和来源 → 永远是一个 list
    print(unit.text[:40], unit.metadata["source_coordinates"])
```

三句话说完：

1. **`chunk()` 给切好的块**，`parse()` 只给整篇文本，`evaluate()` 额外给质量分，
   `auto_pipeline()` 额外给自动调参。
2. **`res.chunks` 永远是 list**（五种域、142 个后缀都一样），不用再写
   `hasattr(..., "base")` 兜底；要粗/细粒度就 `res.chunks_at("coarse")`。
3. **解析失败不抛异常**，看 `res.metadata["parse_failed"]` 和
   `res.document.metadata["parse_error"]`——失败是可审计的事实，不是栈。

The short version: `chunk()` returns ready-to-embed units, `res.chunks` is
always a list across all five domains, and unparseable files fail loudly via
metadata (never an exception) — read `parse_failed` / `parse_error`.

术语（RSE / Quality Profile / 三层粒度）都在后面，第一遍可以跳过。

## Try it in three minutes | 三分钟跑通

```bash
git clone <repo-url> provendoc && cd provendoc
pip install -e ".[pdf]"      # 只要 PDF 支持；全量后端用 ".[all]"
```

```python
from provendoc import Provendoc

ad = Provendoc()
res = ad.chunk("tests/datasets/pdf/handcrafted/business_documents/01_vat_invoice_zh.pdf")

# res.chunks 永远是 List[RepresentationUnit]（五个域通用）；
# 要粗/细粒度用 res.chunks_at("coarse") / res.chunks_at("fine")
for unit in res.chunks:
    print(unit.unit_type, unit.text[:60])
    print(unit.metadata["source_coordinates"])
```

表格没有被从行中间切开，中文与金额逐字保真：

```text
UnitType.NARRATIVE 增值税专用发票

发票代码：044032100211
发票号码：07234567
开票日期：2026年08月15日
...
[Table]
| 货物或应税劳务名称 | 规格型号 | 单位 | 数量 | 单价 | 金额 | 税率 |
| --- | --- | --- | --- | --- | --- | --- |
| 高性能计算服务器 | XS-4200 | 台 | 2 | 68,500.00 | 137,000.00 | 13% |
| 液晶显示器 | LCD-27 | 台 | 10 | 1,450.00 | 14,500.00 | 13% |
| 技术服务费 | — | 项 | 1 | 12,000.00 | 12,000.00 | 6% |
| 合计 |  |  |  |  | 163,500.00 |  |

价税合计（大写）壹拾捌万叁仟玖佰壹拾伍元整      （小写）¥183,915.00
...
{'coordinate_system': 'document_text_char_offsets', 'char_span': [0, 702], 'layer': 'cleaned_document_text'}
```

每个块都带回溯到源文档的字符区间——这就是开头说的「收据」。

### It also says no | 它也会对你说「不」

同一个入口，喂一个后缀声称是 `.docx`、内容却是垃圾的文件：

```python
import pathlib

p = pathlib.Path("fake.docx")
p.write_bytes(b"\x00\x01\x02 not a zip at all")
res = ad.parse(str(p))

res.document.metadata["ingestion_status"]
# {'status': 'FAILED', 'failure_status': 'UNSUPPORTED_FORMAT',
#  'failure_detail': 'declared .docx but observed None'}

res.document.metadata["parse_error"]
# 'format verification failed: .docx declares a zip container but the
#  file header matches no known container magic'
```

没有异常栈、没有垃圾块、没有猜出来的文本——三重失败证据，可审计。
这是本项目的核心契约，不是异常处理。

### Next steps | 继续往下走

- [快速上手](docs/zh/user/quickstart.md) / [quickstart](docs/en/user/quickstart.md)：安装、REST、排错的完整十分钟流程
- [读懂输出](docs/zh/user/understanding_output.md) / [Understanding the output](docs/en/user/understanding_output.md)：返回对象逐字段解读
- `python demo/run_all.py`：parse → chunk → evaluate → auto_pipeline 四步演示，可换成自己的文件（`python demo/01_parse.py <file>`）

## A 5-minute tour: every field by example | 五分钟看一遍：逐字段举例

不堆概念，拿一个小文件走一遍：每个调用返回什么、每个字段是什么意思。
把下面内容存成 `report.md`（英文样本，输出才能逐字对照）：

````markdown
# Q3 Incident Report

## Summary

On 2026-09-14 the checkout API latency spiked to 4.2 s for 11 minutes.
The root cause was a connection-pool exhaustion in the payment service.

| Time (UTC) | p95 latency | Error rate |
| --- | --- | --- |
| 14:02 | 0.4 s | 0.1% |
| 14:05 | 4.2 s | 6.3% |
| 14:13 | 0.5 s | 0.2% |

## Actions taken

1. Scaled the payment service from 6 to 12 replicas.
2. Raised the pool size from 50 to 200 connections.

## Follow-ups

- Add pool-utilization alerts (owner: platform team, due 2026-09-21).
- Load-test the checkout flow with 3x traffic.
````

### 1. `chunk()` | 你用得最多的一个调用

```python
from provendoc import Provendoc

res = Provendoc().chunk("report.md")

for text in res.texts:
    print(text, end="\n---\n")
```

真实输出，三个 chunk：

```text
# Q3 Incident Report

## Summary

On 2026-09-14 the checkout API latency spiked to 4.2 s for 11 minutes.
The root cause was a connection-pool exhaustion in the payment service.

| Time (UTC) | p95 latency | Error rate |
| --- | --- | --- |
| 14:02 | 0.4 s | 0.1% |
| 14:05 | 4.2 s | 6.3% |
| 14:13 | 0.5 s | 0.2% |
---
[Context: Q3 Incident Report]

## Actions taken

1. Scaled the payment service from 6 to 12 replicas.

2. Raised the pool size from 50 to 200 connections.
---
[Context: Q3 Incident Report]

## Follow-ups

- Add pool-utilization alerts (owner: platform team, due 2026-09-21).

- Load-test the checkout flow with 3x traffic.
```

发生了什么：解析器认出了结构（一个 H1、三个 H2、一张表、两个列表）；清洗步把
空行分隔符做了规整，并把它的 8 个决定都记了日志（`res.document.metadata["cleaning"]["cleaning_trace"]`
——行范围、原因、置信度）；切块器按「一节一个单元」产出——表格保持完整，列表项没有拆散。
第二、三个 chunk 前面加了一行 `[Context: Q3 Incident Report]`，这样它们被单独检索出来时，
仍然知道自己属于哪个文档。

### 2. 返回值里有什么 | every field

`res` 是 `IngestionResult`。真正会用到的属性：

| 属性 | 是什么 | 在这个例子里 |
| --- | --- | --- |
| `res.texts` | 只要 chunk 文本 | 3 个字符串 |
| `res.chunks` | 同样的 chunk，带来源信息的对象 | 3 个 `RepresentationUnit` |
| `res.chunks_at("coarse")` / `("fine")` | 同一文档的更粗 / 更细切法 | 1 个 / 4 个单元 |
| `res.text` | 清洗后的全文——偏移量指向的字符串 | 571 个字符 |
| `res.document` | 解析出的文档：`.text`、`.source_text`（未动的原文）、`.metadata` | — |
| `res.headings` / `res.warnings` | 标题树 / 值得看一眼的东西 | 4 个标题 / `[]` |
| `res.metadata` | 本次运行的事实：领域、模式、doc ids、`cleaning_applied`、数量 | 见下 |

往向量库灌 dict 用 `chunk_dicts()`，metadata 和 LangChain / LlamaIndex 适配器交出去的是同一套：

```python
Provendoc().chunk_dicts("report.md")[0]
```

```python
{
    "text": "# Q3 Incident Report\n\n## Summary\n\nOn 2026-09-14 ...",
    "metadata": {
        "source": "report.md",
        "file_type": ".md",
        "ingestion_domain": "narrative",
        "ingestion_mode": "narrative",
        "doc_id": "226d5db0a098",
        "version_id": "f7745d65bc77cd7f",
        "cleaning_level": "standard",
        "parser": "MarkdownParser",
        "representation": "MarkdownNarrativeRepresentation",
        "chunk_index": 0,
        "unit_type": "mixed",
        "unit_id": "mixed:0:7fb0062ed4",
        "hierarchy_path": ["Q3 Incident Report", "Summary"],
    },
}
```

| 字段 | 含义 | 怎么用 |
| --- | --- | --- |
| `source` | 你传进去的路径。 | 过滤、展示。 |
| `file_type` | 后缀名，这里是 `.md`。 | — |
| `ingestion_domain` | 5 个领域里哪一个处理了它：`narrative`；`.yaml` 是 `structured_config`，`.py` 是 `code`，`.xlsx` 是 `spreadsheet`，`.log` 是 `record_stream`。 | 路由、看板。 |
| `ingestion_mode` | 领域内部的子流水线。 | chunk 不对时，报它。 |
| `doc_id` | 清洗后文本的哈希（12 位十六进制）。内容相同 → id 相同，文件叫什么都一样。 | 去重。 |
| `version_id` | 来源路径 + 内容 + 处理配置的哈希；任何一项变了它就变（所以不同版本号下值不同）。 | 区分「同一文档重新切了」和「同一文档」。 |
| `cleaning_level` | 空白 / 样板文字被规整的力度（`standard`）。`res.metadata["cleaning_applied"]` 说明有没有改动；`res.document.metadata["cleaning"]["cleaning_trace"]` 列出每一处改动。 | 调试、审计。 |
| `parser` / `representation` | 哪个解析器读了它、哪种策略产出了单元。 | 报 bug 时引用。 |
| `chunk_index` | 阅读顺序里的位置。 | 稳定排序。 |
| `unit_type` | chunk 由什么组成：`narrative` `config` `table` `code` `heading` `list` `procedure`，或 `mixed`（标题 + 段落 + 表格，像这个）。 | 代码 chunk 进代码索引，表格进 SQL 库…… |
| `unit_id` | `类型:序号:文本哈希`，对这份内容稳定。 | 主键。 |
| `hierarchy_path` | 标题面包屑。`["Q3 Incident Report", "Summary"]` = 在 H1 "Q3 Incident Report" 下、H2 "Summary" 里。 | 过滤（只要 Summary 一节）、放在答案旁边展示。 |

### 3. 收据：回到原文的偏移量 | offsets back into the document

```python
c = res.chunks[0]
print(res.text[c.metadata["char_start"]:c.metadata["char_end"]] == c.text)   # True
print(c.metadata["source_coordinates"])
# {'coordinate_system': 'document_text_char_offsets', 'char_span': [0, 314],
#  'layer': 'cleaned_document_text'}
print(c.heading, c.heading_path)   # Summary ['Q3 Incident Report', 'Summary']
```

不是逐字复制的 chunk（第 2、3 个加了 `[Context: …]`、列表项间加了空行）会明说：

```python
res.chunks[1].metadata["source_coordinates"]
# {'coordinate_system': 'document_text_char_offsets', 'char_span': None,
#  'layer': 'cleaned_document_text',
#  'note': 'unit_text_not_locatable_verbatim_transformed_or_reordered'}
```

`char_start` / `char_end` 仍指向这一 chunk 的来源段（`res.text[316:438]` 就是那节原文）；
`char_span: None` 只表示 chunk 文本不是那段的逐字拷贝。`res.document.source_text` 是一字未动的原文。

### 4. 三种粒度 | three sizes

```python
print(len(res.chunks), len(res.chunks_at("coarse")), len(res.chunks_at("fine")))
# 3 1 4
```

`coarse` = 整节（宽召回）；`res.chunks` = 默认；`fine` = 段落 / 句子窗口（精召回）。永远是列表，缺层返回 `[]`。

### 5. `evaluate()` — 分数，以及分数背后的原因

```python
ev = Provendoc().evaluate("report.md", chunk_size=200, overlap=50)
qp = ev.metadata["benchmark"]["rse"]["quality_profile"]
print(qp["quality_score"])
# 0.824
print(qp["dimensions"])
# {'structural_preservation': 1.0, 'semantic_continuity': 0.045,
#  'granularity_appropriateness': 0.919, 'boundary_cleanliness': 0.978}
for name, inv in ev.metadata["benchmark"]["evaluation"]["invariants"].items():
    for issue in inv["issues"]:
        print(name, "->", issue)
# discourse_locality -> very low within-chunk cohesion — chunks may mix topics
print(ev.metadata["benchmark"]["document_quality"]["overall"])
# 0.92   （*输入*的质量，在任何切块之前）
print(ev.metadata["recommendations"]["items"][0]["recommendation"])
# {'parameter': 'boundary_primary', 'from': 'discourse_unit', 'to': 'heading_boundary'}
print(ev.metadata["recommendations"]["items"][0]["side_effects"])
# ['very long sections produce oversized chunks that then hit size_hard_limit', ...]
```

四个维度各回答一个问题——结构有没有保住、是否切在半句上、大小合不合适、边界干不干净；
`issues` 具体说哪个没过、为什么。判断不了的维度报「不适用」，不会悄悄算 0。
`recommendations` 来自确定性规则引擎，每条写明改哪个参数、依据、置信度、副作用；
`evaluate(..., recommend="compare")` 按每条建议真的重跑一遍；`auto_pipeline()` 一次跑完
默认 → 评估 → 优化 → 重新切块，两个版本并排放在 `metadata["benchmark"]` 和 `metadata["optimized_benchmark"]`。

### 6. 解析不了时，它会明说 | when it can't parse

见上面的 [It also says no](#it-also-says-no--它也会对你说不)——零个 chunk + 一个写明原因的状态对象，
没有需要 catch 的异常。缺可选后端时同理（公开版额外带 `missing_backend` 字段，写明该装哪个 extra）。

### 7. `parse()` — 只要全文

```python
doc = Provendoc().parse("report.md")
print(doc.text[:40])
# '# Q3 Incident Report\n\n## Summary\n\nOn 2026-09-14 '
print(doc.document.metadata["ingestion_status"])
# {'status': 'COMPLETE'}
print(doc.headings)
# [{'level': 1, 'title': 'Q3 Incident Report'}, {'level': 2, 'title': 'Summary'},
#  {'level': 2, 'title': 'Actions taken'}, {'level': 2, 'title': 'Follow-ups'}]
```

### 8. 不想建向量库？让模型自己「点名要块」

`indexed_retrieval()` 是 v0.2 新增的两轮、零向量块请求协议：第一轮只发一份
**合成内容索引** + 问题，模型回复它要读的块号；第二轮只把这些块原文发过去。

```python
from provendoc import Provendoc
from provendoc.sdk.retrieval import indexed_retrieval

res = Provendoc().auto_pipeline("paper.pdf")
session = indexed_retrieval(res, "论文的作者是谁？")

chat.send(session.request_message())      # round 1: index only
session.select(chat.last_reply())         # parse "[1-8]"
chat.send(session.delivery_message())     # round 2: named blocks only
print(session.coverage)                   # selected / total char ratio
```

Honest by design: out-of-range ids go to `rejected_ids` (never rewritten);
an unparsable reply sets `parse_error` and returns `[]`; a model asking for
everything is a legitimate outcome and `coverage` exposes the ratio.

`indexed_retrieval()` is the new v0.2 two-round, vector-free block-request
protocol: round 1 sends a synthesized content index + the question, the
model names the block ids it wants, round 2 sends only those blocks.

接进 LangChain / LlamaIndex / 任意向量库见下面的 [Ecosystem integrations](#ecosystem-integrations-langchain--llamaindex--生态集成)。
本节的英文版与公开仓库 README.md 一致。

## Supported Formats | 支持格式

- narrative — txt, md, markdown, mdx, pdf, docx, doc, docm, dot, dotx, dotm, rtf, tex, rst, qmd, rmd, epub, pptx, pptm, ppsx, ppsm, potx, potm, ppt, pps, pot, odp, fodp, otp, sti, png, jpg, jpeg, webp, bmp, gif, tif, tiff
- structured_config — json, yaml, yml, toml, ini, cnf, conf, cfg, xml, properties, env, envrc, plist, editorconfig / gitconfig / npmrc 系, tf, tfvars, tf.json, tftest.hcl, cargo.lock
- spreadsheet — csv, tsv, psv, xlsx, xls, xlsm, xlsb, ods, parquet (pyarrow extra)
- code — py, js, ts, jsx, tsx, vue, html, css, java, go, php, c/cpp, cs, rs, lua, dart, r, perl, zig, less, hcl, bash/powershell, sql, proto, swift/kotlin/scala/ruby, cmake/makefile, ... (48 suffixes total; single source: core/domain/domain_registry.py)
- record_stream — log, jsonl, ndjson

code 域共 48 个后缀；narrative 域含图片 OCR 路由（单一事实源：
`core/domain/domain_registry.py`）。
Note: `.html/.htm` belong to the code domain (tolerant parsing +
AST/component chunking), not the narrative pipeline. Unknown suffixes
fall through to the tolerant text parser with a disclosed
`no_magic_expected` verdict instead of erroring out; a declared suffix
whose observed content contradicts it (e.g. a fake `.docx`) fails
honestly. 未知后缀宽容落入文本解析并披露 verdict；后缀与内容矛盾的
文件走诚实失败。

归档文件（zip / tar / 7z 系压缩成员）在收集阶段展开：每个成员走各自
域管道并保留虚拟路径用于溯源，带嵌套深度 / 成员数 / 大小防护与可审计
的展开事实。

Archives (zip / tar / 7z-family compressed members) are expanded at the
collection stage: each member flows through its own domain pipeline with
a virtual path preserved for provenance, with nesting depth / member count /
size guards and auditable expansion facts.

## Why Provendoc | 为什么选 Provendoc

- **Evidence-first 证据优先.** Source text is preserved untouched; every
  sanitization action on working text is disclosed in a registry plus
  warnings; every chunk carries provenance (source offsets, parser, fact
  codes). 源文本原样保留；清洗动作逐一披露；每块携带溯源证据。
- **Honest failure 诚实失败.** Unsupported or corrupt files fail loudly
  with auditable diagnostics instead of silently degrading into garbage
  chunks. 不支持或损坏的文件响亮失败并附可审计诊断，绝不静默降级成
  垃圾块。
- **Domain-aware chunking 域感知切块.** Five ingestion domains with
  per-domain semantic representations — narrative prose, config key-value
  trees, spreadsheets, code (tree-sitter AST), and record streams
  (log-format family recognition: CLF / W3C / syslog / logfmt; JSONL
  envelope fingerprints). 五域各自语义表示。
- **Injection-carrier census 注入载体普查.** An invisible-carrier census
  (zero-width characters, bidi controls, ANSI escapes, C0 controls, tag
  characters, variation selectors) runs at the parser layer,
  observation-only, with a machine-audited coverage matrix that fails CI
  if coverage silently regresses. This layer detects and discloses —
  it does not block or sanitize; deciding what to do with flagged
  carriers is a downstream policy choice. 不可见载体普查在 parser 层运行，
  观察不阻断，覆盖矩阵机器审计，覆盖回退即 CI 红。这一层只检测、只披露，
  不拦截不清洗——被标记的载体如何处置由下游策略决定。
- **Frozen-claims evaluation 预注册评估.** Evaluation rounds freeze
  their judging rules before any run and SHA-lock them behind a
  machine gate (`evalkit/prereg_lock.py`): exactly one protocol
  version is live, superseded rounds stay read-only history, and
  negative results about ourselves are published alongside competitor
  failures. 评估轮次先冻结判读规则再跑，机器锁链单点现行，被替代轮次
  只读存档，对己不利的结果对称发布。

By the numbers: **142 file suffixes** across 5 domains · MIT · Python
3.10+ · zero network calls at parse time.
 数字口径：**142 个文件后缀** · 5 域 · MIT · Python 3.10+ · 解析期零网络
调用。

## Comparison | 竞品对比

Based on public documentation as of early 2025 (unstructured / LlamaParse /
Docling / MarkItDown) and October 2026 (Reducto / MinerU / Chonkie /
chunkvet); verify current features before relying on this table.
基于公开文档（2025 年初与 2026 年 10 月口径）；引用前请自行复核各家
当前功能。数字与措辞受内部 claims_freeze 冻结纪律约束。

| | Provendoc | unstructured | LlamaParse | Reducto | Docling | MinerU | MarkItDown | Chonkie | chunkvet |
|---|---|---|---|---|---|---|---|---|---|
| Format coverage | 142 suffixes / 5 domains | partition-format set | PDF-centric (+ few) | PDF-centric + scans | PDF, DOCX, PPTX, XLSX, … | PDF, images, Office, EPUB, HTML | Office + web → Markdown | — (text in, chunks out) | — (chunks in, audit out) |
| Chunking | per-domain semantic + provenance | by-title / basic strategies | Markdown export | layout-aware chunking | hybrid chunker | layout → Markdown/JSON | conversion only | token / semantic / code-aware chunkers | — (audit only) |
| Evidence / audit trail | per-chunk provenance + fact codes | — | — | — | — | — | — | — | per-chunk finding codes |
| Injection-carrier census | machine-audited | — | — | — | — | — | — | — | — |
| Honest-failure contract | explicit, tested | partial | API errors | API errors | partial | — | — | — | — |
| Evaluation framework | preregistered RSE | — | — | — | — | — | — | — | deterministic audit checks |
| Runs offline | yes | yes | hosted API (free tier) | hosted API | yes | yes | yes | yes | yes |
| License | MIT | Apache-2.0 | proprietary API | proprietary API | MIT | Apache-2.0 + terms | MIT | MIT | MIT |

## Terminology (RSE) | 术语

评估框架为 **RSE（Representation Stack Evaluation，表示栈评估）**：文档
是一个栈（源文本 → 结构 IR → 表示单元），框架分别报告 Quality
Profile、Gate Status 与 Capability Profile。RSE 由早期 RE
（Representation Evaluation）更名而来；退役术语仅存在于历史记录。

The evaluation framework is **RSE (Representation Stack Evaluation)**:
documents are a stack (source text → structure IR → representation units),
and the framework reports Quality Profile, Gate Status, and Capability
Profile separately. It was renamed from the earlier RE (Representation
Evaluation); retired terms live only in historical records.

## Benchmarks & evaluation | 基准与评估

竞品对比遵循预注册纪律：判读规则先冻结、机械解释、三因子归因，己方
失利与竞品失败对称发布。判读协议只有一个现行版本（记录于 `evalkit/`），
被替代的轮次是只读死档案，由 SHA 锁链机器校验，不参与任何判读。具体
数字（包括对 Provendoc 不利的结果）只
存在于冻结的轮次报告与 claims-freeze 登记册中——本 README 不引用任何
胜负数字，想核验请到 `benchmarks/competitive/`（语料构建器：锁种子、
冻结契约代码、版本快照）。

Competitive comparisons follow preregistration discipline: judging rules
are frozen before any run, interpreted mechanically, and every number is
attributed to pipeline mechanism, metric calibration, or corpus severity.
Defeats are reported symmetrically with wins. Exactly one protocol
version is live (recorded under `evalkit/`); superseded rounds are
read-only dead archives verified by the SHA lock chain and take part in
no judging. The numbers themselves —
including results unfavorable to Provendoc — live only in the frozen
round reports and the claims-freeze register; this README quotes none of
them. Corpus builders (locked seeds, frozen contract code, version
snapshots) are under `benchmarks/competitive/`.

## Install | 安装

从 PyPI 安装（Python 3.10+）：

```bash
pip install provendoc                     # 核心：txt / md / 配置 / 代码 / 日志，无重型依赖
pip install "provendoc[pdf,docx]"         # 按需加装后端
pip install "provendoc[all]"              # 全部可选后端
```

或从源码安装（开发本仓库时用这种方式）：

```bash
git clone <repo-url> provendoc && cd provendoc
pip install -e .                  # 核心：txt / md / 配置 / 代码 / 日志，无重型依赖
pip install -e ".[pdf,docx]"      # 按需加装后端（PDF、Word 等）
pip install -e ".[spreadsheet]"  # pandas 兼容引擎 + .xlsb / .ods 后端
pip install -e ".[all]"           # 全部可选后端
```

From PyPI (Python 3.10+):

```bash
pip install provendoc                     # core: txt / md / configs / code / logs, no heavy deps
pip install "provendoc[pdf,docx]"         # add only the backends you need
pip install "provendoc[all]"              # every optional backend
```

Or from source (use this when developing in this repo):

```bash
git clone <repo-url> provendoc && cd provendoc
pip install -e .                  # core: txt / md / configs / code / logs, no heavy deps
pip install -e ".[pdf,docx]"      # add only the backends you need
pip install -e ".[spreadsheet]"  # pandas compat engine + .xlsb / .ods backends
pip install -e ".[all]"           # every optional backend
```

未安装的可选后端不会崩溃：对应格式走诚实降级（可审计 fallback）。
Missing optional backends degrade honestly (auditable fallback) instead
of crashing.

## Quickstart (SDK) | 快速上手

```python
from provendoc import Provendoc

ad = Provendoc()

result = ad.parse("file.pdf")                       # pure parsing 纯解析
result = ad.chunk("file.md")                        # default semantic chunking 语义切块

# 语义单元统一形状：res.chunks 永远是 List[RepresentationUnit]
# 无论 narrative / config / spreadsheet / code / record_stream，都一样。
# 统一形状（single-face）自 0.5.0 起生效：此前 narrative 返回
# MultiGranularityOutput，导致 len(res.chunks) 在 md/docx/tex 上抛 TypeError。
for unit in result.chunks:
    print(unit.unit_type, unit.metadata.get("char_start"), unit.metadata.get("char_end"))

# 被合并或改写的单元没有 char_start/char_end，只在坐标层留档，并可能显式说明
# 为何无法逐字定位: transformed/reordered units only carry the coordinate layer
if result.chunks:
    coords = result.chunks[0].metadata["source_coordinates"]
    print(coords["coordinate_system"], coords["char_span"])

# 要粗/细粒度：显式选层，永远返回 list，缺层返回 []
coarse = result.chunks_at("coarse")
fine = result.chunks_at("fine")

# dependency-free outputs: 无依赖出口
texts = ad.chunk_texts("file.md")                   # ["chunk 1", "chunk 2", ...]
items = ad.chunk_dicts("file.md")                   # [{"text": ..., "metadata": {...}}, ...]

# quality feedback (RSE three-layer envelope): 质量反馈
result = ad.evaluate("file.txt", chunk_size=200, overlap=50)
score = result.metadata["benchmark"]["rse"]["quality_profile"]["quality_score"]

# evaluation + optimization: 评估 + 调优
result = ad.auto_pipeline("file.txt")

# code domain: cross-file semantics (opt-in, read-only) 代码域跨文件语义（可选、只读）
result = ad.chunk("main.py", project_root="./src")   # chunks gain project_references
index = ad.index_project("./src")                    # whole-project cross-file index
```

`benchmark["evaluation"]` 里另有一条 `invariant_v1` 计分（`invariant_composite`），
它是 narrative 域当前唯一在算的口径；旧六维视图已退役，`evaluation["overall"]`
恒为 0.0，不代表「质量差」。The legacy six-dimension `overall` was retired —
read `invariant_composite`, not `overall`.

带安装、REST、排错的完整十分钟流程见
[快速上手](docs/zh/user/quickstart.md)；返回对象的逐字段解读见
[读懂输出](docs/zh/user/understanding_output.md)。
For a guided walkthrough see the
[quickstart](docs/en/user/quickstart.md); every field of the result
object is documented in [Understanding the output](docs/en/user/understanding_output.md).

## Ecosystem integrations (LangChain / LlamaIndex) | 生态集成

适配器位于 `provendoc.integrations`，懒加载——只装你在用的生态；缺失时
抛出可行动的 ImportError 并指向对应 extra。两个适配器共享同一转换层
（`integrations/_common.py`），块文本、溯源 metadata（doc_id、
cleaning_level、parser 等）与可选质量分跨生态一致。支持 `mode="parse"`
（整文档）/ `mode="chunk"`（语义单元，默认）/ `mode="evaluate"`（语义
单元 + 质量评估）。

Adapters live in `provendoc.integrations` and are lazy-imported —
install only the ecosystem you use; when absent, the adapter raises an
actionable ImportError pointing at the matching extra. Both adapters
share one conversion layer (`integrations/_common.py`), so chunk text,
provenance metadata (doc_id, cleaning_level, parser, ...), and optional
quality scores stay identical across ecosystems.

```python
# pip install "provendoc[langchain]"
from provendoc.integrations import ProvendocLoader

docs = ProvendocLoader("report.pdf").load()               # one Document per semantic unit
docs = ProvendocLoader("doc.md", mode="evaluate",
                           params={"chunk_size": 400}).load() # + quality_overall metadata

# pip install "provendoc[llama-index]"
from provendoc.integrations import ProvendocReader

documents = ProvendocReader(mode="evaluate").load_data(
    input_file="manual.pdf", extra_info={"tenant": "acme"})   # caller keys win
```

Separately installable packages with the same contract (plus a LangChain
DocumentTransformer and a LlamaIndex NodeParser for re-chunking
already-loaded content) live under `integrations/langchain-provendoc/` and
`integrations/llamaindex-provendoc/`; the in-package adapters above
are the single-source, tested-against-the-real-pipeline path.

## CLI

```bash
provendoc ./my_dataset --mode analysis
python app.py --list-modes    # development entry from the repo root
provendoc --help              # full flag reference (CLI flags override TOML)
```

## REST API

```bash
pip install -e ".[api]"                      # FastAPI + uvicorn
provendoc-serve                         # or:
uvicorn provendoc.api.app:create_app --factory --port 8000
```

Endpoints (OpenAPI docs at `http://localhost:8000/docs`):

| Method | Path                  | Purpose                                    |
|--------|-----------------------|--------------------------------------------|
| GET    | `/`                   | → 302 redirect to `/ui/` (tuning console)  |
| GET    | `/ui/`                | static tuning console (zero-build SPA)     |
| GET    | `/health`             | liveness + version + active domains        |
| GET    | `/api/v1/domains`     | domain registry (suffixes, capabilities)   |
| POST   | `/api/v1/parse`       | pure parsing                               |
| POST   | `/api/v1/chunk`       | default semantic chunking                  |
| POST   | `/api/v1/evaluate`    | Representation Stack Evaluation            |
| POST   | `/api/v1/auto-pipeline` | evaluation + parameter optimization      |
| POST   | `/api/v1/batch`       | submit a durable async batch job (202)     |
| GET    | `/api/v1/batch`       | list jobs                                  |
| GET    | `/api/v1/batch/{job_id}` | job status (per-file progress)          |
| GET    | `/api/v1/batch/{job_id}/results` | envelopes of completed files      |
| DELETE | `/api/v1/batch/{job_id}` | cooperative cancel (rest skipped)       |

Uploads are `multipart/form-data` with the file under field `file`.
Because multipart cannot carry a separate JSON body, `evaluate` accepts
semantic parameters as a JSON-string form field `params`:

```bash
curl -s http://localhost:8000/api/v1/evaluate \
  -F "file=@paper.txt" \
  -F 'params={"chunk_size": 200, "overlap": 50}' \
  -F "stability_sweep=true"
```

Every endpoint also takes `include_text` (default `true`); setting it to
`false` strips large text fields from the response envelope and keeps
structural facts only.

Optional authentication (opt-in): set the `PROVENDOC_API_KEY` env var
(or `create_app(api_key=...)`) to require an `X-API-Key` header on
every `/api/v1/*` request — 401 otherwise, constant-time comparison.
Unset keeps the zero-config local behavior; `/health` and `/ui/` stay
open. 鉴权默认关闭：设 `PROVENDOC_API_KEY`（或 `create_app(api_key=...)`）
后，所有 `/api/v1/*` 请求必须携带匹配的 `X-API-Key` 请求头，否则 401
（常量时间比较）；`/health` 与 `/ui/` 保持开放。

Tuning console: the root path redirects to a zero-dependency static
frontend at `/ui/` — interactive parameter tuning, RSE inspection, and
default-vs-optimized comparison. Details in the user guide · REST API.

Error contract:

- `422` — missing file name or empty upload
- `400` — invalid `params` JSON or parameter validation failure
- `200` with `document.metadata.parse_failed: true` — a corrupted or
  unparseable file is a document fact (honest failure), not a transport
  error

Batch ingestion: `POST /api/v1/batch` accepts multiple files under
field `files` plus `method` (`parse` / `chunk` / `evaluate` /
`auto_pipeline`) and the same `params` / `include_text` fields,
returning a `job_id` immediately. Jobs are durable (auto-recovered after
a restart), cooperatively cancellable, and processed by a small worker
pool — see the user guide · REST API for polling, results, filters, and
pool configuration.

## Observability report | 可观测报告

每次 CLI 运行都会生成一份自包含的 HTML 报告：
`runs/{run_id}/reports/index.html`——全部运行数据内嵌在文件里，可以直接
从文件系统打开、复制，或附在工单里（图表与 Markdown 渲染从 CDN 加载
Chart.js / marked）。报告中英双语可切换，七个标签页按管线顺序排列：

- **原始内容（raw）**——源文档、解析事实，以及在动任何东西之前检出的
  输入质量问题（DQR）。
- **清洗（cleaning）**——清洗账本：每一条决策（移除 / 折叠 / 保留）都带
  行区间、被操作的原文、原因与置信度，外加清洗后的文档全文。
- **分块（representation）**——分块视图（粗 / 细）、边界与每个分块的出处。
- **Markdown**——下游系统实际收到的 Markdown 输出。
- **评估（evaluation）**——RSE 质量画像与各维度发现；判不了的维度如实
  标注为*不适用*，绝不悄悄记成零分。
- **优化（optimization）**——整个运行的调参建议，及其背后的证据。
- **运行详情（debug）**——门控状态、阶段耗时、生效配置与该文件的告警。

Every CLI run writes a self-contained HTML report to
`runs/{run_id}/reports/index.html` — all run data is embedded, so you can
open it straight from the filesystem, copy it, or attach it to a ticket
(chart and Markdown rendering load Chart.js / marked from a CDN). It
switches between English and 中文, and its seven tabs follow the pipeline
in order:

- **raw** — the source document, parse facts, and the input-quality
  findings (DQR) detected before anything was touched.
- **cleaning** — the cleaning ledger: every decision (removed / collapsed /
  preserved) with its line range, the original text it acted on, the
  reason, and a confidence level — plus the cleaned document.
- **representation** — chunk views (coarse / fine), boundaries, and
  per-chunk provenance.
- **markdown** — the Markdown output as downstream systems receive it.
- **evaluation** — the RSE quality profile and per-dimension findings;
  what cannot be judged is reported as *not applicable*, never as a
  silent zero.
- **optimization** — tuning advice across the run, with the evidence
  behind it.
- **debug** — gate state, stage timings, effective configuration, and
  alerts for this file.

## Versioning & stability | 版本与稳定性

Provendoc 处于 0.x：公开 SDK 面（`parse` / `chunk` / `evaluate` /
`auto_pipeline`、导出函数与 `/api/v1/` 端点）在次版本间仍可能演进；
版本化契约以**新版本化键**承载破坏性变更而非原地改写——RSE 信封现为
`rse_v2`（`RSE_VERSION`，单面孔收敛批次升版），schema 冻结的 profile 同规则。未版本化面
（配置字段名、报告布局、内部键）在次版本间可变。生产环境请 pin 精确
版本并在升级时查阅 `CHANGELOG.md`。

Provendoc is 0.x: the public SDK surface (`parse` / `chunk` /
`evaluate` / `auto_pipeline`, the export functions, and the REST
endpoints under `/api/v1/`) may still evolve between minor versions.
Versioned contracts carry breaking changes as a **new versioned key**
instead of in-place mutation — the RSE envelope is `rse_v2`
(`RSE_VERSION`; upgraded via the single-face convergence batch),
and schema-frozen profiles follow the same rule.
Unversioned surface (configuration field names, report layouts,
internal keys) may change between minor versions. Pin an exact
version in production and review the changelog (`CHANGELOG.md`) when
upgrading.

## Documentation | 文档

- [中文文档](docs/zh/) — [10 分钟上手](docs/zh/user/quickstart.md) ·
  [读懂输出](docs/zh/user/understanding_output.md) ·
  [常见问题排查](docs/zh/user/troubleshooting.md) · 完整使用指南
- [English docs](docs/en/) — [Quickstart](docs/en/user/quickstart.md) ·
  [Understanding the output](docs/en/user/understanding_output.md) ·
  [Troubleshooting](docs/en/user/troubleshooting.md) · full user guide

## Development | 开发

Supported: Python 3.10+, verified in CI on Linux and Windows. Use the
repo's `.venv`, not an older system Python — the test suite uses 3.10+
syntax and the dev tooling `tools/mypy_budget.py` needs `tomllib` (3.11+).

```bash
pytest                              # test suite (pyproject adds src/ to sys.path)
ruff check .                        # lint
mypy                                # type gate (zero-error baseline)
python tools/mypy_budget.py --check # per-module error budget ratchet
```

Commit messages use English
[Conventional Commits](https://www.conventionalcommits.org/)
(`feat: ...` / `fix: ...` / `docs: ...` / ...) so history stays
searchable for external contributors. The full history was normalized
to English Conventional Commits in October 2026 (a local history
rewrite); commit hashes cited in older records refer to the pre-rewrite
history and are historical only.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full contributor guide:
project principles, test corpus discipline, the preregistration pattern,
and the gates your change must pass. All contributors follow
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Security | 安全

解析不可信文档本身就是一个攻击面：Provendoc 在 parser 层内置不可见
载体普查（零宽字符、双向控制符、ANSI 转义等，**观察不阻断**——这一层
只检测披露，拦截与缓解是下游策略）与诚实失败契约；REST 服务可设
`PROVENDOC_API_KEY` 启用 `X-API-Key` 鉴权（opt-in）。安全漏洞报告方式
见 [SECURITY.md](SECURITY.md)。

Parsing untrusted documents is itself an attack surface: Provendoc ships
an invisible-carrier census at the parser layer (observation-only —
this layer detects and discloses; blocking and mitigation are downstream
policy) and an honest-failure contract, and the REST service supports
opt-in `X-API-Key` authentication via `PROVENDOC_API_KEY`. See
[SECURITY.md](SECURITY.md) for how to report vulnerabilities.

## License | 许可

MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).

The core package ships under MIT with permissive dependencies only.
Restrictively-licensed engines are opt-in extras and are **not** installed
by default:

- `provendoc[pdf]` pulls in **PyMuPDF** (AGPL-3.0, or a commercial
  license from Artifex). Commercial users must either comply with AGPL
  or obtain an Artifex license. Without it, the PDF path degrades
  honestly (auditable fallback, never a crash).
- `provendoc[pdf-layout]` pulls in **MinerU** (MinerU Open Source
  License — an Apache-2.0 base with additional terms; read them before
  commercial use).
- The spreadsheet extras add **pyxlsb** (LGPLv3+) and **odfpy**
  (GPL-2.0+ / Apache-2.0 dual-licensed; consumed under Apache-2.0).

The MIT grant covers Provendoc's own code only; it does not extend
to optional backends you install yourself. 核心包 MIT + 全部宽松依赖；
限制性引擎全部隔离在可选 extras，默认不装。

## Name | 名称

"Provendoc" (provenance + document) is an independent open-source
project. It is **not affiliated with, endorsed by, or connected to**
`provendoc.com` or any other entity that may use a similar name; any
resemblance is coincidental.
"Provendoc"（provenance + document）为独立开源项目，与 provendoc.com
及任何同名实体无关联、无背书、无连接；任何相似均属巧合。
