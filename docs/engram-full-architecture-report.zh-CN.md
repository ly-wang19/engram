# Engram 全链路架构与数据流报告

最后更新：2026-12-14

本文是 Engram 当前实现的中文工程说明书，目标是让项目负责人不用逐行读代码，也能完整掌握：

1. 一条消息从写入到可检索证据的完整数据流。
2. 一次查询从问题理解到最终上下文/答案的完整流程。
3. Episode、Fact、Graph、Summary、WorkingMemory、Conflict 等对象各自在哪里产生、保存、消费。
4. 每个主要算法开关影响哪段链路，应该怎样用真实数据验收。
5. AI 或人类以后改动架构时，必须同步更新哪些文档。

本报告是内部工程文档，不是公开营销稿。所有公开数字仍以 `RESULTS.md`、`README.md`、`README.zh-CN.md`
和已提交的 `results/*.jsonl` 原始日志为准。

## 0. 阅读入口

### 2026-12-14：v0.2.1 读路径精度、轮次分组微摘录与相关性优先摘要装配

- 证据规划层（`engram/retrieve/evidence.py`）：新增极值比较正则 `_EXTREMUM_AGG_RE` 触发聚合证据；新增 `_temporal_subqueries` 对冒号事件列表、间隔/先后比较与“某事件时多少岁”两跳问法生成分事件子查询；聚合候选与证据表（`engram/retrieve/aggregate.py`、`engram/memory.py::_aggregation_block`）统一改为按时间由旧到新排序。
- 上下文装配与摘要选择层（`engram/memory.py::lean_context`）：`SESSION SUMMARIES` 在启用证据预算时先按检索相关性顺序在摘要配额内选择子集，再按 `event_time` 正序渲染并去除重复的 `- Date:` 首行，避免高相关性较新会话被时间排序后的底部截断误删；非偏好类事实/聚合/时间查询将 `USER PROFILE:` 延后至主证据块之后；`timeline=True`（非 `current_state`）仅渲染一份正序 `TIMELINE` 避免与 `FACTS` 重复。
- 聚焦微摘录层（`engram/retrieve/excerpts.py`、`engram/memory.py`）：`_split_turns` 按说话人前缀聚合多行对话轮次，避免 `assistant:` 列表项逃逸角色降权；支持第一人称 `user:` 偏好、数值/金额证据加分与句中心裁剪，并将 `need.subqueries` 召回的会话并入 `main_pool_eps`。在 60 题（30 开发 + 30 不相交留出，136 个黄金会话）上验证默认路径覆盖 `87.5% → 93.4%`（`+8/-0`），opt-in 原文轮次存活 `76.5% → 84.6%`（`+11/-0`）。

### 2026-12-14：v0.2.0 读路径缩放、分段重排与证据装配升级

- 检索与索引层：新增纯标准库倒排与槽成员索引 `engram/store/indexed.py`（`FactIndex` / `IndexedVectorStore`），在 `Config.bounded_candidates=True` 时通过全局 `CorpusStats` 与单值槽补全实现有界候选融合；`LanceDBVectorStore` 提升 `user_id` 为原生列并支持 `prefilter=True` 过滤与单键直查；`InMemoryGraphStore` 新增 `entities_by_terms` 词项索引，`HybridRetriever.graph_excluded_entity_ids` 增加否定提示词前置短路。
- 会话重排层：`engram/retrieve/rerank.py` 新增 `segment_text` / `rerank_long`，`Memory.retrieve_episodes()` 在启用交叉编码器时对长会话按自然边界分段打分取最大值，避免 512-token 截断。
- 证据抽取与上下文装配层：新增 `engram/retrieve/excerpts.py` 提供 opt-in 查询聚焦微摘录（`focused_excerpts`）与当前态时近锚定演化视图（`update_recency_anchor`）；`Memory._pack_lean_blocks` 升级为单调摘要保留借配算法，在基线可见摘要精确前缀处回补被裁原文摘要、仅从已截断原文尾部借用预算，467 题冻结 LongMemEval_S 三档预算（60k/32k/16k）复测来源回退为 0。
- 多语种与多人会话层：`engram/util.py` 与 `HashingEmbedder` 采用 `hashing-cjk2` 重叠双字分词，`LLMExtractor` 在多人对话中按发言人隔离别名。

### 2026-10-31：嵌入式宿主应用运行形态

- 数据流：agent_session 导入按会话 id 原地更新同一 episode，正文为头尾窗口（`agent_session_max_chars`）；摘要截窗；结论仍在 close 时一次生成。原文的完整版本留在宿主或 Agent 自己的会话文件里。
- 存储形态：schema 不变。manifest 新增 `sizes.episodes`；episodes.jsonl 允许同 id 多行，加载时后一行生效；`.snapshot-backup/ready.json` 新格式为 `{"present", "rewrite"}`，旧的列表格式仍可恢复。旧版本读取新库没有问题，回退前须先由本版恢复未完成的事务。
- 服务面：`ENGRAM_LLM=codex` 加 `ENGRAM_CODEX_RUNNER`、`ENGRAM_CODEX_BUSY`、`ENGRAM_CODEX_DAILY_CAP`、`ENGRAM_CODEX_STATE`；`ENGRAM_EMBEDDED=1` 只允许同源 frame；`ENGRAM_UI_DIST` 指定控制台构建；`ENGRAM_NO_DOTENV=1` 不读当前目录的 .env；`ENGRAM_WATCH_EXCLUDE_CWD`、`ENGRAM_WATCH_QUIET_SECONDS` 控制 watch。入口为 `python -m engram.embedded`（端口 0 加 announce 文件、生成密钥、随父进程退出）。
- 前端：`VITE_BASE`、`VITE_API_BASE`、`VITE_EMBEDDED=1` 构建嵌入版，没有登录页，也不持有密钥，密钥由宿主转发时注入。

### 2026-10-29：评测读路径的标签隔离

`eval/bench.py` 的扩展重试决策只接收实际模型输出和运行开关，不能使用 `question_id` 的 `_abs` 后缀或标准答案是否为空来决定是否重试。标准答案与题型仅用于评测与分析，不能成为生产无法获得的重试条件。新日志保持旧字段兼容，并以 `tok_unit=whitespace_words`、`total_tokens=null` 和 `lat_scope=context_and_answer_excluding_judge` 明示计量边界；尚未获得provider usage时不声称总tokens成本。

`eval/evidence_coverage.py` 将当前单步episode检索与独立正分BM25/RRF原型置于同缓存向量下对照，并用数据/选择器/参数指纹锁定续跑。470题实测k=4完整覆盖390→397，但耗时增加，且池外gold返回增量为0；生产默认保持原逻辑。详细边界见 [离线实验](algorithm-evidence-20261030.zh-CN.md)。

离线检索诊断独立检查必要会话的全部覆盖，而非将任一会话命中写成完整证据召回。最终回答仍须通过固定模型、固定裁判的完整QA对照；基于源码或局部召回的发现不直接改变公开数字。

### 2026-10-30：冻结上下文装配与原文裁切兜底

`lean_context` 完成 facts、summary、raw、provenance 和聚合证据选择后，将 `blocks / need / detail_eps` 交给 `_pack_lean_blocks`。默认仍使用已有按证据或均分预算策略；`packing_summary_fallback=False` 保持旧路径。开启实验后，完整 raw 记录在装配结果中仍然存在才足以去掉同来源摘要；仅有来源 header 不算完整。已裁掉或只显示一部分的 raw 可以回补其现有摘要，最多按 detail 数迭代，所有输出仍遵守字符预算。摘要复用不产生新的模型调用或数据库写入。

这一兜底不能保证语义答案保留，也可能因共享预算挤占其他证据，所以仅作为实验开关。`eval/context_replay.py` 在一次真实缓存读后截获装配前输入，将公开基准原文放在本地 `data/` 冻结目录；结果日志只保存计数、来源 ID、指纹和诊断值。每次缓存请求记录 key/response hash，任何未命中都使整题无效。纯重放验证源码与 manifest 身份后，直接比较固定输入的两臂，不调用检索、embedding 或 LLM。真实结果与边界见 [证据保留实验](algorithm-context-evidence-20261030.zh-CN.md)。

60 题实测显示，core 的末尾回补会再次被配额裁掉，没有来源收益。第二版仅在 eval 原型 `context_replay_priority.py` 中前置同样的回补摘要；父运行 manifest、冻结输入哈希及 baseline 输出哈希锁定对照。60k 下完整来源 98→99/100，短字面 20/33 不变；它尚未接入生产默认，也不能据此推断真实 QA 准确率。下一步应固定该候选，在未参与本轮诊断的样本验证，不能继续在同一 60 题调参。

该固定验证现由 `context_replay_holdout.py` 完成：410 题全部尝试，407 有效、3 缺缓存；每题冻结后两臂共享输入，缓存失败不补题，纯重放不加载模型。60k 全来源覆盖 363→387/407，但小预算出现摘要来源回退。`context_replay_report.py` 的判定拒绝用净增抵消单题回退，缺缓存也不能把有效子集写成完整通过。重放 411 条 JSON 解析后一致；3 条 invalid 只改变字段顺序，其余有效输入/context 哈希均一致。详见 [固定验证报告](algorithm-context-holdout-20261030.zh-CN.md)，生产默认及公开 QA 数字不变。

### 2026-10-25：真实采集与接入的状态契约

- 项目级 MCP 与 watcher 可共享同一个 `--api-key-file`。显式 key、显式 key file、环境 key、环境 key file 依次选择；选中的文件不可读或为空即失败，不静默切换身份。实际租户仍由服务端鉴权映射决定，配置相似不能代替进程回读。
- watcher 的 `seen` 只表示成功完成；无可读对话且 JSONL 校验通过的文件进入 `non_conversational[path]=size`，文件增长后重新排队。损坏或不可读文件保持可重试。连续关闭失败进入独立 `close_deferred`，不标成已蒸馏；凭证修复后需重新排入相关条目。仅含加密压缩记录的文件没有可供提取的正文，跳过不等于已保存其历史内容。
- `close_session` 分开返回原文处理 `ok` 与 `outcomes_status`：`completed`、`error`、`unavailable`、`disabled`、`no_episodes`。调用成功但返回空数组属于 `completed`；provider 异常只回传安全的异常类别。服务始终保留原文，不能把 `ok=true` 当成提炼成功。
- HTTP `/v1/recall` 新增可选 `answer`，默认 `true` 保留控制台行为；远端 MCP 与 doctor 明确传 `false`。生成答案由调用 Agent 承担，不再因为纯召回额外请求服务端 answerer。此开关不改变检索排序，也不承诺所有查询规划完全无模型调用。
- 真实验证分为配置读取、实际 MCP 进程、定时采集执行、历史证据回答四层。已启动聊天不自动等于加载了新工具；新进程通过与当前聊天热加载状态分别报告。公开 benchmark 数字不因此更新。

本轮内容不含原始会话、密钥或个人配置；去标识验证摘要见 `results/real_usage_loop_2026-10-25.json`。

| 你想看什么 | 入口 |
| --- | --- |
| 完整架构、数据流、流程 | 本文 |
| 每次算法/架构改动落在哪一层 | `docs/architecture-optimization-map.zh-CN.md` |
| 算法原则和不变量的英文概述 | `docs/algorithm-architecture.md` |
| 外部参考雷达和 Spec-Kit 规划 | `specs/002-memory-reference-radar/` |
| 实验日志和验收规则 | `results/README.md` |
| 对外结果表 | `RESULTS.md` |
| 项目使命和贡献约束 | `AGENTS.md`, `CLAUDE.md` |

建议阅读顺序：

1. 先读本文的 1 到 5 节，建立完整数据流。
2. 再读 `docs/architecture-optimization-map.zh-CN.md`，看最近 AI 改了哪里。
3. 做算法改动前读第 9 节和第 12 节，确认怎么开关、怎么验收、怎么留日志。

## 2026-10-30：异常恢复与完成标记的可靠性修复

- System-2：并行提炼与事实转换异常不再吞成空列表；进入事实写入阶段前失败则保留原文 pending，关闭任务返回失败，成功空结果仍能完成。此保证不覆盖冲突处理或图存储的全事务。
- 持久化：schema 1 与根目录 JSONL/manifest 保持兼容，新增 `.snapshot-backup/ready.json` 恢复标记。保存先备份旧集合并同步，全部替换完成后清除标记；load/save 共锁，重开会恢复未提交快照，恢复中断可重试。增加全量备份 I/O 和空间；旧版读取器回退前须由本版恢复未完成事务。
- System-1 采集：seen/close_deferred 记录尝试前文件大小，关闭期间增长的尾部保留在队列；显式关闭回执仅 `completed + ok=true` 认成功，缺字段旧协议兼容保留。
- [固定前后验证](reliability-validation-20261030.zh-CN.md)：25例在开工快照19失败/6通过，修复后25通过；完整离线878通过/1跳过，zero-setup通过。只证明已覆盖故障路径，不更新公开QA指标，也没有部署或恢复真实provider。

## 1. 当前架构一句话

Engram 不是单一 RAG，也不是只抽取事实的记忆库。它是一个双过程长期记忆引擎：

```text
lossless Episode 原始会话
  + bi-temporal Fact 原子事实
  + Entity/Relation 图谱
  + source-backed Summary 原始来源摘要
  + Procedural / Preference / Profile 派生记忆
  + WorkingMemory 会话态短期记忆
  + Evidence planner 问题形态规划
  + Hybrid retrieval 多信号融合
  + Raw evidence fusion 细节补回
  + Reproducible eval harness 真实数据验收
```

核心胜负手是：用更少、更准、带 provenance 的证据切片，击败 full-context 中的大量噪声。

## 2. 全局分层图

```mermaid
flowchart TD
    subgraph IN["外部入口"]
        API["Python API\nMemory / MemoryService"]
        HTTP["HTTP API\nengram/server/app.py"]
        MCP["MCP tools\nengram/mcp/server.py"]
        EVAL["Eval harness\neval/bench.py"]
        SDK["TypeScript SDK / Agent adapter"]
    end

    subgraph SVC["服务与多租户层"]
        AUTH["Service security\nkey -> tenant + request limits\nliveness / readiness"]
        MS["MemoryService\nsafe digest namespace\nLRU hot users + file lock"]
    end

    subgraph CORE["Memory 核心编排层"]
        MEM["Memory\nadd / remember / consolidate\nlean_context / search / as_of"]
        CFG["Config\nretrieval weights\nfeature switches\nstorage knobs"]
    end

    subgraph WPATH["写入与整理链路"]
        ING["System-1 Ingestor\nfast append Episode"]
        EP["Episode\nraw lossless event"]
        CONS["System-2 ConsolidationEngine\nextract facts + reconcile + graph"]
        EXT["RuleExtractor / LLMExtractor"]
        CR["ConflictResolver\nsupersedes + invalid_at"]
        GB["GraphBuilder\nEntity + Relation projection"]
        DER["Derived memory\nsummary / profile / procedural"]
    end

    subgraph STORES["Typed Memory Stores"]
        DOC["episodes_doc\nraw document store"]
        EVEC["episodes_vec\nraw episode vectors"]
        FHOT["fact_store\nhot facts"]
        FCOLD["cold_store\npaged cold facts"]
        G["graph\nentities + relations"]
        SVEC["summary_vec\nsession summaries"]
        WM["working_mem\nsession TTL state"]
        CF["conflicts\npending user decisions"]
    end

    subgraph RPATH["读取与上下文链路"]
        PLAN["Evidence planner\nquery shape -> evidence needs"]
        HR["HybridRetriever\nsemantic + BM25 + graph + recency + salience"]
        MHP["MultiHopPlanner / graph paths"]
        RAW["Raw evidence fusion\nprovenance chunks + detail episodes"]
        AGG["Aggregation evidence\nstructured candidates"]
        HIST["Temporal / supersedes history"]
        BUD["Evidence budgeting\ncontext block packing"]
        CTX["Final context\nfacts + chunks + summaries + provenance"]
    end

    subgraph EVALS["验收与反馈"]
        ANSW["Answerer / judge"]
        LOG["results/*.jsonl\naccuracy + tokens + latency"]
        MAP["architecture map\nchange ledger"]
    end

    API --> MEM
    HTTP --> AUTH
    MCP --> AUTH
    SDK --> AUTH
    AUTH --> MS
    EVAL --> MEM
    MS --> MEM
    MEM --> CFG
    MEM --> ING
    ING --> EP
    EP --> DOC
    EP --> EVEC
    EP --> CONS
    CONS --> EXT
    CONS --> CR
    CONS --> GB
    CONS --> DER
    EXT --> FHOT
    CR --> FHOT
    CR --> FCOLD
    GB --> G
    DER --> SVEC
    MEM --> WM
    MEM --> CF
    MEM --> PLAN
    PLAN --> HR
    PLAN --> MHP
    HR --> FHOT
    HR --> FCOLD
    HR --> G
    MHP --> G
    HR --> RAW
    RAW --> DOC
    RAW --> EVEC
    PLAN --> AGG
    PLAN --> HIST
    RAW --> BUD
    AGG --> BUD
    HIST --> BUD
    SVEC --> BUD
    WM --> BUD
    BUD --> CTX
    CTX --> ANSW
    ANSW --> LOG
    LOG --> MAP
```

## 3. 核心数据对象

Engram 的数据模型在 `engram/types.py`。理解这些对象，就能理解所有数据流。

| 对象 | 产生位置 | 保存位置 | 被谁消费 | 关键字段/不变量 |
| --- | --- | --- | --- | --- |
| `Episode` | `Memory.add`, `Memory.remember`, import | `episodes_doc`, `episodes_vec`, persistence `episodes.jsonl` | consolidation、raw retrieval、summary、eval | 原始无损事件；`event_time` 是世界时间，`ingested_at` 是事务时间；不因抽取失败丢弃 |
| `Fact` | `RuleExtractor`, `LLMExtractor`, `add_fact` | `fact_store`, `cold_store`, persistence `facts.jsonl` | hybrid retrieval、graph、profile、history、context blocks | 原子 `(subject, predicate, object)`；双时间轴；contradiction 只失效不覆盖；保留 provenance |
| `Entity` | `GraphBuilder.add_fact` | `graph`, persistence `entities.jsonl` | graph retrieval、multi-hop、graph API | 以 `user_id + canonical name` 定位；可带 aliases |
| `Relation` | `GraphBuilder.add_fact` | `graph`, persistence `relations.jsonl` | graph proximity、multi-hop、graph visualization | 由 Fact 投影；携带 `fact_id` 和双时间过滤能力 |
| `WorkingMemory` | `remember_working`, ephemeral `remember` | `working_mem`, persistence `working.jsonl` | `lean_context`, agent status, session report | 会话/TTL 范围内生效，不自动变成长期 profile |
| `Conflict` | `_detect_conflicts`, manual conflict tools | `conflicts`, persistence `conflicts.jsonl` | conflict UI/API/MCP | 对高风险矛盾等待用户确认，不静默破坏记忆 |

### 3.1 双时间轴

每个事实有两组时间：

| 时间轴 | 字段 | 含义 | 用途 |
| --- | --- | --- | --- |
| valid time | `valid_at`, `invalid_at` | 事实在现实世界中什么时候为真 | `as_of`、历史问题、knowledge-update |
| transaction time | `created_at`, `expired_at` | 系统什么时候学到/撤回它 | 审计、回放、数据修复 |

规则：矛盾事实不要 hard-delete。旧事实设置 `invalid_at`/`expired_at`，新事实设置 `supersedes` 指向旧事实。

### 3.2 数据从 raw 到 typed 的生命周期

```mermaid
flowchart LR
    A["用户消息 / transcript / import item"] --> B["Episode\n原始无损保存"]
    B --> C["Fact extraction\n规则或 LLM"]
    C --> D["Conflict reconciliation\nslot + semantic + subsumption"]
    D --> E["Live Fact\n当前可用事实"]
    D --> F["Superseded Fact\n保留历史"]
    E --> G["Entity / Relation\n图谱投影"]
    E --> H["Profile / Preference\n画像派生"]
    E --> I["Procedural memory\n规则和流程"]
    B --> J["Session summary\nsource-backed"]
    B --> K["Raw chunks\n细节证据"]
    E --> L["Hybrid retrieval"]
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
```

## 4. 写入链路

写入链路分两层：System-1 快写路径和 System-2 睡眠期整理路径。

### 4.1 写入入口

| 入口 | 文件/函数 | 适用场景 |
| --- | --- | --- |
| Python 直接写入 | `engram/memory.py::Memory.add` | 低层 API，追加 Episode，可选立即 consolidate |
| 用户语义写入 | `engram/memory.py::Memory.remember` | 自动判断长期/短期 scope，始终保留 raw Episode |
| 批量导入 | `Memory.import_messages`, `Memory.import_data` | ChatGPT export、OpenAI messages、JSONL、transcript |
| 服务层写入 | `engram/service.py::MemoryService.remember` | 多用户、多租户、持久化、锁 |
| HTTP 写入 | `engram/server/app.py::remember`, `import_history` | API 服务 |
| MCP 写入 | `engram/mcp/server.py` | 给外部 Agent 持久记忆工具 |

### 4.2 System-1 快写路径

目标：在热写路径上不依赖 LLM，不做重计算，先把原始证据可靠保存。

```mermaid
sequenceDiagram
    participant U as User/Agent
    participant M as Memory
    participant I as Ingestor
    participant D as episodes_doc
    participant V as episodes_vec
    participant Q as consolidation queue

    U->>M: add(content, user_id, session_id, event_time)
    M->>I: ingest episode
    I->>D: put(Episode)
    I->>V: upsert(embedding, Episode)
    I-->>M: Episode id
    M-->>Q: optional pending episode
```

关键点：

| 设计点 | 当前实现 | 原因 |
| --- | --- | --- |
| 原始消息先保存 | `Episode` 写入 `episodes_doc` 和 `episodes_vec` | 抽取错了也能从 raw evidence 补回 |
| 写路径默认无 LLM | hashing embedder + rule extractor 可零 key 运行 | 保证 zero-setup 和稳定测试 |
| event/transaction 分离 | `event_time` 与 `ingested_at` 同时保存 | 支持真实历史时间和系统学习时间 |
| 可选立即整理 | `add(..., consolidate=True)` | 小 demo 可同步完成，大规模可异步 |

### 4.3 `remember` 的长期/短期分流

`Memory.remember` 总是保存 Episode，但会根据 scope 和文本判断是否写入 WorkingMemory：

| 路径 | 条件 | 结果 |
| --- | --- | --- |
| 长期记忆 | 默认 durable 内容 | Episode 等待 consolidation，后续产生 Fact/Summary/Graph |
| 短期/会话态 | scope 为 ephemeral 或命中临时表达 | 写入 `WorkingMemory`，仍保留 Episode metadata |
| 显式 working | `remember_working` | 直接写会话态记忆，可设置 TTL |

这样做避免“临时状态污染长期画像”，同时保留审计来源。

## 5. System-2 整理链路

System-2 由 `engram/consolidate/engine.py::ConsolidationEngine` 编排。

```mermaid
flowchart TD
    A["pending Episodes"] --> B["按 event_time 排序"]
    B --> C["并行 fact extraction\nRuleExtractor / LLMExtractor"]
    C --> D["policy / feature filters\nprocedural preference flags"]
    D --> E["embedding facts"]
    E --> F["live facts by user"]
    F --> G["ConflictResolver.reconcile"]
    G --> H{"replace old facts?"}
    H -->|yes| I["old.invalid_at / expired_at\nnew.supersedes = old.id"]
    H -->|no| J["append as additional fact"]
    I --> K["fact_store upsert"]
    J --> K
    K --> L["GraphBuilder.add_fact"]
    L --> M["Entity + Relation"]
    K --> N["classify / salience / decay"]
    A --> O["Session summarizer"]
    K --> P["Profile / procedural derived layers"]
```

### 5.1 抽取层

| 模块 | 文件 | 作用 |
| --- | --- | --- |
| 规则抽取 | `engram/consolidate/extractor.py::RuleExtractor` | zero-key 默认抽取 names、location、preference、procedure、project rule 等 |
| LLM 抽取 | `engram/consolidate/llm_extractor.py::LLMExtractor` | 可选增强，不作为 zero-setup 必需项 |
| 分类 | `engram/consolidate/classify.py` | 给 fact 标 category/sensitive，用于 redaction 和 profile |
| 结构化画像 | `engram/consolidate/structured.py` | 把 live facts 组织为 profile |
| 会话结论蒸馏 | `engram/consolidate/outcomes.py::extract_outcomes` | `close_session` 时对整段会话做**一次** LLM 调用，产出 `decision` / `finding` / `lesson` / `open_question` 四类结论 Fact（主语是 session id，宾语是整句结论，`text` = `结论 （依据：why）`）。逐轮抽取只会给出传记式三元组，工作会话的结论一条都留不下，故独立成层。结论与其他写入路径一样过 `classify()` 取敏感位（category 强制为「会话结论」），否则分享安全视图会漏出含敏感内容的结论 |

当前已经落地的抽取优化包括显式偏好、偏好对象过滤/规范化、偏好反转、过程记忆、数值聚合候选等。详见
`docs/architecture-optimization-map.zh-CN.md` 的“已落地优化台账”。

### 5.2 冲突处理层

`engram/consolidate/conflict.py::ConflictResolver` 的原则是便宜判断优先，LLM 只处理模糊情况。

| 判断 | 例子 | 处理 |
| --- | --- | --- |
| exact slot | 同一 `subject + predicate` 出现新 object | 单值 predicate 下旧事实失效 |
| preference reversal | 先喜欢 X，后来不再喜欢 X | 新 fact supersedes 旧 preference |
| content subsumption | 新事实包含旧事实更多细节 | 可能作为 elaboration 或 replacement |
| embedding similarity | predicate 文本不同但语义同槽 | 仅在有真实 embedder 时使用 |
| protected/multi-valued guard | 家人、同事、多个项目等可多值 | 不误删可并存事实 |
| ambiguous LLM adjudication | 规则无法确定 | 可选 LLM 判断 |

冲突后的数据不变量：

```text
old.invalid_at = new.valid_at
old.expired_at = now
new.supersedes = old.id
old.provenance 保留
new.provenance 保留
graph relation for old fact 被 invalidate
```

### 5.3 图谱投影层

`engram/consolidate/graph_builder.py::GraphBuilder` 把适合图谱表达的事实投影成 Entity/Relation。

| 输入 fact | 图谱动作 |
| --- | --- |
| `self lives_in Beijing` | upsert entity `self` 和 `Beijing`，增加 `lives_in` relation |
| `sister works_at Acme` | upsert `sister` 和 `Acme`，增加 `works_at` relation |
| `procedure/how_to/routine` | 默认不投影为对象节点，留在 procedural memory |
| `decision/finding/lesson/open_question` | 同上，不投影。结论的宾语是整句话、主语是 session id，建边会把整句话 upsert 成实体、每个 session 造一个孤立节点，并在体检里伪造出 `orphan_entity` |

图谱主要支持：

1. multi-hop planner，例如“我同事的公司在哪里”。
2. graph proximity scoring，让与 query 实体邻近的 fact 加分。
3. graph API/UI，让用户看到实体关系。
4. relation invalidation，让旧事实失效时图谱边也随之失效。

## 6. 存储与持久化

Engram 的 core 接口在 `engram/store/base.py`，默认实现是内存 store，可选后端在 extras 中扩展。

| Store | 默认实现 | 保存什么 | 读路径用途 |
| --- | --- | --- | --- |
| `episodes_doc` | `InMemoryDocStore` | 原始 Episode | raw chunks、session report、provenance |
| `episodes_vec` | `InMemoryVectorStore` | Episode embedding | raw retrieval、detail chunks |
| `fact_store` | `InMemoryVectorStore` | hot live/superseded facts | hybrid retrieval 主体 |
| `cold_store` | `InMemoryVectorStore` | 被分页的 cold facts | 大规模时补召回 |
| `summary_vec` | `InMemoryVectorStore` | session summaries | summary fallback、context blocks |
| `graph` | `InMemoryGraphStore` | entities/relations | multi-hop、graph proximity |
| `working_mem` | list/state | WorkingMemory | session context |
| `conflicts` | list/state | Conflict | 用户确认 |

持久化在 `engram/store/persist.py`：

```text
manifest.json
episodes.jsonl
facts.jsonl
entities.jsonl
relations.jsonl
working.jsonl
conflicts.jsonl
```

持久化约束：

1. embedder id/dim 会写入 manifest，避免向量维度不兼容。
2. `Memory.save(path)` 只保存状态，不保存 LLM/embedder 对象本身。
3. `Memory.open(path, **kwargs)` 用当前传入的后端能力恢复 store。
4. `MemoryService` 按 user/namespace 隔离路径，并用 file lock 避免并发写坏。

## 7. 读取链路总览

读取有三个主要入口：

| 入口 | 函数 | 返回 | 用途 |
| --- | --- | --- | --- |
| 直接搜索 | `Memory.search` | `SearchResult` | 简单 API，能返回 top facts 和 answer |
| 上下文装配 | `Memory.lean_context` | context string | benchmark/headline 主路径，给 answerer 读 |
| 兼容上下文 | `Memory.context_for` | context string | 更老/更通用的 context builder |

服务层 `MemoryService.recall` 会根据参数调用 `lean_context` 或 `search`，HTTP 和 MCP 最终也走这些入口。

### 7.1 `lean_context` 是当前主战场

`lean_context` 的目标不是直接回答，而是给下游 answerer/judge 组装一份高信噪比证据包。

```mermaid
flowchart TD
    Q["query"] --> N["plan_evidence\n识别问题形态"]
    N --> SQ["subqueries\naggregation / multi-hop / exact lookup"]
    SQ --> F1["HybridRetriever.retrieve\nfacts hot store"]
    F1 --> COLD["cold fallback\npage back if needed"]
    F1 --> RER["optional rerank"]
    RER --> FACT["FACTS block"]
    N --> CUR["CURRENT STATE block"]
    N --> PREF["PREFERENCE block"]
    N --> HIST["HISTORY / EVOLUTION block"]
    N --> PROC["PROCEDURAL block"]
    N --> GP["GRAPH PATHS block"]
    N --> AGG["AGGREGATION CANDIDATES block"]
    F1 --> PROV["PROVENANCE RAW block"]
    Q --> RAW["retrieve_episodes\nraw detail chunks"]
    Q --> SUM["retrieve_summaries\nsession summaries"]
    FACT --> B["evidence budget"]
    CUR --> B
    PREF --> B
    HIST --> B
    PROC --> B
    GP --> B
    AGG --> B
    PROV --> B
    RAW --> B
    SUM --> B
    B --> CTX["final context"]
```

### 7.2 Evidence planner

`engram/retrieve/evidence.py::plan_evidence` 先判断问题需要哪类证据。

| 识别类型 | 典型问题 | 会触发的证据 |
| --- | --- | --- |
| exact lookup | “我妹妹住哪里” | facts + graph + raw |
| current state | “我现在的地址是什么” | slot head/current-state block |
| temporal/history | “我以前喜欢什么” | supersedes chain/history block |
| aggregation | “我总共花了多少钱” | subqueries + aggregation candidates + raw chunks |
| duration | “我练了多久” | duration block |
| preference | “我喜欢什么咖啡” | preference facts/profile |
| procedural | “我说过要怎么部署” | procedural memory |
| multi-hop | “我同事的公司在哪里” | planner subqueries + graph paths |
| abstention-sensitive | “有没有证据证明...” | 更谨慎的 abstention |

规划结果会影响：

1. 检索子查询数量。
2. `n_facts`、`n_summaries`、`n_chunks` 预算。
3. 是否启用 agentic/cascade/raw/detail/provenance。
4. evidence block 的优先级和裁剪方式。

### 7.3 Hybrid retrieval

`engram/retrieve/hybrid.py::HybridRetriever` 是 fact 检索核心。

```text
score(item | query)
  = semantic similarity
  + lexical/BM25 evidence
  + graph proximity
  + recency prior
  + salience prior
  + type weights
```

注意：recency 和 salience 是 prior，不应该伪装成证据。当前架构原则要求“没有 lexical/semantic/graph 命中的项不能只靠 prior 被推上来”。

| 信号 | 代码位置 | 作用 |
| --- | --- | --- |
| dense semantic | `fact_store.search`, embedder | 召回语义相近事实 |
| lexical/BM25 | `engram/retrieve/lexical.py` | 精确词、日期、名称匹配 |
| graph proximity | `_graph_scores` | 根据实体 n-hop 邻近度加权 |
| relation relevance | `graph_relation_relevance` | query 与 relation predicate 对齐 |
| self/entity alias anchor | `query_entity_ids` | 把 “my/me/I/别名” 锚到用户实体 |
| negative constraints | `graph_exclusion_zone` | 避免“不包括 X”的实体污染 |
| slot heads | `_current_slot_heads` | 单值属性优先当前事实 |
| weighted RRF | `engram/retrieve/fusion.py` | 融合多路排名 |

### 7.4 Raw evidence fusion

这是 Engram 近期最重要的 load-bearing 发现：facts-only 会损失细节，必须把原始会话 chunks 补回来。

Raw evidence 来源：

| 来源 | 函数 | 用途 |
| --- | --- | --- |
| query 直接检索 Episode | `retrieve_episodes` | 找原始细节 |
| fact provenance | `_provenance_detail_chunks` | 命中 fact 后回到源会话补细节 |
| chain provenance | `_chain_facts_for_seeds` -> `_provenance_detail_chunks` | previous-value / current-vs-past 问题中，把 `supersedes` 链上的旧事实来源也纳入 raw chunk promotion |
| provenance raw block | `_provenance_raw_block` | 给 answerer 看事实来源上下文 |
| session summaries | `retrieve_summaries` | raw 太长时给 source-backed 摘要 |
| aggregation raw episodes | `_aggregation_block` | 数值/列表问题从源文本抽候选 |

当前原则：

1. Facts 给结构和 current-state。
2. Raw chunks 给细节和完整句子。
3. Summary 是补充，不替代 raw。
4. Provenance 让 answerer 能看到证据来自哪段会话。

### 7.5 Multi-hop 与图路径

`engram/retrieve/planner.py::MultiHopPlanner` 先做确定性链路推理：

```mermaid
flowchart LR
    Q["multi-hop query"] --> A["anchor entity\nself / user / explicit entity"]
    A --> P["ordered predicates\nfamily -> works_at -> located_in 等"]
    P --> W["graph walk\nneighbors filtered by as_of"]
    W --> C["constraints\nlocation/project filters"]
    C --> R["PlanResult\nanswer + facts + chain"]
```

`lean_context` 还会通过 `_graph_paths_block` 把相关 graph path 放进 context，帮助 answerer 处理多跳问题。

下一阶段重点是把 graph proximity 和 planner 从“可用”推进到“强项”，尤其是 multi-session 和多 bridge entity 问题。

### 7.6 Temporal / history / as-of

时间链路由三部分组成：

| 能力 | 函数 | 数据来源 |
| --- | --- | --- |
| 当前值 | `_current_state_block` | live facts + slot heads |
| 历史值 | `_history_block`, `_fact_evolution_block` | `supersedes` chain |
| as-of 查询 | `Memory.as_of`, temporal filters | `Fact.is_live(as_of)`, graph neighbors as-of |

典型问题：

| 问题 | 需要的证据 |
| --- | --- |
| “我现在住哪里” | current live fact |
| “我之前住哪里” | invalidated old fact |
| “我什么时候改了偏好” | supersedes chain + source timestamps |
| “在某天我们认为 X 是什么” | valid time + transaction time 过滤 |

### 7.7 Aggregation evidence

`engram/retrieve/aggregate.py` 负责 count/sum/money/hour/page 等聚合候选。

流程：

1. `plan_evidence` 识别 aggregation 问题。
2. 生成高召回 subqueries，例如把 “how many” 扩成相关动作/对象查询。
3. 从 facts、episodes、summaries 中抽 `AggregationCandidate`。
4. 对月份等题面约束做 local context filter。
5. 渲染 `AGGREGATION CANDIDATES` 表，交给 answerer。

近期 PR 已经连续优化：

| 开关 | 作用 |
| --- | --- |
| `numeric_aggregation_candidates` | 抽金额、小时、页数等数值候选 |
| `aggregation_recall_expansion` | 聚合问题增加高召回子查询 |
| `aggregation_constraint_filter` | 用题面月份等约束标记 EXCLUDE |

## 8. 直接搜索路径

`Memory.search` 是较轻的直接回答入口，流程和 `lean_context` 不完全相同。

```mermaid
flowchart TD
    Q["query"] --> MHP["try MultiHopPlanner"]
    MHP -->|hit| ANS["return chain answer"]
    MHP -->|miss| HIST["try natural history query"]
    HIST -->|hit| ANS
    HIST -->|miss| PROC["try procedural fallback"]
    PROC -->|hit| ANS
    PROC -->|miss| HR["HybridRetriever facts"]
    HR --> COLD["cold retrieval"]
    COLD --> SUM["summary fallback"]
    SUM --> AB["abstention gate"]
    AB --> RES["SearchResult"]
```

适用理解：

1. `search` 适合简单 SDK 查询。
2. `lean_context` 是 benchmark/headline 的主路径，因为它能把多类证据一起交给 answerer。
3. `as_of` 是 `search` 的时间过滤包装。

## 9. 配置开关与算法影响面

所有核心开关在 `engram/config.py::Config`。任何新增开关都必须能被 eval harness ablate。

| 开关 | 默认 | 影响层 | 作用 |
| --- | --- | --- | --- |
| `w_sem`, `w_lex`, `w_graph`, `w_rec`, `w_sal` | numeric | Hybrid retrieval | 检索融合权重 |
| `top_k`, `candidate_k`, `rrf_k` | numeric | Retrieval | 候选池和 RRF 控制 |
| `max_hops` | numeric | Graph | 图扩展跳数 |
| `abstain_threshold` | numeric | Search | 证据不足时拒答 |
| `evidence_planner` | true | Read path | 按问题形态组织证据 |
| `evidence_budgeting` | true | Context packing | 按证据类型优先级裁剪 |
| `explicit_preference_extraction` | true | Extraction | 显式偏好事实抽取 |
| `preference_object_filter` | true | Extraction precision | 过滤弱对象偏好 |
| `preference_object_normalization` | true | Extraction canonicalization | 规范化偏好对象 |
| `preference_reversal_extraction` | true | Conflict/history | 抽取偏好反转并触发 supersedes |
| `procedural_extraction` | true | Extraction | 从 runbook/how-to 抽过程事实 |
| `procedural_memory` | true | Read path | 过程记忆独立读层 |
| `summary_fallback` | true | Search/read fallback | fact miss 时查 source-backed summaries |
| `chain_evidence` | true | Temporal/history + Raw evidence fusion | 展开 bounded supersedes chain，并让 chain facts 可作为 provenance raw chunk promotion 的种子 |
| `temporal_history_queries` | true | Temporal | 自然语言历史问题 |
| `provenance_chunk_promotion` | true | Raw evidence fusion | fact 命中后提升源 Episode chunk |
| `provenance_evidence` | true | Context | 带来源证据块 |
| `numeric_aggregation_candidates` | true | Aggregation | 数值候选表 |
| `aggregation_recall_expansion` | true | Evidence planner | 聚合高召回子查询 |
| `aggregation_constraint_filter` | true | Aggregation precision | 本地题面约束过滤 |
| `graph_proximity` | true | Hybrid retrieval | 图邻近度检索 |
| `graph_relation_awareness` | true | Graph scoring | relation 与 query 对齐 |
| `graph_path_reinforcement` | true | Graph scoring | path hit 强化 |
| `graph_self_anchor` | true | Entity anchoring | self/my/I 锚点 |
| `graph_entity_alias_anchor` | true | Entity anchoring | alias 锚点 |
| `graph_negative_constraints` | true | Graph filtering | 负约束排除 |
| `planner_location_chains` | true | Multi-hop planner | 地点链路 |
| `planner_project_chains` | true | Multi-hop planner | 项目链路 |
| `session_outcomes` | true | System-2 / 会话生命周期 | `close_session` 时蒸馏会话结论。它是唯一一个**每次关会话花一次 LLM 调用**的默认开启项：`ENGRAM_SESSION_OUTCOMES=0` 是运维强制开关（在 `close_session` 里覆盖请求体，`outcomes: true` 也无法解除）；未配置 `ENGRAM_LLM` 时该分支不执行，zero-setup 不受影响 |

验收规则：

1. 新增开关必须在 `eval/bench.py::engram_config` 里能关闭。`session_outcomes` 是这条规则的显式例外：`eval/` 全目录不调用 `close_session`（grep 0 命中），harness 根本走不到这条路径，因此它既不可能移动已发布数字，也没有可 ablate 的读路径分支；验收证据只能是单测，不能是 benchmark 分数（Bet D：不可复现的分数不许报）。
2. 新增算法路径必须有目标单测或离线 ablation。
3. 影响 read path/fusion 的改动必须留下真实 benchmark 切片日志。
4. 准备影响公开数字时，必须跑完整或明确标注探索，不允许只凭小样本宣传。

## 10. 服务层与产品入口

`engram/service.py::MemoryService` 是多租户服务核心。

| 能力 | 服务函数 | HTTP/MCP 对应 |
| --- | --- | --- |
| 记住消息 | `remember` | `/v1/remember`, MCP remember |
| 批量导入 | `import_` | `/v1/import`（`consolidate: Optional[bool] = None`：`null` 对普通来源等于 `true`；对 `metadata.source == "agent_session"` 的会话，只有 `true` **且**服务端有 LLM 才逐轮抽取，否则存储+摘要并盖 `consolidated=True`/`metadata.extraction="outcomes_only"`，永不进 RuleExtractor；响应新增 `facts_deferred` 与 `deferred_reason: outcomes_only \| no_llm \| null`） |
| 回忆 | `recall` | `/v1/recall`, MCP recall/search |
| 用户事实增删改 | `add_fact`, `update_fact`, `delete_fact` | fact APIs |
| 记忆体检 | `audit` | `GET /v1/audit`, MCP `engram_audit`（只读；逐条发现 + 按槽分组的 `slot_overflow` + 库级的 `embedder_blind`：`MemoryService._embedder_blindness` 统计 live 事实 `text` ∪ 最新 2000 条 episode `content` 中非空白字符里 ASCII 字母数字占比 <50% 的条目，`checked>=10` 且比例 ≥20% 且 embedder 为 `HashingEmbedder`（`exact=true`）或模型名含 `-en-` 的 `SentenceTransformerEmbedder`（`exact=false`）时报一条，附 `migrate` 命令） |
| 清空单值槽 | `clear_slot` | `POST /v1/facts/clear-slot`（**不可逆**；仅 HTTP，MCP 未暴露） |
| focus/policy | `set_focus`, `set_policy` | focus/policy APIs |
| working memory | `add_working`, `working_memory`, `clear_working` | working APIs |
| 冲突处理 | `conflicts`, `resolve_conflict` | conflicts APIs |
| 会话收尾 | `close_session`, `session_report`, `sessions` | session APIs |
| 图谱查看 | `graph` | graph API |
| 导出/统计 | `export`, `stats`, `memories` | export/stats APIs（`stats` 新增派生块 `feed: {last_fed_at, last_fed_at_h, sessions, conclusions}`：按 `metadata.source == "agent_session"` 的 episode 算，不持久化；`agent_status` 透传同一块，并在 embedder 失明时追加一条 next action） |
| 会话喂入调度 | `engram/connectors/watch.py`（`run_once`）+ `engram/connectors/watch_install.py` | 控制台脚本 `engram-watch`：`--once/--every DUR` 跑 tick，`--install/--uninstall/--status` 管 launchd（`~/Library/LaunchAgents/<label>.plist`）或 systemd --user 定时器，cron 只打印行并写 key 文件；wire payload 每会话带 `metadata.source=agent_session` 与会话级 `event_time`，默认不传 `consolidate`；状态文件 `~/.engram/watch_state.json`（`seen`/`close_failures`/`target`/`last_result`），只有全部会话 close 成功（或第 3 次失败）才标 seen；`flock` 防重叠；服务器不可达退出码 75 且状态不动；安装前置检查目标解释器能在干净环境导入本模块 |

服务层职责：

1. API key 解析为稳定 tenant_id；生产无凭据时失败关闭。
2. tenant_id 通过“可读前缀 + 原始 UTF-8 SHA-256 摘要”映射到数据根目录直接子项，避免路径穿越和字符过滤碰撞。
3. 仅对完全安全、未被旧 sanitizer 改写的历史 ID 回退读取旧目录/pickle。
4. 删除前重新验证真实路径，绝不删除数据根目录、父目录或其他租户。
5. 懒加载 Memory，并用 LRU 控制 hot users。
6. 读写锁和文件锁避免同租户并发写坏。
7. 自动保存到用户数据目录。
8. 给 HTTP/MCP/TypeScript SDK 提供稳定管理面。
9. `clear_slot` 是 `delete_fact` 之外的第二条右删路径，写在这里是因为它是全仓唯一的**批量**硬删除：
   它只删某个 `(subject, predicate)` 槽上的 **live** 事实（显式跳过 supersedes 历史，见第 16 节不变量 1），
   删除集与 `audit()` 的分组集必须描述同一批行——两侧都对 `user_id` 走 `resolver.resolve`，否则
   `expect_count` 这个乐观并发守卫会在两个不同人群之间比大小、放行一次删错对象的操作。

### 10.0 控制台浏览链路（2026-10-29）

历史部署：10月29日管理面发布为 `console-20261029-684b334d59c7`，当时保留旧核心导入默认值。10月30日六项产品发布已取代该版本，并部署稳定HEAD的None导入分流和来源metadata；精确范围及当前模型限制见下节10.1和 `deploy/releases/product-20261030-d64e86214b92/`。

控制台从概览最近会话进入会话浏览器；`GET /v1/sessions` 在搜索之后计算 summary，再按 `status`（pending / with_facts / working）筛选与 `sort` 排序，最后使用 limit/offset 分页。事实 provenance 以 episode→session 反向映射统计，避免逐条事实遍历所有会话。

`GET /v1/memories` 增加 session_id 精确关联原文与对应事实，category/source 精确筛选，newest/oldest/salience 排序；fact_facets 在权限、事实类型、状态、搜索及会话筛选后生成。原文与事实分别使用 offset 翻页，不再依赖不断扩大 limit。旧调用默认行为保持。

`GET /v1/facts/{fact_id}/sources` 从当前租户热/冷事实存储定位事实，再按 provenance ID 直接读取 episode；不再下载最近 200 条原文后匹配。默认隐藏原文，用户明确展开时传 include_sensitive=true；返回分页和 missing_count。其它租户与不存在的来源均不暴露正文或元数据。来源可以跳转到对应会话。

React Query 查询键覆盖账号、事实、分页与敏感显示条件；写入和关闭会话刷新会话索引、报告、工作记忆和状态。关闭结果仅在 outcomes_status=completed 时显示提炼完成，其它状态显示未提炼或失败。以上均属于管理面，不改变 recall、多跳排序、事实生命周期或持久化格式。

### 10.1 商业自托管请求与落盘数据流

```mermaid
flowchart LR
    C["Client"] --> G["TLS Proxy / Gateway"]
    G --> LIM["Request size + field bounds"]
    LIM --> KEY["Constant-time Bearer match"]
    KEY --> T["Stable tenant_id"]
    T --> D["prefix--sha256 digest directory"]
    D --> LOCK["thread lock + file lock"]
    LOCK --> MEM["Memory.open / operation / save"]
    MEM --> JSONL["manifest + JSONL collections"]
```

| 环节 | 0.1.0 规则 | 失败行为 |
| --- | --- | --- |
| 鉴权配置 | `tenant:key`；同租户可多 key；同 key 不可多租户 | 配置歧义时业务 503、`/ready` 503 |
| 开放模式 | 仅显式 `ENGRAM_OPEN=1`；匿名还需第二个显式开关 | 默认所有 `/v1/*` 返回 401 |
| 请求体 | 默认 2 MiB，可配置正整数；同时校验声明长度并按实际流式字节计数，常用字符串与 `n_chunks` 另有字段边界 | 413/422，省略或伪造 `Content-Length` 也会在进入记忆写入前终止 |
| 命名空间目录 | 摘要决定唯一性，可读前缀只用于排障 | 路径不是数据根直接子项则拒绝 |
| 健康 | `/health` 是 liveness/诊断；`/ready` 是业务 readiness | 鉴权禁用、配置错误或目录不可写时 ready=false |
| 容器 | 非 root、只读根、cap drop、只写 `/data`、本机端口 | healthcheck 不通过，不接生产流量 |
| 发布 | 版本/许可/文档/证据/构建统一门禁 | 任一必需检查失败则不合并/不发布 |

这条链路没有改变 `Memory` 内部的抽取、冲突、图构建或检索算法。工程发布结果记录到
`results/commercial_release_0_1_0_validation.jsonl`，不能被当作算法效果提升证据。

### 10.1 持久产品管理层（2026-10-30）

`MemoryService` 现在组合 `ManagementStore`、`DistillationJobs`、`ModelManager` 和 `ConnectionTracker`。领域状态保存在数据目录 `.management.sqlite3`，既有 Episode/Fact/Graph JSONL 快照仍是记忆存储。SQLite 是标准库，无新增核心硬依赖。HTTP router 工厂注入当前服务与鉴权，不反向导入 app；新增界面共享原 Bearer request、账号隔离 Query key 和双语 UI。

```mermaid
flowchart LR
  UI[控制台] --> JOB[持久提炼任务]
  OLD[同步 close / MCP] --> JOB
  JOB --> CLOSE[原会话提炼实现 + 锁内任务守卫]
  UI --> ASK[冻结证据 → 回答 → 引用校验]
  ASK --> SRC[精确事实/原文 → 人工更正]
  UI --> REV[未决问题与完整体检队列]
  UI --> ADM[独立管理员模型配置/探测]
  UI --> PRE[选择范围 → 预览令牌 → 确认]
  PRE --> INTENT[持久删除意图]
  INTENT --> CLEAN[取消旧任务 + 清理记忆及派生状态]
  CLEAN --> STAGE[完整脱敏快照暂存 → 保存 → 完成]
  JOB --> DB[(租户隔离 SQLite)]
  ASK --> DB
  REV --> DB
  ADM --> DB
  INTENT --> DB
```

- 任务：pending/running/succeeded/failed；只有真实 `outcomes_status=completed` 且 ok 才成功。服务启动恢复 pending，孤立 running 标 interrupted。文件锁确认同机执行权，事务 CAS 阻止已遗忘任务复活。同步接口附加 job_id/status/reason，保留原字段。无跨主机 exactly-once 承诺。
- 问答：`/v1/ask` 只引用送入本次回答上下文的 ID。事实、原文、敏感开关与 as_of 一起约束证据读取；纠错或遗忘使旧引用失效。生成途中数据变化会丢弃旧上下文。原 `/v1/recall` 与评测读路径保留。
- Review：服务端筛选分页；问题解答关联检查同租户、有效结论和版本；体检忽略/处理与历史保存，来源变化自动重开。隐藏敏感内容时也隐藏相关处理备注。
- 管理：`ENGRAM_ADMIN_KEYS` 加当前业务身份保护模型配置。三角色独立继承/自定义/禁用；配置秘密不回显。来源页只陈述收到的入库/提炼与客户端上报事件，500 条事件保留，不推断在线状态。
- 遗忘：会话/来源/有限时间取交集；预览版本含原文、事实、工作记忆、review 和来源事件。共享来源事实整体删除；无完整谱系的自动事实、摘要、画像缓存、问题/体检记录按预览说明清理。先写固定 ID 删除意图，再写完整脱敏暂存快照，再覆盖已有快照；重启时先从暂存恢复完整文件，后重放未完成意图。`get` 的同租户可重入写锁屏障覆盖 HTTP/MCP 的读入口，向量重建使用同一锁以避免重复 flock。完成后清除暂存和旧引用/预览。

边界验证和命令：[六项产品统一验收](product-completion-validation-20261030.md)。六项产品层已部署为 `product-20261030-d64e86214b92`；配置切换会同步热内存的 `summarizer.llm`。稳定HEAD的memory/config/graph_builder只补必需兼容，不包含当前检索算法实验。兼容回归159 passed / 1 skipped，服务器实际运行时隔离API与公网页面回读通过。原有DeepSeek凭证经实际请求被拒绝，真实提炼/生成仍须更新有效凭证。[部署与回滚说明](../deploy/releases/product-20261030-d64e86214b92/README.zh-CN.md)。未改变基准日志或公开性能数字。


## 11. Eval harness 数据流

评测不是附属品，是架构的一部分。Engram 的所有算法主张都应能走 `eval/bench.py`。

```mermaid
flowchart TD
    DATA["benchmark item\nsessions + question + answer"] --> SYS["system.context(item)"]
    SYS --> ING["ingest messages"]
    ING --> EVI["retrieve evidence episodes\nplanner-aware"]
    EVI --> CON["consolidate_full\nfacts + summaries"]
    CON --> CTX["lean_context"]
    CTX --> ANS["answerer model"]
    ANS --> JUDGE["judge"]
    JUDGE --> LOG["JSONL row\nscore + tokens + latency + context"]
    LOG --> SUM["results table / ablation decision"]
```

主要系统：

| 系统 | 类 | 用途 |
| --- | --- | --- |
| `full_context` | `FullContextSystem` | 必须对照的完整上下文 baseline |
| `rag` | `RAGSystem` | 简单向量检索 baseline |
| `mem0`, `zep`, `hipporag` | adapter classes | 对外部风格系统做可复现近似对照 |
| `engram_full` | `EngramFullSystem` | 更完整上下文路径 |
| `engram_lean` | `EngramLeanSystem` | 当前 headline 主系统 |
| `engram_lean_no_*` | ablation classes | 验证某个模块是否真的有贡献 |

每条日志应至少让维护者追踪：

1. qid / category / system / backbone。
2. answer 与 judge 结果。
3. context token 数。
4. latency。
5. 失败/错误。
6. 复现实验命令。

## 12. 改动验收分层

用户已经明确要求：算法变动必须有真实数据验收，实验要保存下来。但每次小改动不一定跑完整 500。

| 改动范围 | 必做 | 建议数据规模 |
| --- | --- | --- |
| 文档-only | `git diff --check` | 不需要 benchmark |
| 局部抽取规则 | 目标单测 + `eval/ablate_features.py` | 小切片 + 相关 qid |
| evidence planner / fusion | 单测 + 真实 benchmark 切片 JSONL | 相关类别 20 到 50 条起 |
| read path 大改 | 单测 + ablation + full-context 对照 | 100 条或完整 500 |
| public number | validator + raw logs committed | 完整 benchmark |

标准命令入口：

```bash
pytest
python eval/ablate_features.py
python eval/bench.py --help
python eval/validate_results.py
```

## 13. 当前架构已优化区域

目前已经落地并有台账的方向：

| 方向 | 解决的架构问题 | 证据入口 |
| --- | --- | --- |
| preference extraction/filter/normalization/reversal | 让画像偏好更准，并能处理“不再喜欢” | `docs/architecture-optimization-map.zh-CN.md` |
| summary fallback | fact miss 时不直接丢失 session 层证据 | `results/summary_fallback_experiments.md` |
| provenance chunk promotion | 命中 fact 后回源 Episode 补 raw detail | `results/provenance_chunk_promotion_experiments.md` |
| chain provenance promotion | previous-value 问题中，`supersedes` 链上的旧事实来源也能提升为 raw detail chunk | `results/chain_provenance_promotion_experiments.md` |
| procedural memory/extraction | 把规则、流程、runbook 从普通语义事实中分层 | `results/procedural_memory_experiments.md` |
| numeric aggregation candidates | 对金额/页数/小时等聚合问题给结构化候选 | `results/numeric_aggregation_candidates_experiments.md` |
| aggregation recall expansion | 提升聚合问题 raw/fact 召回 | `results/aggregation_recall_expansion_experiments.md` |
| aggregation constraint filter | 用题面月份等约束减少错误候选 | `results/aggregation_constraint_filter_experiments.md` |

本表只给方向。完整日期、PR、验收日志在 `docs/architecture-optimization-map.zh-CN.md`。

## 14. 下一阶段架构优化计划

按当前规划，不散打，优先级如下：

| 优先级 | 方向 | 主要代码 | 为什么是下一步 |
| --- | --- | --- | --- |
| P0 | Raw evidence fusion hardening | `Memory.lean_context`, `_provenance_detail_chunks`, `retrieve_episodes` | facts-only 已被真实数据证明不够；已开始把 chain facts 接入 raw promotion，下一步继续类型化和去重 |
| P0 | Chain-aware retrieval | `_chain_facts_for_seeds`, `_fact_evolution_block`, `HybridRetriever` | knowledge-update/current-vs-past 是 Engram 的差异化；下一步扩展多段演化链和 profile-level chain |
| P1 | Graph proximity / multi-hop retriever | `HybridRetriever._graph_scores`, `MultiHopPlanner`, `_graph_paths_block` | multi-hop/multi-session 是长期记忆系统最难类别 |
| P1 | Temporal interval reasoning | temporal/history blocks, aggregation/duration | duration 和区间问题仍需要更强结构化 |
| P2 | Runtime profiles | `Config`, `eval/bench.py` | 让用户按 lite/standard/graph 选择可测 tradeoff |

每一步都必须：

1. 在 `Config` 中可开关。
2. 在 `eval/bench.py` 中可 ablate。
3. 在 `results/` 留下实验日志。
4. 更新 `docs/architecture-optimization-map.zh-CN.md`。
5. 如果改动数据流、生命周期、服务接口或对象关系，同步更新本文。

## 15. 代码定位索引

| 问题 | 看哪里 |
| --- | --- |
| 一条消息怎么写进去 | `engram/memory.py::add`, `engram/ingest/` |
| 为什么 raw Episode 不能删 | `engram/types.py::Episode`, `AGENTS.md` mission |
| Fact 双时间轴在哪里 | `engram/types.py::Fact` |
| 冲突怎么变 supersedes | `engram/consolidate/conflict.py` |
| consolidation 主流程 | `engram/consolidate/engine.py::ConsolidationEngine.consolidate` |
| 图谱怎么建 | `engram/consolidate/graph_builder.py` |
| 会话结论怎么来的 | `engram/consolidate/outcomes.py`, `engram/service.py::MemoryService.close_session` |
| 记忆体检规则在哪 | `engram/service.py::MemoryService.audit`（`slot_overflow` 的边界是 `structured._BASIC` 减 `_MULTI_VALUED_FIELDS`） |
| 批量硬删除在哪 | `engram/service.py::MemoryService.clear_slot`, `engram/server/app.py::clear_slot` |
| 问题怎么分类 | `engram/retrieve/evidence.py::plan_evidence` |
| 多信号检索 | `engram/retrieve/hybrid.py::HybridRetriever.retrieve` |
| 多跳规划 | `engram/retrieve/planner.py::MultiHopPlanner` |
| 聚合候选 | `engram/retrieve/aggregate.py` |
| context 怎么拼 | `engram/memory.py::lean_context` |
| direct search | `engram/memory.py::search` |
| as-of/history | `engram/memory.py::as_of`, `_history_block`, `_fact_evolution_block` |
| raw chunks | `engram/memory.py::retrieve_episodes`, `_provenance_detail_chunks` |
| summary | `summarize_episodes`, `retrieve_summaries` |
| 服务层 | `engram/service.py::MemoryService` |
| HTTP API | `engram/server/app.py` |
| MCP tools | `engram/mcp/server.py` |
| 持久化格式 | `engram/store/persist.py` |
| 命名空间安全映射 | `engram/service.py::_safe_user`, `_contained_child`, `_legacy_paths` |
| 容器与单节点部署 | `Dockerfile`, `deploy/docker-compose.yml`, `deploy/engram.service` |
| 版本与发布门禁 | `engram/__init__.py::__version__`, `scripts/check_release.py` |
| benchmark | `eval/bench.py` |

## 16. 架构不变量

这些是后续 AI 改代码不能破坏的底线：

1. 不删除 contradicted facts，必须非破坏性失效。用户主动行使删除权的两条路径（`delete_fact` 单条、
   `clear_slot` 按槽）只作用于 live 事实，不得把 supersedes 链上的历史一起抹掉。
2. 不把 facts-only 当成默认 QA 主路径。
3. 不让 LLM 成为 zero-setup 必需依赖。
4. 不让 recency/salience 这种 prior 单独伪装成证据。
5. 不让 benchmark 分支读取数据集标签做投机。
6. 不发布没有 raw JSONL 的数字。
7. 不把 ephemeral/working memory 静默写成长期画像。
8. 不新增不可 ablate 的算法路径。
9. 不在公开文案里使用未经可复现验证的 “SOTA/#1/1M” 等主张。
10. 不把原始 tenant/user 文本直接拼进文件路径；删除目标必须是数据根目录的已验证子项。
11. 生产 HTTP 服务不默认开启 open/anonymous；liveness 不能替代 readiness。

## 17. 以后如何维护这份报告

以后做改动时按这个规则维护：

| 改动类型 | 必改文档 |
| --- | --- |
| 新增算法开关、实验、PR | `docs/architecture-optimization-map.zh-CN.md` |
| 改写写入/整理/读取数据流 | 本文 |
| 新增数据对象或 store | 本文第 3、6、15 节 |
| 新增服务/API/MCP 能力 | 本文第 10、15 节 |
| 修改鉴权、租户路径、部署或发布门禁 | 本文第 10.1、15、16 节 + `docs/commercial-release-0.1.0.zh-CN.md` |
| 新增 benchmark 系统或 ablation | 本文第 11、12 节 |
| 改公开数字 | `RESULTS.md`, `README.md`, `README.zh-CN.md`, 对应 `results/*.jsonl` |

这份报告的定位是“完整说明书”。`architecture-optimization-map.zh-CN.md` 的定位是“变更台账和当前驾驶舱”。
两份文档一起，才能让项目负责人看到：当前架构是什么、AI 具体改了哪里、改动有没有真实验收。
