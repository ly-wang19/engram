# Engram 架构优化地图

最后更新：2026-12-14

用途：这是给项目负责人和后续 AI/人类贡献者看的本地中文驾驶舱。它回答四个问题：

1. Engram 的记忆架构现在分几层。
2. 最近的 AI 改动落在架构的哪个位置。
3. 每个优化解决了什么问题，验收数据在哪里。
4. 下一步按计划应该优化哪个模块。

这不是公开营销稿。任何对外性能主张仍以 `RESULTS.md`、`README.md`、`README.zh-CN.md`
和已提交的 `results/*.jsonl` 原始日志为准。

## 2026-12-15：v0.2.1 全量 500 题 LongMemEval_S 正式基线验收通过

- **全量 500 题端到端 QA 验收（`results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl`）**：在 `v0.2.1`（`b9abd90f`）默认读路径上跑完 LongMemEval_S 全集 500 题（`volcano:doubao-seed-2-0-pro-260215` 作答 + `volcano:deepseek-v4.1-flash` 抽取与官方判分，`--reasoning --persona`，0/500 报错）：
  - **总分**：`engram_lean` **86.0%（430/500）** vs `full_context` **79.0%（395/500）**，**+7.0 分**（McNemar `p = 0.0003`，95% 置信区间 `[+3.4, +10.6]`，63 胜 vs 28 负）；
  - **上下文压缩**：平均 `8,364` vs `79,241` 词（**缩小 9.5×**）；
  - **全部 7 个官方类目全胜或打平（0 类回退）**：`knowledge-update` **97.2%**（+2.8）、`single-session-assistant` **96.4%**（0.0）、`single-session-user` **95.3%**（+9.4）、`abstention` **86.7%**（0.0）、`temporal-reasoning` **83.5%**（+9.5）、`multi-session` **78.5%**（+5.8）、`single-session-preference` **60.0%**（+26.7）。
- **复现工程保护（`engram/llm/providers.py`）**：为火山方舟（`volcano:` / `ark:` / `doubao:`）新增 `ENGRAM_ARK_THINKING=disabled` 开关与 `max_tokens <= 64` 自动禁用 thinking 保护，防止 8-token 判分调用被 `reasoning_content` 占满返回空正文，确保 `RESULTS.md` 给出的复现命令开箱即用。
- **30 题 3 臂实测确认**：在同主干火山方舟 30 题三大难类目对照中，`v0.2.1` 默认读路径取得 **93.3%**（`v0.2.0` 90.0%、`full_context` 80.0%），而叠加 `+focused_excerpts,+update_recency_anchor,+packing_summary_fallback` 降为 86.7%（3.6k 摘录在 60k 预算下挤占摘要），实证维持三个 opt-in 开关默认 `False` 完全正确。

## 2026-12-14：v0.2.1 读路径精度迭代（相关性优先摘要装配、轮次分组微摘录与极值/时间子查询）

- **相关性优先的按时间摘要选择**（`engram/memory.py::lean_context`）：修复 `SESSION SUMMARIES` 在 20+ 长摘要超出摘要预算上限时先按时间排序再从底部截断导致**较新且高相关性的黄金会话被静默裁掉**的根因——改为先按检索相关性顺序在摘要配额内保底选出子集，再将该子集按时间正序渲染，并剥离与 `[YYYY-MM-DD]` 前缀重复的 `- Date:` 冗余首行。
- **真实说话人轮次分组、数值证据加权与句中心微摘录**（`engram/retrieve/excerpts.py`、`engram/memory.py`）：修复 `_split_turns` 按 `\n` 切分导致 `assistant:` 回复内的多行项目符号脱离角色标记并污染 `FOCUSED SESSION EXCERPTS` 的缺陷；第一人称事实查询对 `user:` 轮次加权（2.5×）并压低多行 `assistant:` 建议列表（0.25×），对金额/数量/时间/极值查询引入数值证据加分与按命中句为中心的窗口裁剪，并将 `need.subqueries` 检索到的会话并入摘录候选池。
- **极值比较聚合、多事件/年龄时间子查询与聚合表正序渲染**（`engram/retrieve/evidence.py`、`engram/retrieve/aggregate.py`、`engram/memory.py`）：极值比较问法（`the most` / `highest` / `cheapest` 等）触发聚合证据；多事件排序/间隔与“某事件时多少岁”问法拆解为分事件子查询；`AGGREGATION CANDIDATES` 与 `AGGREGATION EVIDENCE` 改为严格按时间由旧到新排序。
- **画像防覆盖与时间线去重**（`engram/memory.py`、`engram/consolidate/summarizer.py`）：非偏好类事实/聚合/时间查询将 `USER PROFILE:` 后置至主证据块之后，避免综合画像压过原始对话数字；`timeline=True`（非当前态查询）仅输出一份按时间正序的 `TIMELINE` 而不再与 `FACTS` 重复；收紧画像提示词禁止凭外部常识补写未出现数字。
- **验收数据（60 题三难类目：30 开发切片 pinned 抽取 + 30 严格不相交留出，共 136 个黄金会话）**：
  - 默认读路径：黄金会话覆盖 `119/136`（87.5%）→ **`127/136`（93.4%，`+8 / -0` 零回退）**，同时平均上下文缩短 1,441 字符；
  - 启用 opt-in（`+focused_excerpts,+update_recency_anchor,+packing_summary_fallback`）：黄金原文轮次存活 `104/136`（76.5%）→ **`115/136`（84.6%，`+11 / -0` 零回退）**；
  - 30 题 `qwen-plus` / `qwen-max` 同条件 pinned QA 对照（`--reasoning --persona`）：`engram_lean` **83.3%** vs `full_context` **63.3%**（+20.0pp，token 压缩 9.1×），开启 `+focused_excerpts` 在 `multi-session` 取得 80% → 90% 净胜。三个 opt-in 开关仍保持默认 `False`，待完整 500 题 QA 复测后决定是否默认开启。

## 2026-12-14：v0.2.0 算法整合与读路径核心优化

- **亚线性读路径索引与多租户下推**（`engram/store/indexed.py`、`engram/store/lancedb_store.py`、`engram/store/memory_store.py`、`engram/retrieve/hybrid.py`、`engram/retrieve/lexical.py`）：合入有界候选检索（`bounded_candidates`，词法倒排 + 向量 + 图锚点并集并补全单值槽，使用全局 `CorpusStats` 保持 BM25 IDF 一致；池覆盖全量时与全扫描逐位等价）；LanceDB 将 `user_id` 提升为原生 Arrow 列并下推 `prefilter=True` 过滤（`eval/scaling.py` 本机 5k 行实测 `221.50ms → 13.09ms`，16.9× 加速）；图实体锚定改走 `entities_by_terms` 词项索引，否定约束前置 `_EXCLUSION_CUE_RE` 短路，避免常规查询全表扫实体。
- **分段交叉编码重排**（`engram/retrieve/rerank.py::rerank_long`、`engram/memory.py::retrieve_episodes`）：长会话按自然段落/句子切分（`rerank_segment_words=300`）后取最佳分段得分，消除 512-token 交叉编码器对 ~2000-token 会话的静默截断。
- **单调摘要保留的上下文装配回补**（`engram/memory.py::_pack_lean_blocks`）：修复 10 月 30 日 `context_replay_priority` 在小预算（32k/16k）下挤出既有摘要的缺陷——通过计算基线可见摘要的最长公共前缀边界插入回补行，且仅向已截断原文块的尾部借用配额、绝不截断基线已完整的原文块。在 467 题冻结真实 LongMemEval_S 样本（60 开发 + 407 留出）跨三档预算复测：60k 标注来源 `834 → 863`（+29/-0），32k `285 → 606`（+321/-0），16k `30 → 282`（+252/-0），**全三档预算 0 例来源丢失、0 例完整原文丢失**（`tests/test_focused_excerpts.py`、`tests/test_context_packing.py`）。仍保持 `packing_summary_fallback=False` 显式开关，待完整 QA 验收后决定是否默认开启。
- **查询聚焦微摘录与时近锚定状态演化**（`engram/retrieve/excerpts.py`、`engram/memory.py::lean_context`、`eval/bench.py`）：针对 `run500_v3` 错例中多会话漏数与 `knowledge-update` 旧值覆盖两类主根因，新增 opt-in `focused_excerpts`（从主查询 top-K 候选会话提取按 IDF 匹配的时间戳轮次摘录并按时间排序）与 `update_recency_anchor`（当前态查询保底最新相关会话并输出 `[EARLIER]` → `[LATEST]` 演进视图），已接入 `eval/bench.py --ablate +focused_excerpts,+update_recency_anchor,+packing_summary_fallback,+bounded_candidates` 供直接 A/B 消融。
- **CJK 双字分词与多人会话身份隔离**（`engram/util.py`、`engram/embed/hashing.py`、`engram/consolidate/llm_extractor.py`）：合入 `hashing-cjk2` 重叠二元组分词与 `content_term`（解决中文检索零区分度），以及多人对话中按发言人隔离别名的修复（避免双人/多人记录把次发言人事实折算到首发言人名下）。
- **包名与版本收束**：发行包名由撞车的 `engram-memory` 迁至独占名 `engram-temporal`（Python import 保持 `engram`），统一版本至 `0.2.0`，补齐 Windows CI 与自动发布工作流。

## 2026-10-31：嵌入宿主应用支持（中文、内存、Windows、Codex 引擎）

- 读取：分词对中日韩连续字输出重叠二元组（`util.tokenize`），`content_term` 取代各处 `len>2` 过滤（evidence/aggregate/conflict）。hashing 嵌入器身份改为 `hashing-cjk2`；旧 `HashingEmbedder` 库打开时只重嵌含中文的条目，其他嵌入器不一致仍拒绝。英文文本的切分与向量不变，公开基准不受影响。
- System-1 写入：agent_session 同一会话变长时原地替换旧 episode（id 不变，出处仍有效），不再每次新增一份；`Config.agent_session_max_chars`（嵌入默认 24000）只保留头 35%、尾 65% 窗口。摘要同样截到 24000 字。召回不再把全部原文拼成一个字符串来估算基线。
- 持久化：episodes.jsonl 改为追加写，只有删除或失效行超过四分之一时才重写；备份只覆盖要替换的文件，manifest 记录已提交字节数（`sizes.episodes`），读取时同 id 后一行生效。加载时同值浮点数共享一个对象。
- 平台：新增 `engram/filelock.py`（POSIX 用 fcntl，Windows 用 msvcrt），去掉 Windows 上的三处硬阻塞；CI 增加 windows-latest。
- 引擎与嵌入：`ENGRAM_LLM=codex` 交给宿主提供的 runner 执行（`llm/codex_llm.py`：全进程一次一个回合、每日上限、限流冷却、宿主忙时让路）；`python -m engram.embedded` 作为宿主托管的入口；watch 按 cwd 排除宿主代理会话线程，并支持 `CODEX_HOME`。

## 2026-10-30：异常恢复与完成标记的可靠性修复

- System-2：并行提炼与事实转换异常不再吞成空列表；进入事实写入阶段前失败则保留原文 pending，关闭任务返回失败，成功空结果仍能完成。此保证不覆盖冲突处理或图存储的全事务。
- 持久化：schema 1 与根目录 JSONL/manifest 保持兼容，新增 `.snapshot-backup/ready.json` 恢复标记。保存先备份旧集合并同步，全部替换完成后清除标记；load/save 共锁，重开会恢复未提交快照，恢复中断可重试。增加全量备份 I/O 和空间；旧版读取器回退前须由本版恢复未完成事务。
- System-1 采集：seen/close_deferred 记录尝试前文件大小，关闭期间增长的尾部保留在队列；显式关闭回执仅 `completed + ok=true` 认成功，缺字段旧协议兼容保留。
- [固定前后验证](reliability-validation-20261030.zh-CN.md)：25例在开工快照19失败/6通过，修复后25通过；完整离线878通过/1跳过，zero-setup通过。只证明已覆盖故障路径，不更新公开QA指标，也没有部署或恢复真实provider。

## 如何使用这组架构文档

本文件是“驾驶舱”：看最近改了哪一层、为什么改、验收日志在哪里、下一步按计划做什么。

完整工程说明书见
[`docs/engram-full-architecture-report.zh-CN.md`](engram-full-architecture-report.zh-CN.md)。那份报告更细，
覆盖从消息写入、Episode/Fact/Graph 生成、读路径证据规划、上下文装配、服务接口到 eval harness 的全链路数据流。

建议阅读顺序：

1. 先读完整报告，掌握整个系统的数据流和模块边界。
2. 再回到本文件，看最近 AI/人类具体改了哪些架构层。
3. 做算法 PR 前检查“当前重点区域”和“验收分层规则”。
4. 合并后把改动、日志和下一步影响写回本文件；如果改了数据流或对象生命周期，也同步更新完整报告。

## 2026-10-29—30：算法证据链与检索候选实验

- 变更层：评测策略与指标语义。`eval/bench.py` 的 `verify_retry` 移除标准答案可回答标签，只依据输出是否弃答触发一次扩展；不可答题上的错误重试同样接受裁判。新增结果元数据说明 `tok` 是空白分词数、`total_tokens` 尚未测量、`lat` 不含裁判。旧日志不改写；`eval/report.py` 明示context单位，未记录单位显示unrecorded，混合单位拒绝求平均，不再把字数自动称为tokens。
- 核验证据：`results/algorithm_baseline_20261029.json` 保留两份完整500题日志的哈希、正确数、上下文字数及延迟。已提交 v3 为422/500，对照394/500；更新的本地未提交 pinned main 为405/500，对照395/500。两者都是历史运行，不能当当前代码重新评分。
- 已验证测试：`tests/test_eval_retry_neutrality.py` 覆盖相同问题更换可回答标签仍执行相同重试、不可答题重试错误正常扣分、重试仍弃答保留原回答及关闭重试。
- 全量对照已完成：500题输入、470题计召回、30题弃答排除。k=4全部标注证据覆盖390→397，k=8为436→438；k=4检索p50为59.7→134.2ms。新增返回的dense池外gold会话为0，因此原“池外救回”机制未获支持。保留实验原型，不改生产默认；[完整结果与复现](algorithm-evidence-20261030.zh-CN.md)。

## 2026-10-30：上下文裁切后的摘要回补实验

- 变更层：读路径的最终 context 装配。原先按计划展示的 detail 集合提前去除摘要，但整个原文块可能被后续预算裁切，造成同一来源的原文与摘要都消失。
- 实现：`Memory._pack_lean_blocks` 接收已冻结的 blocks、证据需求和 detail episodes，统一三个预算出口。实验开关 `Config.packing_summary_fallback` 默认关闭；开启后只为未完整保留的原文补回既有摘要，仍受原字符预算限制。它不重新检索、不重新抽取，也不声称摘要必然包含答案。
- 评测：`eval/context_replay.py` 只读取现有模型缓存，缺失/损坏即整题无效；固定六类各 10 题和 60k/32k/16k 字符预算，同一冻结输入比较两臂。manifest 锁定数据、模型、选题及相关源码，纯装配重放不需要模型或 embedding。会话来源完整保留、短答案字面出现和真正 QA 正确分别报告。
- 机制回归：默认关闭时保持旧输出，严格预算、完整原文去重、标题挤占、同日期稳定排序及缓存吞错等均有回归。真实样本结果见 [证据保留实验](algorithm-context-evidence-20261030.zh-CN.md)。默认开启须另有完整 QA 证据。
- 实测决策：60 题有效、2,259 次缓存命中、0 缺失。core 中末尾回补无标注来源收益，不启用；诊断后新增的 eval-only `context_replay_priority.py` 前置既有回补摘要，60k 完整来源 98→99/100、全来源题数 58→59/60，32k 来源 37→74/100，16k 为 3→40/100，未观察到标注来源或短字面回退。第二候选保留待固定验证；这些不是 QA 分数，且开发依据来自同一批 60 题，尚需未参与诊断样本确认。
- 固定候选后续验证：新增 `context_replay_holdout.py` 锁定其余 410 题与候选/runner 指纹，算法不变。407 有效、3 缺缓存；60k 全来源题数 363→387/407、来源 736→764/786，未观察到主预算标注来源/短字面回退。32k/16k 分别有 13/7 题丢失原先完整保留的摘要来源，不能以净增掩盖。门槛为缓存不完整下证据不足，候选保持关闭；用户选择暂不恢复在线评测。[完整验证](algorithm-context-holdout-20261030.zh-CN.md)。

## 2026-10-30：控制台产品闭环与持久管理状态

- 服务层：新增纯 stdlib SQLite `ManagementStore`，按 namespace 隔离任务、证据引用、问题/体检处置、来源事件和遗忘操作。全局模型配置使用独立管理员授权；秘密只写 0600 数据文件、不回显。任务以 session 文件锁及事务状态转换去重，保留失败原因和重试历史；旧同步 close 接口复用同一任务引擎。
- 可核查问答：新增 `/v1/ask`，先冻结带 ID 的事实/原文证据集，再调用回答模型；拒绝未知引用、生成期间被修改/遗忘的证据。默认脱敏排除原文，用户关闭脱敏后启用事实与原文混合证据。保留原 recall/harness；本轮不作准确率或延迟收益声明。
- 人工反馈：未决问题关联最终结论、重开；体检遍历完整既有规则输出再筛选分页。处理状态及历史持久化，源版本变化重新待处理。修改后的共享缓存失效覆盖新页面。
- 数据生命周期：按会话/来源/时间预览遗忘，令牌绑定范围、租户、版本和有效期；确认后清理原文、相关冷热事实/图/工作记忆/引用/任务/同步事件。缺少完整谱系的摘要、画像缓存、问题与体检处置会重置，预览明示。持久意图和完整脱敏暂存快照处理逐文件保存中断，`get` 在返回数据前恢复；避免后台旧任务回写。
- 证据入口：[统一验收](product-completion-validation-20261030.md)、[提炼](product-jobs-20261030.md)、[证据和遗忘](product-evidence-forgetting-20261030.md)、[问题和体检](product-review-20261030.md)、[模型和接入](product-models-connections-20261030.md)。此批次已于10月30日部署为 `product-20261030-d64e86214b92`；模型配置同步更新热内存摘要器。兼容回归159 passed / 1 skipped、远端隔离API及公网浏览器检查通过；原有DeepSeek凭证失效，真实提炼/生成待更新凭证。[部署与回滚证据](../deploy/releases/product-20261030-d64e86214b92/README.zh-CN.md)。

## 总览图

一套核心，两条写入路径，两个兜底坐在缝上。左路是原设计的对话流；右路是 2026-09-01 新增的 agent 会话路径。
虚线是条件分支：只有在没有 LLM / 没有依赖时才走到兜底。跑分路径从不经过 `/v1/sessions/close`。
可视化版本：见对话中发布的「Engram 双路径架构图」artifact；本文件是单一事实源。

```mermaid
flowchart TD
  SRC_A["对话 / Agent 实时写入<br/>/v1/remember · engram_remember"]
  SRC_B["本机 agent 会话记录<br/>~/.claude/projects · ~/.codex/sessions<br/>3108 文件 · 16.5G"]

  S1["System-1 快写<br/>memory.py add() · <50ms · 无 LLM"]
  Q["异步整理队列"]
  EXT["逐轮抽取 · 每轮 1 次 LLM<br/>consolidate/llm_extractor.py"]
  RULE["RuleExtractor 兜底<br/>真实会话 12 轮 → 11 条垃圾"]

  PARSE["connectors/agent_sessions<br/>剥 thinking / tool_use · 密钥脱敏"]
  WATCH["connectors/watch<br/>静默 15 min 后批量 · launchd/systemd 每 30 min 一 tick · 幂等"]
  HOOK["connectors/session_hook<br/>Claude Code SessionEnd 即时喂<br/>1 次 /v1/import + 1 次 close · 目标不符即拒绝"]
  OUT["会话结论蒸馏 · 每会话 1 次 LLM<br/>consolidate/outcomes.py<br/>decision / finding / lesson / open_question"]

  CF["冲突检测 → 非破坏性失效<br/>conflict.py · supersedes 链"]
  GB["图谱投影<br/>graph_builder.py · 结论类谓词不建边"]
  CLS["classify → 敏感位 / 分类<br/>结论现在也过这一关"]

  CORE["Typed Memory · 双时间轴<br/>Episode · Fact(valid_at/invalid_at/supersedes/provenance)<br/>Entity · Relation · Summary · Working<br/>结论 = Fact 穿三元组外衣：subject=session_id"]
  EMB["Embedder<br/>multilingual 3/3 · bge-small 0/3（中文）"]
  HASH["HashingEmbedder 兜底<br/>中文区分度 0.000"]

  RECALL["recall · 证据规划 → 混合检索<br/>dense + BM25 + graph + recency + salience → RRF → as-of → 弃答门"]
  LIST["memories · kind=outcomes | attributes<br/>每条带 why（依据）"]
  AUDIT["audit · 逐条规则 + slot_overflow（按槽报一次）<br/>→ clear-slot：expect_count 必填 · 只删 live · 不碰 source=user"]

  CONSOLE["控制台<br/>总览（结论卡） · 会话结论 · 记忆体检 · 事实 · 图谱 · 时间线 …"]
  MCP["MCP · HTTP · TS SDK<br/>Claude Code / Codex 共用一份记忆"]
  BENCH["eval/bench.py · LongMemEval_S<br/>显式 --embedder bge-small · 英文<br/>历史v3：84.4% vs 78.8% full-context"]

  SRC_A --> S1
  S1 -->|"append Episode"| CORE
  S1 -.->|"enqueue"| Q
  Q --> EXT
  EXT -.->|"无 LLM 时"| RULE
  EXT --> CF
  RULE -.->|"污染"| CORE

  SRC_B --> PARSE --> WATCH
  SRC_B --> HOOK
  HOOK -->|"复用 watch.ingest"| WATCH
  HOOK -.->|"hook_claims.jsonl（唯一含路径的文件，0600）"| WATCH
  WATCH -->|"POST /v1/import"| CORE
  WATCH -->|"POST /v1/sessions/close"| OUT
  OUT --> CLS --> CORE
  CF --> GB --> CORE
  CF --> CORE

  CORE <-->|"embed / cosine"| EMB
  EMB -.->|"无依赖时"| HASH

  CORE --> RECALL
  CORE --> LIST
  CORE --> AUDIT
  AUDIT -->|"硬删一个槽"| CORE

  RECALL --> MCP
  RECALL --> CONSOLE
  LIST --> CONSOLE
  AUDIT --> CONSOLE
  RECALL -.-> BENCH

  classDef core fill:#DFF3F8,stroke:#1B9FBE,color:#0F2A33
  classDef new fill:#FBEFD8,stroke:#C9821A,color:#3A2A10
  classDef hazard fill:#FBE3E7,stroke:#C4485A,color:#3F1A22
  classDef eval fill:#ECEEF2,stroke:#6B6F7C,color:#2A2E38,stroke-dasharray:4 3
  class CORE,EMB core
  class SRC_B,PARSE,WATCH,HOOK,OUT,CLS,LIST,AUDIT,CONSOLE new
  class RULE,HASH hazard
  class BENCH eval
```

## 算法流程与承重参数

总览图画的是数据流；每个箱子里面怎么算，按代码归纳为五块。绘制版见「Engram 双路径架构图」artifact 图 2–6；本表是参数的事实源。

| 算法 | 代码 | 流程要点 | 承重参数（`config.py`） |
| --- | --- | --- | --- |
| **search() 决策级联** | `memory.py::search()` | 固定顺序先命中先返回：① 多跳规划（≥2 谓词 + 已知锚点，LLM 只能从本用户真实谓词/实体表选链，无 LLM 走关键词表）→ ② supersedes 历史链问题 → ③ 规程类问题 → ④ 混合检索。空则冷层→规程→摘要→弃答。命中后做答案类型对齐（问 id/日期就要求 object 长得像），再过弃答判定 | `top_k=5` · `max_hops=2` · `abstain_threshold=0.45`（无非泛化属性词重叠 且 最高语义 < 0.45 才弃答；只匹配实体名不算） |
| **五路信号融合** | `retrieve/hybrid.py` · `fusion.py` | 候选集三道过滤（live → 单值槽只留槽头 → 图排除区）；五路各自排名：sem（cosine × 类型倍率，仅真 embedder）、lex（BM25 + 日期词）、graph（≤2 跳、每跳 ×0.65、多路径累加、关系词加权）、rec（exp 衰减）、sal；加权 RRF 合并名次不合并分数 | `w_sem 1.0 · w_lex 0.6 · w_graph 0.8 · w_rec 0.3 · w_sal 0.25` · `rrf_k=60` · `recency_tau_days=45` · 类型倍率 1.25/1.15。**w_graph 勿降**：0.4 时 dev recall@15 +4.1 但全集 multi-session −23 |
| **上下文装配** | `retrieve/evidence.py` · `memory.py::lean_context()` | `plan_evidence` 纯规则判证据形态（聚合/时间/时长/偏好/当前/历史/规程/多跳/精确/弃答敏感），据此定各层预算与子问题；层序 persona → working → L1 事实 → L2 摘要（排除已作 detail 的会话）→ detail 原文（provenance 提升合并，上限 max(1,k//2)）→ 聚合原始表 → 时间线 → 硬顶 | `n_facts 8/0` · `n_summaries 12/6/0` · `n_chunks 2/1/0` · `char_budget=60000` · `provenance_chunk_promotion` |
| **冲突消解阶梯** | `consolidate/engine.py` · `conflict.py` | 抽取两阶段（raw_items 并发 4，facts_from 按时间序 → 身份注册可复现）；逐条按时间序 reconcile：① 同槽同宾语 dup → ② 用户权威 → ③ 偏好反转 → ④ 内容包含 → ⑤ 单值槽：精确槽 supersede；语义路径同主语异槽 cosine ≥ 阈值 supersede，模糊带才问 LLM。跳过：同 episode 共述、new 是 user 写的、old 更新。永不硬删，`supersedes` 指向被替换中最新的 | `sim_threshold=0.80` · `ambiguous_band=0.12` · 单值为默认（`MULTI_VALUED` 白名单累加） |
| **遗忘与强化** | `consolidate/decay.py` · `engine.py::_decay_sweep` | 检索命中 top1 → `reinforce`（access_count++、重置时钟、salience += boost）；每次 consolidate 末尾 sweep：非 durable 且从未被访问的事实 `salience = max(0.3, exp(−rate·days))` | `salience_decay_per_day=0.02` · 地板 0.3 · durable 谓词（likes/works_at/lives_in/…）免疫 |
| **会话结论蒸馏**（2026-09-01） | `consolidate/outcomes.py` | 窗口化头 35% + 尾 65%（结论在尾部）→ `<session>` 围栏防续写 → 1 次 LLM/会话 → 4 类 kind、15–400 字、前 120 字去重 → classify 敏感位 → 落成 Fact（subject=session_id） | `max_chars=24000` · `session_outcomes=True` · `ENGRAM_SESSION_OUTCOMES=0` 总闸 |

## 架构层与代码位置

| 架构层 | 责任 | 主要代码 | 当前状态 |
| --- | --- | --- | --- |
| System-1 快写 | 低延迟追加原始 Episode，保留完整上下文 | `engram/memory.py`, `engram/ingest/` | 基础可用，保持无 LLM 阻塞 |
| System-2 consolidation | 抽取 facts、构建图谱、处理冲突、生成摘要/过程记忆 | `engram/consolidate/` | 已有规则抽取、LLM 抽取、冲突失效、summary/profile/procedural |
| Typed Memory | Episode / Fact / Entity / Relation / WorkingMemory 的统一数据模型 | `engram/types.py`, `engram/store/` | 双时间轴和 provenance 是核心不变量 |
| 证据规划 | 根据问题形态选择 facts、raw chunks、timeline、aggregation、multi-hop 等证据 | `engram/retrieve/evidence.py` | 已支持 aggregation、temporal、preference、procedural、multi-hop 子查询 |
| Hybrid retrieval | dense、BM25、graph proximity、recency、salience 融合 | `engram/retrieve/hybrid.py`, `fusion.py`, `lexical.py` | 已有多项图检索开关和 ablation |
| Graph / multi-hop | 根据实体关系做 n-hop 或链式查询 | `engram/retrieve/planner.py`, `memory.py::_graph_paths_block` | 初步可用，下一阶段重点强化 |
| Raw evidence fusion | 把源会话、summary、fact provenance 合成可读上下文 | `memory.py::lean_context`, `_provenance_detail_chunks`, `_aggregation_block` | 已证明 facts-only 不够，当前持续强化 hybrid |
| Aggregation evidence | 为 count/sum/page/hour/money 问题生成结构化候选表 | `engram/retrieve/aggregate.py` | 近期重点优化区，已连续合并 3 个小改动 |
| Evaluation harness | 用统一 answerer/judge/full-context baseline 验收 | `eval/bench.py`, `eval/ablate_features.py`, `eval/longmemeval.py` | 所有算法改动必须有日志和测试 |
| Facility 度量（设施性） | 不测准确率，测「这套记忆有没有人真的在用」：L0 存在 / L1 接通 / L2 被读 / L3 有用 / L4 被依赖 | `eval/facility.py`, `results/facility.jsonl` | 只读本机信号（transcripts、`watch_state.json`、`watch.log`、`hook.log`、`/v1/stats` 等 content-free 端点），无 LLM，只出计数与比率 |
| 商业交付与安全边界 | 鉴权、租户路径、请求边界、健康检查、容器、发布门禁 | `engram/server/app.py`, `engram/service.py`, `Dockerfile`, `deploy/`, `scripts/check_release.py` | 0.1.0 单节点自托管，默认失败关闭；不改变算法主链 |

## 已落地优化台账

| 日期 | 优化点 | 架构位置 | 解决的问题 | 验收证据 |
| --- | --- | --- | --- | --- |
| 2026-10-29 | 控制台浏览与精确来源 | Service/HTTP/React 管理面 | 会话状态筛选和真实 offset 分页；按会话读原文；事实分类/来源/排序；按事实 provenance 直接查询旧来源，显式展开原文；缓存按账号、事实和敏感显示隔离；关闭会话按真实提炼状态反馈。未修改检索算法、存储格式和基准数字。 | `tests/test_console_browse.py` 10 项；完整 pytest 649 passed / 1 skipped；前端 build 与 zero-setup 通过。浏览器操作记录见 `docs/console-browse-validation-20261029.md`。 |
| 2026-10-25 | 真实使用闭环：同库接入、采集状态与纯召回 | MCP/setup/doctor、watcher/hook、session close、HTTP recall | MCP 支持复用 watcher 的 key file；项目级两个接入入口经实际进程回读到同一租户。无可读对话的 JSONL 按文件大小独立跳过，不占满后续批次、不算 fed；关闭失败重试耗尽进入 deferred，不标 seen。模型错误与合法空结论分离；MCP 传 `answer=false`，避免纯召回额外生成。没有调整检索排序或 benchmark 算法 | `results/real_usage_loop_2026-10-25.json`；完整离线回归 639 passed / 1 skipped；实际调度批次识别 23 个无可读对话文件、保留 2 个提炼失败状态并写入 1 个原文 episode。5 个冻结历史问题经同一代理模型隔离对照，记忆组均恢复了来源支持的回答；这是单会话定点验收，不是通用准确率。当前提炼仍受无效 provider 凭证阻塞 |
| 2026-09-07 | `facility_metric`（L0–L4 设施性度量口径） | Evaluation harness 新增一条与 benchmark 并列的度量线（`eval/facility.py`），不触碰检索、打分或读路径 | 准确率这条线已经有 harness 兜底（84.4% vs 73.2%），但「记忆是不是一个有人依赖的设施」此前完全没有仪表：记忆在飞快变满（本机 2911 条结论 / 552 episodes / 495 个已喂会话），却没有任何数字回答它有没有被读过、读到的是不是空的、写入延迟是多少。本次把 owner 的五级目标阶梯变成一条 15–22 秒、无 LLM、只出计数与比率的命令。四个刻意的口径决定：① **closed 只认服务端**——`watch_state.json["seen"]` 会在 3 次 close 失败后记下「放弃」，把它当证据会把失败读成成功，因此唯一证据是 `GET /v1/sessions` 里出现 `_session_label(path)`；② **lag 只认 `fed` 结尾的 watch.log 区块**——日志里有 158 个区块头但只有 35 次真正 `fed`（另有 122 次 `server unreachable`），按区块头计会给从未落库的会话报延迟；③ **工具调用按结构匹配、不按子串**——名字先剥 `mcp__<server>__` 前缀再判 `engram_` 开头，且必须是 `tool_use` / `function_call` 块；本机 4531 行文本提到过 `engram_*`，子串匹配会把 61 次真实调用夸大 74 倍。字节预过滤集里 `"tool_result"` 是独立必需项——`"tool_use_id"` 不含 `"tool_use"`（少一个引号），漏掉它会让 recall reach 静默变 0 而其余数字全部正常；④ **exit 1（设施退化）与 exit 2（仪表本身坏了）分开**，并常驻打印 control 行（本机 exec 47047 / Bash 29561 / exec_command 17011，137 个工具名）——control 为 0 只可能是匹配器瞎了，不可能是事实。隐私上，输出 schema 与表格里没有任何字段能装下事实文本、查询、session id、项目名或文件路径；`/v1/memories` 一律带 `facts_limit=0`（任何正值会返回事实原文）。本次**只度量、不修**：读写目标不一致、L3 结论层不去重、Codex 无 session_end 事件三项均如实上报，不由度量脚本顺手改掉 —— 一个会修复自己所测对象的指标，对两边都不可信 | `tests/test_facility.py` 19 项（全部合成 fixture，不碰 owner 真实语料；含 74 倍子串膨胀、`mcp__` 前缀、缺 `"tool_result"` 预过滤时 reach 塌成 0、dry-run/unreachable 区块不计延迟、文件长大后不进延迟样本、放弃型 `seen` 条目算 ledger-done 但不算 closed、golden 输出不含任何 fixture 路径/事实/session id、control=0 → exit 2、coverage 掉 >5pp → exit 1）+ 全量 `pytest tests/` 614 passed / 1 skipped + `examples/quickstart.py` 无 key 通过；本机首跑日志 `results/facility.jsonl`。复现：`python eval/facility.py --days 7 --url http://127.0.0.1:8766 --key-file ~/.engram/watch.key` |
| 2026-09-07 | 会话结束即喂：Claude Code `SessionEnd` hook + hook↔watcher 交接 | 写路径新增第二个触发点（`connectors/session_hook.py`）/ settings.json 安装器（`connectors/hook_install.py`）/ 调度层扩展（`connectors/watch.py` 的 `load_claims`、`fold_claims`、`--install-hook` / `--uninstall-hook` / `--status` hook 段） | ① 写入侧的结构性延迟：watcher = 静默 900s + tick 1800s，下限就是 15–45 min，本机实测 p50 78.7h（backlog 深于单 tick `--limit`）。hook 在会话结束后数秒内喂完同一个文件，成本仍是**每会话 1 次 LLM**（1 次 `/v1/import` + 1 次 `/v1/sessions/close`），不是每轮；② 两个写入者会互相踩：hook **不写** `watch_state.json`（`run_once` 在 `watch.lock` 下读-改-写，hook 的写会被 tick 的旧值静默覆盖），改为 `O_APPEND` 追加 `~/.engram/hook_claims.jsonl`，watcher 在自己已经持有的锁内 `fold_claims` 折算进 `seen`；③ 喂错服务器：`~/.claude.json` 的 MCP `engram` 指向公开 demo，hook 的 url/key 只从**已安装的 watcher job**解析并字面写进 settings.json 命令串，运行时再用 `_target` 与 `watch_state.json` 比对，不符即 `refused:` 退出；④ 不能碰 owner 的 settings.json：安装器先做「能否原样复现」的往返断言，不能复现就打印条目让人手贴并非零退出，能复现才先备份 `settings.json.engram-bak-<ISO8601>` 再 temp-file + `os.replace`；卸载只按命令串里的 `engram.connectors.session_hook` 认自己那一片叶子；写回时**保留原权限位并跟随 symlink**（owner 的真实文件是 0600 且 settings.json 允许带 token 的 `env` 段，按 umask 重写会把它悄悄放宽成 0644；`~/.claude/settings.json` 常是 dotfiles 仓库的软链，`os.replace` 会把软链换成普通文件——安装报成功、被版本管理的那份从未收到条目、下次 checkout 又把 hook 拿走） | `tests/test_session_hook.py`（33 项，含 4 组 settings fixture 的 `uninstall(install(x)) == x` 往返、第三方 `SessionEnd` 条目存活、目标不符零调用、`skipped (seen)` 幂等、`sk-` 密钥端到端脱敏、`test_hook_close_is_visible_to_harness` 与 harness 共用 `_session_label` 的耦合测试）；复现：`engram-watch --install-hook --dry-run --settings ~/.claude/settings.json` |
| 2026-09-07 | `facility_metric` 复核修正：Codex 结果 join + 重放去重 | 只动 `eval/facility.py` 的统计口径，不触碰检索、写路径或服务端 | 独立复核用「另一种算法重算同一个数」的方式攻击 harness 自己的输出，抓到两个会让指标说谎的口径缺陷：① **recall reach 把 Codex 的调用算进分母却永远算不进分子**——结果 join 只认 Claude 的 `tool_result` 块，Codex 的结果是自己的 `function_call_output` payload 行（按 `call_id` 关联），而 `"function_call_output"` 并不包含 `"function_call"` 这串字节（少一个引号），所以调用被计数、结果永远读不到。本机 `--all` 因此打印 `13/50 = 26%`，看上去像「四次召回三次落空」；把 Codex 的 `function_call_output` / `custom_tool_call_output` 一并 join、并剥掉 Codex 给 MCP 结果加的 `Wall time: N seconds\nOutput:\n` 前缀（不剥就会让每条 Codex 召回只靠前缀长度过关、空召回哨兵句永远命中不到）之后，真值是 `42/42 = 100%`。错的方向最坏：它把「记忆答得出来」误报成「记忆答不出来」；② **恢复会话的重放被当成新的读**——`--resume` 会另写一个 transcript 文件，把整段历史连同 `tool_use` 块和它们的 id 一起重放，逐文件累加就把同一次调用数了多遍。本机全语料 182 次原始 engram 调用其实只有 110 次不同调用；`--all` 的 L2 因此打印 154，真值 94（虚高 64%）。按 call id 去重（两端 call id 都是每次调用唯一，本机 182 次调用无一缺 id）后与独立重算逐位一致。虚高落在 L2 —— 恰好是 owner 想做大的那一级，指标不能替它注水；③ 顺带把 `drain ETA` 改成 `>=`：它按每 tick 满额 25 个新会话算，而 watch.log 自己记录的净排空是 39 个 tick 从 2064 降到 1596（约 12/tick），原来的写法是一个被自家日志证伪的数 | `tests/test_facility.py` 新增 3 项（Codex `function_call_output` 能 join 到 reach、带 `Wall time` 前缀的空召回不算 reached、重放文件不重复计数且换 id 后仍计两次）；全量 `pytest tests/` 614 passed / 1 skipped；本机复核：`--all` L2 154→94、reach 26%→100%，两项均与独立脚本重算结果逐位相同。复现：`python eval/facility.py --all --url http://127.0.0.1:8766 --key-file ~/.engram/watch.key --no-out` |
| 2026-09-04 | `agent_session` 导入门 + `embedder_blind` 体检 + `engram-watch --install` 调度 | System-1 批量导入（`Memory.import_messages`）/ 服务层体检与状态（`MemoryService._embedder_blindness`、`stats.feed`）/ 连接器调度（`connectors/watch.py`、`connectors/watch_install.py`） | ① 无 LLM 时 `RuleExtractor` 把真实会话 12 轮抽成 11 条垃圾、owner 库 88 条事实 84 条 `occupation`：`source=agent_session` 的会话默认只存储+摘要并盖 `consolidated=True/extraction=outcomes_only`，逐轮抽取需 `consolidate=true` 且服务端有 LLM；② `HashingEmbedder` 对中文区分度 0.000 而产品不说：非 ASCII 占比 ≥20% 的库在 `/v1/audit` 出一条 `embedder_blind`（附迁移命令），`agent_status` 同步给 agent；③ 记忆没人喂（1909 个会话 0 次调用）：`engram-watch --install` 装 launchd/systemd 定时 tick，`stats.feed` 说明上次喂入时间；④ 首次回灌 3108×100 轮 ≈ 30 万次逐轮调用：watch 默认不传 `consolidate`，每会话只在 close 时 1 次 outcomes 调用 | `tests/test_agent_sessions.py::test_agent_session_import_without_llm_defers_per_turn_extraction`、`::test_records_import_still_rule_extracts`、`tests/test_service_paths.py::test_audit_embedder_blind_fires_on_hashing_non_ascii_store`、`tests/test_watch_install.py`、`tests/test_server.py::test_import_agent_sessions_defaults_to_outcomes_only_and_feed_stats`；本机 launchd 实装/卸载记录见 `HANDOFF.md` 2026-09-04 |
| 2026-06-30 | `explicit_preference_extraction` | System-2 facts 抽取 / Profile memory | 补齐 `I prefer/avoid/love/enjoy...` 等显式偏好事实 | `results/preference_extraction_experiments.md`, `results/preference_extraction_lme_s_context30.jsonl` |
| 2026-06-30 | `preference_object_filter` | System-2 facts 抽取 / Profile precision | 过滤 `it/these ideas/those suggestions` 等弱偏好对象，减少画像污染 | `results/preference_object_filter_experiments.md`, `results/preference_object_filter_lme_s_context30.jsonl` |
| 2026-06-30 | `preference_object_normalization` | System-2 facts 抽取 / Profile canonicalization | 把 `idea of X`、`sound of X` 规范化为更可检索的 `X` | `results/preference_object_normalization_experiments.md`, `results/preference_object_normalization_lme_s_context30.jsonl` |
| 2026-06-30 | `preference_reversal_extraction` | Conflict / supersedes chain | 抽取 `no longer like X`、`stopped enjoying X`，让旧偏好非破坏性失效 | `results/preference_reversal_extraction_experiments.md`, `results/preference_reversal_lme_s_pattern_scan.jsonl` |
| 2026-06-30 | `summary_fallback` | Derived memory / Search fallback | fact miss 时可回退到 source-backed session summary | `results/summary_fallback_experiments.md`, `results/summary_fallback_context50.jsonl` |
| 2026-06-30 | `provenance_chunk_promotion` | Raw evidence fusion | retrieved fact 的 provenance session 可提升为 full-detail raw chunk | `results/provenance_chunk_promotion_experiments.md`, `results/provenance_chunk_promotion_context50.jsonl` |
| 2026-06-30 | `procedural_memory` | Derived procedural layer | 将规则、流程、runbook 作为独立过程记忆读层 | `results/procedural_memory_experiments.md`, `results/procedural_memory_context50.jsonl` |
| 2026-06-30 | `procedural_extraction` | System-2 procedure extraction | 从显式 runbook/procedure/how-to 文本抽取过程事实，避免塞进普通 graph node | `results/procedural_extraction_experiments.md`, `results/procedural_extraction_context25.jsonl` |
| 2026-06-30 | `numeric_aggregation_candidates` | Aggregation evidence | 为金额、小时、页数生成 `AGGREGATION CANDIDATES` 结构化候选 | `results/numeric_aggregation_candidates_experiments.md`, `results/numeric_aggregation_lme_s_context30.jsonl` |
| 2026-06-30 | `aggregation_recall_expansion` | Evidence planner / Aggregation recall | 对 `how many/how much/total/sum` 生成高召回 subqueries，补回 jog/workshop/game 等证据 | `results/aggregation_recall_expansion_experiments.md`, `results/aggregation_recall_expansion_lme_s_context30.jsonl` |
| 2026-06-30 | `aggregation_constraint_filter` | Aggregation evidence / Query constraints | 当题面有月份约束时，排除局部上下文绑定到其他月份的数值候选 | `results/aggregation_constraint_filter_experiments.md`, `results/aggregation_constraint_filter_lme_s_context27.jsonl` |
| 2026-07-09 | `chain_provenance_promotion` | Chain-aware retrieval / Raw evidence fusion | previous-value 问题中，`supersedes` 链上的旧事实也能作为 provenance raw chunk promotion 的种子，优先提升旧值源会话 | `results/chain_provenance_promotion_experiments.md`, `results/chain_provenance_promotion_ablation.jsonl`, `results/chain_provenance_promotion_context_sample.jsonl` |
| 2026-07-14 | `commercial_release_0_1_0` | Service boundary / Namespace storage / Deployment / Release gate | 修复命名空间路径穿越与字符过滤碰撞；默认鉴权失败关闭；增加 request limits、liveness/readiness、非 root 容器和统一发布门禁 | `results/commercial_release_0_1_0_validation.jsonl`, `specs/003-commercial-release/` |
| 2026-08-27 | `provenance_promotion_semantic_floor` | Raw evidence fusion / chunk 预算合并 | promotion 可占满 chunk 预算，事实检索偏航时把携带答案的语义 chunk 全部挤出，single-session 塌陷为弃答（50 题 A/B：user 57%→14%）；改为 promotion 最多占一半预算、名额双向回流 | `results/readpath_ablation_report.md`（-provenance_chunk_promotion = 全场最大 +15.8pp）、`results/run50_prefix_deepseekjudge.jsonl`、`tests/test_lean.py::test_promotion_never_evicts_every_semantic_chunk` |
| 2026-08-28 | `verify_retry` 启用 + `chain_current_first` + `aggregation_pool_boost`（P1+P0-A+P0-B 合包） | 读路径弃答重试 / 证据呈现 / 抽取池 | 全 500 题验证：engram 407→**421 题**（81.4%→**84.4%**），full_context 387→394；差距 +4.0→**+5.6**；0 错误。最大赢家 temporal-reasoning 77.4%→83.5%（P1 兑现，该类原有 11 题弃答）；user 87.1%→91.4%、preference 76.7%→80.0% | `results/run500_v3_main_deepseekjudge.jsonl`（validate OK）、`results/run100_p1p0b_deepseekjudge.jsonl` |
| 2026-08-27 | `evidence_pool_main_query_majority` | bench 预整合抽取池选择 | 子查询与主查询等权轮转让弱子查询占走一半席位，主查询 #6 的 gold session 被挤出 8 席池（previous-occupation 弃答残留题根因）；改为每个子查询保底 1 席、主查询拿全部剩余 | `results/run50_round2_deepseekjudge.jsonl`（single-session 9/12 达标、增益类回吐 1 题在噪声内）、`tests/test_lean.py`（多跳小 limit 语义保留） |
| 2026-09-01 | `session_outcomes` 由 opt-in 转默认开启 + graph/audit 护栏 | System-2 consolidation（会话级结论抽取）/ 图谱投影 / 记忆体检 / `/v1/memories` 读列表 | 逐轮规则抽取只会产出传记式三元组：真实个人库里 88 条事实有 84 条 predicate=`occupation`，形如 `real occupation 借鉴大厂`，工作会话的「决定/结论/教训」一条都留不下。`consolidate/outcomes.py` 早已实现（会话关闭时一次 LLM 调用蒸馏 decision/finding/lesson/open_question，落成普通 Fact 因而白拿双时间轴、supersedes、provenance），但默认关闭且控制台与 MCP 都走服务端默认值，客户端根本够不到 —— 开关本身是死 UI，故直接改默认。同批补三个护栏：结论的 object 是整句、subject 是 session id，进图谱会凭空造节点，故并入 `_TEXTUAL_OBJECT_PREDICATES` 不建边；audit 跳过结论类事实（否则 `unreduced_claim`/`code_artifact` 会把绝大多数结论判成垃圾），并新增 `slot_overflow` 规则把「单值身份槽出现 ≥3 个 live 值」按槽报一次（边界取 `structured._BASIC` **减去** `_MULTI_VALUED_FIELDS = {children, language, education}`：`likes` 有 20 个值是正确的列表、三个孩子/三门语言/三个学位也是正确的，`occupation` 有 84 个不是）；配套新增**不可逆**的 `MemoryService.clear_slot` + `POST /v1/facts/clear-slot`（体检给出诊断后唯一的解药：硬删该槽全部 **live** 事实，被 supersede 的历史不在范围内；`expect_count` **必填**做乐观并发校验；删除集与 audit 的分组集必须描述同一批人群，故两侧都走 `resolver.resolve`、都只取 live、都排除 `source="user"`——任何一侧不一致，计数守卫就会在两个不同人群上比大小并放行一次删错对象的操作）；`update_fact` 修复结论改写后 text 退化成 `s1 lesson ...`、丢 `依据` 子句、`display` 不刷新三处缺陷 | **刻意无 LongMemEval 证据**：`eval/` 全目录 grep `close_session` 命中 0，harness 不走这条路径，任何在此处报的分数都不可复现（Bet D 明令禁止）。验收证据为 `tests/test_outcomes.py` 30 项（含 kind 分区互斥且并集等于全集、未知 kind 忽略不报错、重复关闭幂等、无 LLM 时产出 0 —— zero-setup 不破、结论不入图、10 值 occupation 槽只报一条 `slot_overflow`、结论编辑保形，以及 clear_slot 的四条破坏性护栏：只删本槽、计数不符整体拒绝、跨身份别名两侧一致、不碰 superseded 历史），以及结论与其他写入路径一样过 `classify()` 定敏感位（否则一条含口令/病情/薪资的结论会以 `sensitive=False` 出生，直接出现在 `/v1/memories`、`/v1/export` 的分享安全视图里，而且只有等用户手动编辑一次才会被隐藏 —— `update_fact` 是会 classify 的）+ 全量 pytest 528 passed / 1 skipped |
| 2026-08-28 | `chain_current_first` + `aggregation_pool_boost` + 启用 `verify_retry` | 读路径证据呈现 / 聚合抽取池 / 弃答重试 | 演化链平铺表格致 answerer 选中被 supersede 的旧值（Hawaii/Chicago）；聚合池对所有题一刀切致列举漏项（4 家航司答 3 家）；verify_retry 早已实现但从未在任何跑分中启用 | `results/run100_p1p0b_deepseekjudge.jsonl`：同 100 题 engram 80→87、full_context 76→77（对照组稳定）、差距 +4→+10、零类别回退、弃答 17→15 |

## 最近 PR 对架构的影响

| PR / merge | 改动 | 影响范围 | 风险控制 |
| --- | --- | --- | --- |
| #13 `preference_reversal_extraction` | 偏好反转抽取进入默认 System-2 | 影响 preference update、supersedes chain | 配置开关 + 离线 ablation + 真实模式扫描 |
| #14 `numeric_aggregation_candidates` | 增加结构化聚合候选表 | 影响 multi-session / temporal 数值聚合 | 配置开关 + LongMemEval_S 真实 numeric context30 |
| #15 `aggregation_recall_expansion` | 聚合问题增加召回子查询 | 影响 pre-consolidation 和 lean_context 证据覆盖 | 配置开关 + 真实 numeric context30 |
| #16 `aggregation_constraint_filter` | 候选值按题面月份约束标 EXCLUDE | 影响 aggregation candidate precision | 配置开关 + 真实 numeric context27 |
| 本次 `chain_provenance_promotion` | `supersedes` 链接入 provenance chunk promotion | 影响 previous/current-vs-past 问题的 raw source evidence | 复用 `chain_evidence` 开关 + 24/24 离线 ablation + LongMemEval sample context 0 errors |
| 本次 `commercial_release_0_1_0` | 服务安全、租户落盘、部署和发布门禁收束 | 不改变 extraction/retrieval/fusion；影响所有 HTTP 自托管入口和新命名空间目录 | 危险路径/跨租户/鉴权/请求测试 + 全量 pytest + zero-setup + SDK/frontend/package/container 验收 |
| 本次 `snapshot_restore_roundtrip` | `/v1/export` 快照可直接回灌 `/v1/import`：新增 `Memory.import_snapshot()`（facts 保留双时间轴与 supersedes 链、episodes 标记已消化不重复抽取），`sniff` 识别 `engram_export_version`，import 解析失败由 500 收敛为 400 | 影响数据可携权回路（HTTP `/v1/import` 与 MCP `engram_import` 共用 service 路径）；不改变 extraction/retrieval/fusion | `tests/test_import_snapshot.py` 8 项（含链重映射、幂等、安全导出无 episodes、HTTP 400/回环）+ 全量 pytest 绿 + 线上真实快照本地回灌验证 |
| 本次 `session_outcomes_default` | 会话结论蒸馏由 opt-in 转默认；`GET /v1/memories` 新增 `kind=outcomes|attributes` 过滤与 `counts.facts_outcomes`、fact_view 新增 `why`；`GET /v1/audit` 跳过结论并新增 `slot_overflow` 分组发现；新增 `POST /v1/facts/clear-slot`（服务层 `MemoryService.clear_slot`）——本仓第一个按槽批量硬删除的写接口 | 不改 extraction/retrieval/fusion 代码，不改 Fact schema。但要说清两件事：① 结论是普通 Fact，带 embedding 落进 `fact_store`，因此在开启 LLM 的命名空间里会参与 hybrid retrieval 和 `/v1/recall`，不是只影响控制台读列表；② `clear-slot` 是硬删除，与「矛盾事实只失效不删除」不冲突（它只清 live 的抽取碎片、显式跳过 supersedes 历史），但它是 `delete_fact` 之外第二条右删路径 | harness 不调用 `close_session`（grep 0 命中），已发布数字不可能移动；`service.py` 无 `ENGRAM_LLM` 时 `self.llm is None`，结论分支被 `self.llm is not None` 挡住，pytest/quickstart 零 LLM 调用；运维侧 `ENGRAM_SESSION_OUTCOMES=0` 是强制开关而不只是改默认值（`close_session` 里覆盖 `want`），否则 `connectors/watch.py` 这类在请求体里显式传 `outcomes: True` 的无人值守调用方会绕过成本上限；这是唯一一个每次关会话都花一次 LLM 调用的默认值 |
| 本次 `readpath_ablation` + `semantic_floor` | 25 特性消融基建（answer-in-context 指标+噪声带）+ provenance promotion 语义保底修复 + `planner_llm_decomposition` 开关 | 影响 lean_context chunk 组装与全部读路径特性的举证方式 | 消融噪声带 ±8.3pp 显式化；23/25 特性落噪声档=后续特性合并需先过此基线 |

## 未采用 / 回滚原因

| 日期 | 方向 | 为什么回滚 | 证据 |
| --- | --- | --- | --- |
| 2026-08-27 | `entity_normalization`（图谱实体守门 + 规范名折叠），commit 185e0ac，已由 60682c5 回滚 | 守门阈值（40 字符 / 8 词 / 从句标点）是照**中文**个人记忆语料标定的，用到 LongMemEval 的**英文**实体上误杀率约 27%（"wireless blood pressure monitor from Omron" 这类正常名词短语被判为句子）；且实现是主语或宾语任一不合格就丢弃**整条边**，这些事实彻底失去 graph proximity 信号 | 同 4 题、同 rig 的 A/B：带改动 engram_lean **25%**，回滚后 **75%**（knowledge-update 与 multi-session 均 0%→100%）。日志：`results/entity_normalization_regression_ab.md` |
| 2026-08-28 | `aggregation_pool_boost`（P0-B，commit 75406be，**默认开启但证据不足，待复议**） | 100 题混合切片上 multi-session +3 题看似最大单项收益，但在 60 题**纯 multi-session** 切片上复测：engram 44→43（-1）、full_context 46→43（-3），双方均在噪声内；71.7% 低于该类全 500 基线 76.7%，远未达预设 85% 判定线。原 +3 归因不成立（100 题里 multi-session 仅 27 道，+3 本就在噪声带内）。代价真实：该类抽取成本翻倍、p50 延迟 57.8s | `results/run60_multisession_p0b_deepseekjudge.jsonl` |
| 2026-08-28 | `stronger_answerer`（假设：换强作答器可破 82.4% 天花板） | 同 60 题同上下文换 `univibe:gpt-5.6-sol`：46/60=76.7% vs doubao 47/60=78.3%（且 gpt-5.6 用的是**已改进**代码），延迟 40s→84s（p95 250s）。与「multi-session 上 lean 71.7% = full_context 71.7%」及官方 Oracle GPT-4o 82.4% 交叉印证 | **瓶颈非检索亦非作答器，是 benchmark 结构性天花板；90% 在此 rig 不可达**。副产品：推理作答器下 full_context 基线 100 题需 10h+ 跑不完，10× token 优势升级为「可行性」差异 | `results/run60_gpt56sol_answerer_probe.jsonl` |

**教训（写给后续 AI）**：只在方便取到的语料上验证算法改动、然后宣布成功，是本仓库明令禁止的做法（§4）。任何触及 read path / graph / 检索排序的改动，合并前必须跑 harness 切片对照，不能只靠单测和个人语料的"看起来更干净"。

## 当前重点区域

| 优先级 | 模块 | 为什么重要 | 下一步形态 |
| --- | --- | --- | --- |
| P0 | Raw evidence fusion hardening | Engram 已验证 facts-only 会丢细节，hybrid 是 load-bearing 发现 | 已把 chain facts 接入 provenance promotion；下一步继续把 raw chunks、facts、graph paths、summary/provenance 证据类型化，减少重复和噪声 |
| P0 | Chain-aware retrieval | knowledge-update 强项还可以转化成更稳定的 temporal/current-vs-past 能力 | 已落地 previous-value 源会话提升；下一步扩展到多段属性演化和 profile-level chain |
| P1 | Graph proximity / multi-hop | multi-session、multi-hop 是长期记忆系统最难类别，也是差异化战场 | 轻量 n-hop/PPR-style expansion，先用真实错例切片验证 |
| P1 | Temporal interval reasoning | temporal-reasoning 仍低于 full-context，需要更强的区间和 duration 证据 | 显式 start/end pair、invalid_at span、date arithmetic block |
| P2 | Runtime profiles | 让用户选择 lite/standard/graph/consolidated，并用同一 harness 报三联表 | 在 `Config`/bench 层定义可测 profile，而不是手动组合开关 |

## 本轮暴露的架构缝隙（2026-09-01，个人记忆路径）

上表的重点区域全部来自 benchmark 路径。本轮把 owner 的真实数据（3108 个 agent 会话、16.5G）走了一遍，
暴露的不是组件缺陷，而是**两条使用路径共用一套配置、一套兜底、一种类型**时的缝隙。每条都附可观察的触发信号：
信号出现前不动，出现了再动。

| 缝隙 | 证据 | 为什么现在不重构 | 动手信号 |
| --- | --- | --- | --- |
| **兜底会腐蚀而非降级**：无 LLM 时 `RuleExtractor` 在真实会话上 12 轮产 11 条垃圾（`The \| occupation \| nearly empty`）；`HashingEmbedder` 对中文区分度 0.000。两者都由同一个"无依赖→兜底"逻辑选中，都对 owner 的真实输入静默出错 | `results/embedder_zh_2026-09-01.md`；真实库 88 条事实 84 条 `occupation` 全部来自兜底期 | zero-setup 不变量是产品资产，兜底在 demo 的简单英文句子上是对的 | **已触发，已修（2026-09-04）。** 修法不是删兜底，是给兜底加"这个输入我能不能处理"的门：agent 会话导入在无 LLM 时跳过抽取而不是污染；embedder 对非 ASCII 主导的语料拒绝用 hashing。已落地：`tests/test_agent_sessions.py::test_agent_session_import_without_llm_defers_per_turn_extraction`、`::test_agent_session_consolidate_true_without_llm_reports_no_llm`、`::test_records_import_still_rule_extracts`（demo 回归护栏）、`tests/test_service_paths.py::test_audit_embedder_blind_fires_on_hashing_non_ascii_store`、`::test_audit_no_embedder_blind_for_multilingual_embedder`。embedder 这一半选的是"体检报出+给命令"而非拒绝写入：写入拒绝会让 zero-setup 的中文 demo 直接 503 |
| **结论穿着三元组的外衣**：`OUTCOME_PREDICATES` 在 outcomes.py 之外有 11 处特判（service 7、memory 3、graph_builder 1），procedural 层同一招又有 10 处。subject 是 session id 不是实体，object 是 400 字整句 | `grep -rn OUTCOME_PREDICATES engram/` | 这层外衣白拿了双时间轴、supersedes、provenance、检索，收益真实；CLAUDE.md §8 禁止为假想未来加抽象 | 第 4 种东西要穿这件外衣时，或结论需要三元组没有的行为（跨会话按语义去重、同一教训重现时 salience 强化）时，拆出独立类型。**不要**在第 12 处特判上继续加 |
| **身份解析散落在每个调用点**：`resolver.resolve()` 在 service+memory 里 26 处独立调用，`user_id ==` 手写比较 15 处。本轮 `audit()` 用原始 handle、`clear_slot()` 用 canonical，两边看的是不相交的两批数据，计数守卫 3==3 放行后删错了 owner 亲手写的事实 | 对抗审查 `attack3.py`（已修，`tests/test_outcomes.py::…after_an_identity_link`） | 单点修复已落地并有回归测试 | **已触发一次，下一个按 user 读事实的功能必再踩。** 写入时统一盖 canonical，或提供唯一的 `facts_for(user)` 访问器让所有读取走同一条路，二选一 |
| **System-2 的成本模型假设的是聊天流，不是批量导入**：逐轮抽取 12 轮 = 12 次 LLM 调用；3108 会话 × ~100 轮 ≈ 30 万次。outcomes 是 1 次/会话。`/v1/import` 默认 `consolidate=True`，watch 没有传这个开关 | 本轮实测 12 轮 10s | 逐轮抽取在有 LLM 时产出是**干净有用的**（`EKOS \| backend_framework \| FastAPI`），不能一刀切关掉 | **已修（2026-09-04）**：对 `source=agent_session` 默认只跑 outcomes（`ImportReq.consolidate=None`），逐轮抽取要 `--extract-facts`（`consolidate=true`）且服务端有 LLM；无 LLM 时即使显式要求也只记 `deferred_reason=no_llm`，不落 RuleExtractor。已落地：`tests/test_agent_sessions.py::test_agent_session_import_with_llm_and_consolidate_true_extracts`、`::test_watcher_payload_carries_source_and_session_time`、`tests/test_server.py::test_import_agent_sessions_defaults_to_outcomes_only_and_feed_stats` |
| **benchmark 配置和实际使用配置已分叉，而 Config 不知道**：跑分用 `--embedder bge-small` + 英文；线上默认 `hashing`；owner 需要 `multilingual`。已发布的 84.4 测的是一套没有真实用户在跑的组合 | 见"Runtime profiles P2"一行 | 已在路线图，只是优先级和理由变了 | **理由已变：**不是 lite/standard/graph 的选择题，而是"被测的组合必须是被用的组合"。profile 要绑 embedder + extractor + 语言，让 harness 能按 profile 报三联表 |
| **控制台 12 页 = 12 张数据库视图**：按存储 schema 分页（Facts/Episodes/Graph/Timeline…），不按 owner 的问题分（"我决定过什么""还有什么没解决""里面有什么是错的"）。Journal 和 Health 是仅有的两个按问题组织的页，也是 owner 真正会打开的两个 | 本轮 grep：Journal 之前前端对 outcome 0 引用 | 先让 Journal 跑起来 | Journal 上线后看 owner 实际打开哪些页；连续两周没被打开的页并进按问题组织的页 |

**这一轮真正改变的认识**：CLAUDE.md §2 说"缝隙在组件之间"。本轮证据说缝隙**不在组件之间，在两条使用路径之间**。
组件本身组合得很好；组合不起来的是"benchmark-英文-聊天"和"个人-中文-agent 会话"走同一套默认值、同一套兜底、同一种类型。
架构缺的不是新组件，是"我现在是哪一种记忆"这个概念——今天它没有。

## 验收分层规则

小改动不默认跑完整 LongMemEval_S 500。按影响范围分层：

| 改动类型 | 必跑验收 | 何时跑完整 500 |
| --- | --- | --- |
| 抽取规则、过滤规则、候选表局部增强 | 目标单测 + `eval/ablate_features.py` + 真实相关切片 context JSONL | 多个相关改动合包，或可能影响 headline |
| read path / evidence planning / fusion 权重 | 目标单测 + 离线 ablation + 真实 miss/类别切片 + latency/tokens | 影响全局检索排序、context budget、public number |
| answerer/judge prompt 或 benchmark harness | 小样本 QA + validator + full-context baseline 对照 | 基本必须跑完整 500 或明确标记为探索 |
| public README / RESULTS 数字 | `eval/validate_results.py` + raw JSONL committed | 必须有完整、可验证日志 |

## 每次算法 PR 必须更新这里

后续 AI 或人类做算法/架构改动时，至少更新本文件的这些位置：

1. 如果新增 `Config` 开关或 ablation 系统，更新“已落地优化台账”。
2. 如果改动 read path、consolidation、graph、typed memory，更新“架构层与代码位置”或“当前重点区域”。
3. 如果产生新的验收日志，更新对应 `results/*.jsonl` 和 `results/*_experiments.md` 链接。
4. 如果某个方向被证明无效，新增“未采用/回滚原因”，不要只删掉。
5. 如果准备改公开数字，先更新 `RESULTS.md`，并在本文件只写指向 evidence 的内部说明。

## 快速定位

常用入口：

- 架构目标与原则：`AGENTS.md`, `CLAUDE.md`
- 外部参考雷达：`specs/002-memory-reference-radar/research.md`
- 当前商业交付规格：`specs/003-commercial-release/`
- 中文技术报告：`specs/002-memory-reference-radar/technical-report.zh-CN.md`
- 全链路架构报告：`docs/engram-full-architecture-report.zh-CN.md`
- 算法说明：`docs/algorithm-architecture.md`
- 结果日志规则：`results/README.md`
- 公开结果：`RESULTS.md`
- 当前 headline 原始日志：`results/headline_500.jsonl`

## 当前结论

Engram 的算法架构已经从单纯 RAG 走向：

```text
lossless episodes
  + atomic bi-temporal facts
  + non-destructive conflict chains
  + graph proximity / multi-hop planning
  + source-backed summaries and procedural memory
  + raw evidence fusion
  + structured aggregation candidates
  + secure tenant namespace and self-hosted release gate
  + reproducible harness
```

下一阶段不要散打。两条路径各自三步，互不挤占：

**benchmark 路径**（LongMemEval，英文，可复现日志验收）：
1. Raw evidence fusion hardening。
2. Chain-aware retrieval。
3. Graph proximity / multi-hop retriever。

**个人记忆路径**（owner 的 agent 会话，中文，用 owner 自己的库验收）：
1. ~~兜底加门：无 LLM 不抽取、非 ASCII 语料不用 hashing。~~ **已完成（2026-09-04）**：agent 会话导入默认 outcomes-only；`GET /v1/audit` 报 `embedder_blind` 并给 `ENGRAM_EMBEDDER=multilingual ENGRAM_REEMBED_ON_MISMATCH=1`。
2. ~~记忆自己长：watch 定时 + 批量导入的抽取成本上限。~~ **已完成（2026-09-04；2026-09-07 补齐延迟）**：会话结束即喂由 `engram-watch --install-hook` 装的 Claude Code `SessionEnd` hook 承担，把「会话结束 → 结论进库」从 15–45 min 的结构性下限压到秒级；Codex 侧 `~/.codex/hooks.json` 没有 session_end 槽（占本机 2073 个完成会话的 80.2%），因此**「≥90% 已闭合」目前只对 Claude Code 可声称**，这是一个具名的未决项，不能四舍五入掉。旧结论：**（2026-09-04）**：`engram-watch --install --key <key>`（launchd / systemd；cron 只打印行并写 key 文件）、`engram-watch --status`、`engram-watch --uninstall --purge`；watch 默认不传 `consolidate`，每会话 1 次 close-time 调用。注意安装前置检查：目标解释器必须能在干净环境 `import engram.connectors.watch`（本机 editable 安装指向主检出，尚无此模块，安装会拒绝并给出 `pip install -e` 命令）。
3. 身份解析收口到一个边界。

每一步都必须留下可复现日志，不能只留下“感觉更好”。个人路径的“日志”是 owner 库上的前后对比
（`results/embedder_zh_2026-09-01.md` 是第一份）。
