# Provendoc

[![PyPI](https://img.shields.io/pypi/v/provendoc)](https://pypi.org/project/provendoc/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://pypi.org/project/provendoc/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Format Invariants](https://img.shields.io/badge/format%20invariants-98%2F98%20pass-brightgreen)](https://github.com/your-org/provendoc/actions)
[![Runs](https://img.shields.io/badge/runs-10%2C880%2B-brightgreen)](./docs/benchmarks)

[English](./README.md) | **简体中文**

**不要再给大模型喂垃圾了，它应该吃高级饲料。**

## 一张图说清楚它是什么

```
 file.pdf / .docx / .xlsx / .md / .py / .log / .yaml ...
        │
        ▼
   parse ──── 5 个领域之一：narrative · structured_config · spreadsheet · code · record_stream
        │
        ▼
   clean ──── 空白、页眉页脚、样板文字；每一处改动都记日志，源文本不动
        │
        ▼
   chunk ──── 语义单元：一个标题、它下面的段落、它的表格，不会被切开
        │
        ▼
 [evaluate] ─ 一个质量分数，以及分数背后的大白话（可选）
        │
        ▼
 一串 chunk ── 每一个都带一张收据：字符偏移、标题路径、解析器、清洗了什么
```

Provendoc 把乱七八糟的文档变成可以直接拿去做 embedding 的 chunk，并且每个 chunk 都带一张收据：它从哪来、被做过什么。两条规则贯穿始终。要么把文件解析对，要么大声失败并说明原因——绝不悄悄产出垃圾 chunk。输出里没有任何猜测——如果一个 chunk 不能逐字追溯到原文，它会自己说出来。

这篇 README 后面就是一个完整的例子：一个小文件、真实的输出、每个字段是什么意思。

## 安装

```bash
pip install provendoc                 # 核心包：txt / md / json / yaml / toml / 代码 / 日志 / csv
pip install "provendoc[pdf,docx]"     # 只加你需要的后端
pip install "provendoc[all]"          # 所有可选后端
```

Python 3.10+。可选 extras：`pdf`（PyMuPDF）· `pdf-layout`（MinERU，版面感知 PDF）· `docx` · `doc`（老 .doc）· `code`（tree-sitter）· `spreadsheet`（xlsx/xlsb/ods）· `parquet` · `api`（REST 服务）· `image-ocr` · `langchain` · `llama-index`。缺后端不会崩——见[解析不了时，它会明说](#6-解析不了时它会明说)。

从源码装：

```bash
git clone https://github.com/your-org/provendoc.git
pip install -e ".[pdf,docx]"
```

## 五分钟看一遍

下面所有例子都用这个文件，存成 `report.md`：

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

### 1. `chunk()` — 你用得最多的一个调用

```python
from provendoc import Provendoc

res = Provendoc().chunk("report.md")

for text in res.texts:
    print(text, end="\n---\n")
```

输出（真实的，一共三个 chunk）：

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

一步一步看发生了什么：解析器认出了结构（一个 H1、三个 H2、一张表、两个列表）；清洗步把空行分隔符做了规整，并把它的 8 个决定都记了日志（`res.document.metadata["cleaning"]["cleaning_trace"]`——行范围、原因、置信度）；切块器按"一节一个单元"产出——表格保持完整，列表项没有被拆散。第二、第三个 chunk 前面加了一行 `[Context: Q3 Incident Report]`，这样它们被单独检索出来时，仍然知道自己属于哪个文档。

### 2. 返回值里有什么——每个字段

`res` 是一个 `IngestionResult`。你真正会用到的属性：

| 属性 | 是什么 | 在这个例子里 |
| --- | --- | --- |
| `res.texts` | 只要 chunk 文本 | 3 个字符串 |
| `res.chunks` | 同样的 chunk，但是带来源信息的对象 | 3 个 `RepresentationUnit` |
| `res.chunks_at("coarse")` / `("fine")` | 同一文档的更粗 / 更细切法 | 1 个单元 / 4 个单元 |
| `res.text` | 清洗后的文档全文——偏移量指向的那个字符串 | 571 个字符 |
| `res.document` | 解析出的文档：`.text`、`.source_text`（未动的原文）、`.metadata` | — |
| `res.headings` / `res.warnings` | 标题树 / 值得看一眼的东西 | 4 个标题 / `[]` |
| `res.metadata` | 这一次运行的事实：领域、模式、文档 id、`cleaning_applied`、数量 | 见下 |

如果你要往向量库里灌 dict，`chunk_dicts()` 返回 `{"text", "metadata"}`，metadata 和 LangChain、LlamaIndex 适配器交出去的是同一套：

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
        "version_id": "bba34fe8d22ecede",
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

逐个字段说：

| 字段 | 含义 | 怎么用 |
| --- | --- | --- |
| `source` | 你传进去的路径。 | 过滤、展示。 |
| `file_type` | 后缀名，这里是 `.md`。 | — |
| `ingestion_domain` | 5 个领域里哪一个处理了它：这里是 `narrative`；`.yaml` 会是 `structured_config`，`.py` 是 `code`，`.xlsx` 是 `spreadsheet`，`.log` 是 `record_stream`。 | 路由、看板。 |
| `ingestion_mode` | 领域内部的子流水线。 | 某个 chunk 不对时，报它。 |
| `doc_id` | 清洗后文本的哈希（12 位十六进制）。内容相同 → id 相同，文件叫什么都一样；把 `report.md` 改名成 `a.md`，它不变。 | 去重。 |
| `version_id` | 来源路径 + 内容 + 处理配置的哈希。任何一项变了它就变。 | 区分"同一文档重新切了"和"同一文档"。 |
| `cleaning_level` | 空白和样板文字被规整的力度（`standard`）。`res.metadata["cleaning_applied"]` 说明到底有没有改动；`res.document.metadata["cleaning"]["cleaning_trace"]` 列出每一处改动及行范围和原因。 | 调试、审计。 |
| `parser` / `representation` | 哪个解析器读了它、哪种策略产出了单元。都是直白的名字。 | 报 bug 时引用。 |
| `chunk_index` | 阅读顺序里的位置。 | 稳定排序。 |
| `unit_type` | chunk 由什么组成：`narrative`、`config`、`table`、`code`、`heading`、`list`、`procedure`，或者 `mixed`（标题 + 段落 + 表格，就像这个）。 | 代码 chunk 进代码索引，表格进支持 SQL 的库，等等。 |
| `unit_id` | `类型:序号:文本哈希`——对这份内容是稳定的。 | 主键。 |
| `hierarchy_path` | 标题面包屑。`["Q3 Incident Report", "Summary"]` 的意思是：在 H1 "Q3 Incident Report" 下面，在 H2 "Summary" 里面。 | 过滤（"只要 Summary 这一节的 chunk"）、放在检索到的答案旁边展示。 |

### 3. 收据：回到原文的偏移量

每个 `res.chunks[i]` 都带 `metadata["char_start"]` / `["char_end"]`，是 `res.text` 里的偏移量：

```python
c = res.chunks[0]
print(res.text[c.metadata["char_start"]:c.metadata["char_end"]] == c.text)   # True
print(c.metadata["source_coordinates"])
# {'coordinate_system': 'document_text_char_offsets', 'char_span': [0, 314],
#  'layer': 'cleaned_document_text'}
print(c.heading, c.heading_path)   # Summary ['Q3 Incident Report', 'Summary']
```

而当一个 chunk *不是*逐字复制的——第 2、3 个 chunk 前面加了 `[Context: …]`、列表项之间也加了空行——Provendoc 会明说，而不是装作没事：

```python
res.chunks[1].metadata["source_coordinates"]
# {'coordinate_system': 'document_text_char_offsets', 'char_span': None,
#  'layer': 'cleaned_document_text',
#  'note': 'unit_text_not_locatable_verbatim_transformed_or_reordered'}
```

`char_start` / `char_end` 仍然指向这个 chunk 是从哪一段生成的（`res.text[316:438]` 就是那一节的原文）；`char_span: None` 只是告诉你：这个 chunk 的文本不是那一段的逐字拷贝。`res.document.source_text` 是一字未动的原文——任何东西都不会被原地修改。

### 4. 同一份文档，三种粒度

```python
print(len(res.chunks), len(res.chunks_at("coarse")), len(res.chunks_at("fine")))
# 3 1 4
```

`coarse` = 整节，用于宽召回；`res.chunks` = 默认；`fine` = 段落和句子窗口，用于精召回。每个都永远是列表——某个层不适用于该领域时就是 `[]`。

### 5. `evaluate()` — 一个分数，以及分数背后的原因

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

重点不是那个数字，而是数字底下的那几句话。四个维度各回答一个问题——结构有没有保住、chunk 是不是切在半句话上、大小合不合适、边界干不干净——`issues` 会具体说是哪一个没过、为什么。某个维度对某个文件判断不了时，会报"不适用"，绝不会悄悄算成 0。`ev.metadata["recommendations"]` 来自一个确定性的规则引擎：每条建议都写明改哪个参数、依据是什么、置信度多少、有什么副作用。`evaluate(..., recommend="compare")` 会真的按每条建议重跑一遍，告诉你到底有没有用。`auto_pipeline()` 把整个循环——默认 → 评估 → 优化 → 重新切块——一次跑完，把两个版本并排放在 `metadata["benchmark"]` 和 `metadata["optimized_benchmark"]` 里。

### 6. 解析不了时，它会明说

后缀不对的文件：

```python
open("fake.docx", "wb").write(b"this is not a docx")
res = Provendoc().chunk("fake.docx")
print(res.chunks)                                     # []
print(res.document.metadata["ingestion_status"])
# {'status': 'FAILED', 'failure_status': 'UNSUPPORTED_FORMAT',
#  'failure_detail': 'declared .docx but observed None'}
```

没装的后端：

```python
res = Provendoc().chunk("scan.pdf")     # 没有执行过 pip install "provendoc[pdf]"
print(res.chunks)                                     # []
print(res.document.metadata["missing_backend"])
# {'missing_module': 'fitz', 'pip_extra': 'pdf',
#  'install_hint': 'pip install "provendoc[pdf]" (or provendoc[all])'}
print(res.document.metadata["ingestion_status"]["status"])   # FAILED
```

两种情况下你都拿到零个 chunk 和一个状态对象，写清楚出了什么事、怎么修。没有"空但成功"的结果，也没有需要你去 catch 的异常。

### 7. `parse()` — 只要全文，别的不要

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

### 8. 不想切向量库？让模型自己「点名要块」

`indexed_retrieval()` 是一个两轮、零向量的块请求协议（v0.2 新增）：
第一轮只发一份**合成内容索引** + 你的问题，模型回复它要读的块号；
第二轮只把这些块原文发过去。省上下文，且每个块都带 id 可引用。

```python
from provendoc import Provendoc
from provendoc.sdk.retrieval import indexed_retrieval

res = Provendoc().auto_pipeline("paper.pdf")
session = indexed_retrieval(res, "论文的作者是谁？")

chat.send(session.request_message())      # 第一轮：只发索引
session.select(chat.last_reply())         # 解析 "[1-8]"
chat.send(session.delivery_message())     # 第二轮：只发被点名的块
print(session.coverage)                   # 选中块 / 全量的字符比
```

诚实规则：越界的块号进 `rejected_ids` 而不是被悄悄改写；回复里没有可解析
块号时置 `parse_error` 并返回空列表（由你决定是否重问）；模型要求全部块
也是合法结果，`coverage` 会把比例摊开。

## 接进你自己的技术栈

### LangChain

```python
# pip install "provendoc[langchain]"
from provendoc.integrations import ProvendocLoader

docs = ProvendocLoader("report.md").load()          # 一个 chunk 一个 Document
len(docs)                                            # 3
docs[0].page_content[:30]                            # '# Q3 Incident Report\n\n## Summ'
docs[0].metadata["hierarchy_path"]                    # ['Q3 Incident Report', 'Summary']

docs = ProvendocLoader("report.md", mode="evaluate").load()
docs[0].metadata["quality_overall"]                  # 0.748 — 评估得到的 invariant 综合分，附在 metadata 上
```

`ProvendocLoader` 是标准的 `BaseLoader`，凡是接受 loader 的地方都能直接用（`FAISS.from_documents`、`Chroma.from_documents`、`TEXTS`/`METADATA` 这一对……）。`mode="evaluate"` 多花一次评估，并把 `quality_overall` 加到每个 chunk 的 metadata 里。

### LlamaIndex

```python
# pip install "provendoc[llama-index]"
from provendoc.integrations import ProvendocReader

docs = ProvendocReader(mode="evaluate").load_data(
    input_file="report.md", extra_info={"tenant": "acme"},
)
docs[0].metadata["tenant"]                            # 'acme' — 你的 key 原样保留
docs[0].metadata["quality_overall"]                  # 0.748
docs[0].metadata["hierarchy_path"]                   # ['Q3 Incident Report', 'Summary']
```

`ProvendocReader` 是一个 `BaseReader`；直接交给 `VectorStoreIndex.from_documents` 或任何 node 流水线。你的 `extra_info` 里的 key 优先，不会被 Provendoc 覆盖。

### 其他任何东西

`chunk_texts()` 和 `chunk_dicts()` 返回的是普通的 Python 列表和字典——你自己喂给任何向量库、框架或语言桥接层：

```python
texts = Provendoc().chunk_texts("report.md")        # ['...', '...', '...']
items = Provendoc().chunk_dicts("report.md")
texts = [c["text"] for c in items]
metas = [c["metadata"] for c in items]              # 第 2 节里那些 dict
# 任何客户端：my_vector_store.add(texts, metas)
```

非 Python 的调用方，REST 服务暴露的是同样三个调用：

```bash
pip install "provendoc[api]"
provendoc-serve                                    # OpenAPI 在 http://localhost:8000/docs
curl -s -F file=@report.md http://127.0.0.1:8000/api/v1/chunk
```

端点：`/api/v1/parse`、`/chunk`、`/evaluate`、`/auto-pipeline`、`/config/merge`、`/batch`（异步，带任务轮询）、`/domains`、`/health`。鉴权是可选的，走 `X-API-Key` 请求头，用 `PROVENDOC_API_KEY` 配置。`/ui/` 还提供了一个用来临时解析文件的浏览器控制台。

## CLI 和 HTML 报告

```bash
provendoc ./my_dataset --mode benchmark
```

会写出 `runs/{run_id}/`，里面是全部产物，外加 `reports/index.html`：一个自包含的报告（数据内嵌；Chart.js 和 marked 从 CDN 加载），七个标签页按流水线顺序排——raw → cleaning（每个决定的行范围、原因、置信度）→ representation → markdown → evaluation → optimization → debug。可切换 English/中文。`provendoc --help` 列出其他模式。

## 支持的格式

| 领域 | 格式（常见的） | 后端 |
| --- | --- | --- |
| narrative | `.txt` `.md` `.mdx` `.pdf` `.docx` `.doc` `.rtf` `.tex` `.rst` `.epub` `.pptx` `.odp` + 图片（`.png` `.jpg` `.webp` `.tiff` …） | `pdf` `docx` `doc` `image-ocr` extras |
| structured_config | `.json` `.yaml` `.yml` `.toml` `.ini` `.conf` `.cfg` `.xml` `.properties` `.env` `.plist` `.tf` … | 核心 |
| spreadsheet | `.csv` `.tsv` `.xlsx` `.xls` `.xlsm` `.xlsb` `.ods` `.parquet` | `spreadsheet` `parquet` extras |
| code | `.py` `.js` `.ts` `.java` `.go` `.c` `.cpp` `.rs` `.html` `.css` `.sql` `.sh` …（共 48 个后缀） | `code` extra（tree-sitter） |
| record_stream | `.log`（CLF / W3C / syslog / logfmt）`.jsonl` `.ndjson` | 核心 |

后缀名只是提示，不是判决——内容会被嗅探，不匹配会报在 `res.warnings` 和 `res.document.metadata["format_verification"]` 里。

## 版本与稳定性

`0.2.x` 遵循语义化版本。SDK 接口（`Provendoc`、`parse`、`chunk`、`chunk_texts`、`chunk_dicts`、`evaluate`、`auto_pipeline`、`index_project`、`merge_configs`、`indexed_retrieval`、`ProvendocLoader`、`ProvendocReader`）在 `0.2` 内稳定；metadata 的 *key* 只增不改；metadata 的 *值*（分数、建议）在补丁版本之间仍可能重新校准。同样的输入加同样的配置，chunk 文本是确定性的。

## 关于这个版本

这个仓库是 Provendoc 的公开 v0.2 版本：核心引擎、五个摄取领域、SDK、CLI、REST API、生态集成和 HTML 报告都在里面。内部数据集、基准测试和运维工具不在。

## 许可证

MIT — 见 [LICENSE](./LICENSE)。

## 名字

*Provendoc* = **prove** + **doc** + **provenance**：每一个 chunk 从哪来都有据可查的文档。
