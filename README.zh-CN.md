<p align="center">
  <img src="docs/assets/engram-social-preview.png" alt="Engram — 面向 LLM 智能体的双时态长期记忆引擎" width="100%" />
</p>

<h1 align="center">Engram（印迹）</h1>

<p align="center">
  <strong>面向 LLM 智能体的双时态长期记忆引擎</strong><br/>
  <em>用约 1/10 的 Token 在准确率上击败全上下文基线 —— 且我们公布的每一个数字，你都能自己复现。</em>
</p>

<p align="center">
  <a href="https://arxiv.org/abs/2606.09900"><img src="https://img.shields.io/badge/arXiv-2606.09900-b31b1b.svg" alt="arXiv:2606.09900"></a>
  <a href="https://ly-wang19.github.io/engram/"><img src="https://img.shields.io/badge/%E4%BA%A4%E4%BA%92%E5%8A%A8%E7%94%BB-%E6%BC%94%E7%A4%BA-22d3ee.svg" alt="在线动画演示"></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/Release-v0.2.1-a78bfa.svg" alt="Release v0.2.1"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL--3.0%20%2F%20Commercial-34d399.svg" alt="License"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/%E6%A0%B8%E5%BF%83%E4%BE%9D%E8%B5%96-%E9%9B%B6%E4%BE%9D%E8%B5%96-0f172a.svg" alt="零硬依赖">
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>🌐 中文</strong> ·
  <a href="https://arxiv.org/abs/2606.09900">📄 论文 (arXiv:2606.09900)</a> ·
  <a href="https://ly-wang19.github.io/engram/">🎬 60 秒在线动画演示</a> ·
  <a href="RESULTS.md">📊 评测方法与原始日志</a>
</p>

---

**Engram** 为 LLM 智能体提供跨会话、可审计的长期记忆：在无 LLM 阻塞的快写路径无损记录原始情节，在后台异步提炼原子事实与会话结论，沿**双时间轴**（*有效时间 valid time* + *事务时间 transaction time*）追踪事实演化，通过非破坏式失效（`supersedes` 演化链）解决矛盾，并以五路混合检索装配带溯源的精简上下文。

> **v0.2.1 核心亮点**：在 LongMemEval_S 完整 500 题上测得 **86.0% vs 79.0%（+7.0 分，`p = 0.0003`，0/500 报错）**，上下文体积压缩 **9.5×**，全部 7/7 官方类目全胜或打平（`knowledge-update` **97.2%**、`temporal-reasoning` **83.5%**、`multi-session` **78.5%**）。内置相关性优先按时间摘要选择、极值比较聚合与时间/年龄子查询、说话人轮次分组微摘录、亚线性有界候选索引与 LanceDB 多租户过滤下推（**5k 行实测提速 16.9×**）、长会话分段交叉编码重排、单调摘要保留装配（**467 题冻结上下文 0 来源丢失**）、CJK 重叠双字召回（`hashing-cjk2`）与 Windows CI。官方发行包名：**`engram-temporal`**（Python 导入名保持 `engram`）。

---

## 为什么要造 Engram？

长期记忆领域有两个真实的结构性缺口，Engram 正面击穿这两个问题：

1. **在准确率上击败“裸塞全文”基线，而不只是省钱。** 多数记忆系统赢在 token 成本，却在准确率上输给把全部历史直接塞进 prompt 的笨办法。Engram 将双时间轴知识图谱与原始证据融合结合，让**过滤后的精简上下文比嘈杂的全窗口更准**——且每张结果表都同场列出 full-context 基线。
2. **做一套谁都能验证的中立记分牌。** 不同厂商用不同裁判、切片和隐藏模型导致榜单互相打架。Engram 在仓库内直接提供**统一评测 harness**（`eval/`）、内置官方分类判分 prompt、统计显著性与缩放脚本，并公开每一题的原始 JSONL 日志。

---

## 基准成绩 —— LongMemEval_S（500 题全集，官方判分）

在真实 [LongMemEval_S](https://github.com/xiaowu0162/LongMemEval) 基准上测得（**500 题**，每题约 50 段会话 / ~11.5 万 token 干扰上下文），全部采用**官方分类判分 prompt**，每轮运行均提交完整 500 行原始 JSONL 日志，并在同一作答器与判分器下同场列出裸塞全文基线：

### 最新实测 —— v0.2.1（2026-12-15，火山方舟 `doubao-seed-2.0-pro` + `DeepSeek-V4.1-Flash` 判分）

原始 500 行日志：[`results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl`](results/longmemeval_s_v021_doubao_pro_dsv41judge.jsonl) —— **领先全文 +7.0 分、上下文缩小 9.5×（McNemar `p = 0.0003`，95% 置信区间 `[+3.4, +10.6]`，0/500 报错）**，全部 **7/7 官方类目全胜或打平**：

| 类别 | 题数 | Engram（`engram_lean`, v0.2.1） | 裸塞全文 | 差值 |
|---|---:|---:|---:|---:|
| 知识更新（knowledge-update） | 72 | **97.2%** | 94.4% | **+2.8** |
| 单会话-助手（single-session-assistant） | 56 | **96.4%** | 96.4% | 0.0 |
| 单会话-用户（single-session-user） | 64 | **95.3%** | 85.9% | **+9.4** |
| 拒答（abstention） | 30 | **86.7%** | 86.7% | 0.0 |
| 时间推理（temporal-reasoning） | 127 | **83.5%** | 74.0% | **+9.5** |
| 多会话（multi-session） | 121 | **78.5%** | 72.7% | **+5.8** |
| 单会话-偏好（single-session-preference） | 30 | **60.0%** | 33.3% | **+26.7** |
| **总分** | **500** | **86.0%**（`8.4k` 词） | **79.0%**（`79.2k` 词） | **+7.0**（缩小 **9.5×**） |

### 历史全量 500 题留档（不同判分器，完整保留便于审计）

- **2026-08-28（`DeepSeek-V3.2` 官方判分，[`results/run500_v3_main_deepseekjudge.jsonl`](results/run500_v3_main_deepseekjudge.jsonl)）**：**Engram（`engram_lean`）84.4%**（`7.9k`） vs **裸塞全文 78.8%**（`79.2k`）—— **用约 10 倍更少的 token（10×）领先 +5.6 分**（0/500 报错）。
- **2026-06-27（已退役火山判分器，[`results/longmemeval_s_engram_lean_v2_final.jsonl`](results/longmemeval_s_engram_lean_v2_final.jsonl)）**：**Engram（`engram_lean`）83.6%**（`9.6k`） vs **裸塞全文 73.2%**（`79k`）—— **领先 +10.4 分**（0/500 报错）。完整方法学与一键复现命令均保存在 [`RESULTS.md`](RESULTS.md)。

### v0.2.0 算法与缩放实测诊断

v0.2.0 所有核心读路径算法均为纯标准库确定性实现，零 API 成本即可离线复现：

- **多租户向量过滤下推（`python3 eval/scaling.py`）**：将 `user_id` 提升为 LanceDB 原生 Arrow 列并执行预过滤 ANN 查询，5k 行实测查询耗时从 **221.5ms 降至 13.1ms（提速 16.9×）**，同时兼容旧版无租户列的表。
- **亚线性有界候选检索（`engram/store/indexed.py`）**：将纯标准库词法倒排索引（经 `CorpusStats` 保持全局 BM25 IDF 一致）、向量检索与图锚点邻居求并集，并补全单值冲突槽成员；当候选池覆盖活事实时，排序结果与全量扫描**逐位等价**（`tests/test_bounded_candidates.py`）。
- **单调摘要保留的上下文装配（`packing_summary_fallback`）**：在基线可见摘要精确边界处插入被截断原文的既有摘要，且仅从已截断原文块的尾部借用配额。在 **467 题冻结 LongMemEval_S 上下文**（60 开发 + 407 留出）跨三档字符预算复测，**全部预算 0 例标注来源丢失、0 例完整原文丢失**：

| 字符预算 | 保留的标注来源数（共 886） | 全部标注来源齐全题数（共 467） | 丢失来源数 |
|---:|---:|---:|---:|
| 60,000 | 834 → **863** (+29) | 421 → **446** | **0** |
| 32,000 | 285 → **606** (+321) | 71 → **264** | **0** |
| 16,000 | 30 → **282** (+252) | 14 → **156** | **0** |

*（以上为冻结上下文表示层诊断，不冒充新的端到端 QA 准确率声明；`packing_summary_fallback`、`focused_excerpts`、`update_recency_anchor` 与 `bounded_candidates` 均保持 opt-in 开关，直到通过完整 500 题 QA 门禁。）*

---

## 核心算法架构

Engram 采用仿人脑 **System-1 / System-2 双过程架构**：快写路径零 LLM 阻塞，慢固化路径后台建图消歧，读路径按问题证据形态做混合检索与单调预算装配：

```mermaid
flowchart TB
    ADD([add 写入消息]) --> S1
    SESS([本机 agent 会话记录<br/>Claude Code · Codex]) --> W
    subgraph W [engram-watch · 批量 · 幂等 · 可定时]
        direction LR
        Wa[解析会话记录<br/>剥工具噪声 · 脱敏密钥] --> Wb[导入为情节] --> Wc[结束会话 →<br/>蒸馏结论 · 1 次 LLM]
    end
    W --> TM
    subgraph S1 [System-1 · 热写入路径 · 不调 LLM]
        direction LR
        S1a[追加无损 Episode] --> S1b[身份解析<br/>多人发言人隔离 / 跨设备] --> S1c[轻量嵌入 + 入队]
    end
    S1 -. 异步队列 .-> S2
    subgraph S2 [System-2 · 异步固化 · 秒级]
        direction LR
        S2a[抽取原子事实 Fact] --> S2b[构建双时间轴图谱<br/>实体 + 关系] --> S2c[低成本冲突检测<br/>非破坏式失效] --> S2d[显著度打分 + 衰减]
    end
    S2 --> TM
    subgraph TM [类型化记忆 · 可插拔向量 / 图 / 文档存储]
        direction LR
        TMa[(情节记忆)]
        TMb[(语义记忆<br/>双时间轴图谱)]
        TMc[(画像 /<br/>身份)]
        TMd[(程序性记忆)]
        TMe[(会话结论)]
    end
    TM --> R
    Q([search / lean_context]) --> R
    subgraph R [读取路径 · 证据规划与混合检索]
        direction TB
        Ra[证据形态规划 + 多跳分解] --> Rb[五路检索：语义 + BM25 + 图 n 跳 + 时近 + 显著度<br/>支持有界候选索引与长会话分段重排]
        Rb --> Rc[加权 RRF + 双时间轴 as-of 过滤 + 拒答闸门] --> Rd[单调保留预算装配 + 聚焦微摘录 / 状态演化]
    end
    Rd --> OUT([带溯源的精简上下文])
```

### 核心算法原语一览

| # | 算法原语 | 代码位置 | 核心价值 |
|---|---|---|---|
| 1 | **双时间轴事实与非破坏式冲突失效** | [`engram/types.py`](engram/types.py), [`engram/consolidate/conflict.py`](engram/consolidate/conflict.py) | 同时追踪*有效时间*（`valid_at`/`invalid_at`）与*事务时间*（`created_at`/`expired_at`）及 `supersedes` 演化链；新事实使旧事实失效而非硬删，原生支持 `as_of` 时点回溯。 |
| 2 | **低成本冲突消解阶梯** | [`engram/consolidate/conflict.py`](engram/consolidate/conflict.py) | 精确槽匹配 + 语义相似度 + 内容包含启发式处理绝大多数更新（**无需每条事实调 LLM**），仅在模糊带升级 LLM 裁决。 |
| 3 | **五路混合 RRF + 分段交叉编码重排** | [`engram/retrieve/hybrid.py`](engram/retrieve/hybrid.py), [`engram/retrieve/rerank.py`](engram/retrieve/rerank.py) | 融合稠密向量、BM25（含可检日期词）、查询条件化图邻近度、时近度与显著度；`rerank_long()` 对长会话按段落/句子分段打分取最优段，杜绝 512-token 静默截断。 |
| 4 | **亚线性读路径缩放** | [`engram/store/indexed.py`](engram/store/indexed.py), [`engram/store/lancedb_store.py`](engram/store/lancedb_store.py) | 纯标准库词法倒排 + 全局 `CorpusStats` + 槽补全、LanceDB Arrow 租户列过滤下推、图实体词项索引（`entities_by_terms`）与否定约束 O(1) 前置短路。 |
| 5 | **证据规划与混合上下文装配** | [`engram/retrieve/evidence.py`](engram/retrieve/evidence.py), [`engram/retrieve/excerpts.py`](engram/retrieve/excerpts.py), [`engram/memory.py`](engram/memory.py) | 实证发现：**事实 + 原文片段显著优于任一单一形态**。v0.2.0 新增单调摘要保留回补（`packing_summary_fallback`）、跨会话聚焦微摘录（`focused_excerpts`）与 `[EARLIER] → [LATEST]` 状态演进视图（`update_recency_anchor`）。 |
| 6 | **中文 CJK 双字召回与多人身份隔离** | [`engram/util.py`](engram/util.py), [`engram/embed/hashing.py`](engram/embed/hashing.py), [`engram/consolidate/llm_extractor.py`](engram/consolidate/llm_extractor.py) | 无词典重叠双字分词（`hashing-cjk2` + `content_term`）开箱支持中日韩检索；多人对话按发言人独立维护别名表，避免身份串线。 |
| 7 | **零依赖离线内核与诚实兜底** | [`scripts/check_zero_setup.py`](scripts/check_zero_setup.py) | 核心库**零第三方硬依赖**，无 API key 即可确定性跑通全流程与测试；BGE / LiteLLM / LanceDB / FastAPI / MCP 按需以 extras 插拔。 |

完整算法契约与历次正反实验台账（包含回滚与未达标记录）见 [`docs/algorithm-architecture.md`](docs/algorithm-architecture.md)、[`docs/architecture-optimization-map.zh-CN.md`](docs/architecture-optimization-map.zh-CN.md) 与 [`docs/engram-full-architecture-report.zh-CN.md`](docs/engram-full-architecture-report.zh-CN.md)。

---

## 60 秒零配置上手（无需 API Key）

```bash
git clone https://github.com/ly-wang19/engram.git
cd engram
python examples/quickstart.py        # 端到端 写入 -> 固化 -> 双时间轴检索
python scripts/check_zero_setup.py   # 零依赖冒烟 + 公开证据日志完整校验
```

直接从 GitHub 安装所需扩展组（官方发行包名为 **`engram-temporal`**，Python 导入名保持 **`engram`**）：

```bash
# 核心引擎 + MCP 服务（接入 Claude Code / Codex / Cursor）
pip install "engram-temporal[mcp] @ git+https://github.com/ly-wang19/engram.git"

# 完整全家桶（HTTP 服务 + 控制台 + MCP + 本地 BGE + LiteLLM + LanceDB）
pip install "engram-temporal[all] @ git+https://github.com/ly-wang19/engram.git"
```

> **包名提示**：本项目官方发行包名为 **`engram-temporal`**（切勿安装 PyPI / npm 上归属其他第三方项目的 `engram-memory`）。Python 代码内导入仍为 `import engram`。

```python
from engram import Config, Memory

mem = Memory()  # 或 Memory.open("./engram-store", config=Config(storage="lancedb"))
mem.add("我叫林微，目前在腾讯工作。", user_id="u1", event_time=1700000000)
mem.add("我刚跳槽了，现在在月之暗面工作。", user_id="u1", event_time=1710000000)
mem.consolidate()  # System-2：抽取事实、建双时间轴图谱、非破坏式失效旧槽

print(mem.search("林微现在在哪工作？", user_id="u1").answer())
# -> "月之暗面"

print(mem.as_of("林微在哪工作？", when=1705000000, user_id="u1").answer())
# -> "腾讯"（旧事实标记失效而非删除，随时可回溯历史时点）
```

---

## 接入 Claude Code / Codex / Cursor 或自托管部署

Engram 提供统一多租户服务（`MemoryService`）、**MCP 服务**、**TypeScript SDK**（`clients/typescript/`）、**OpenAI 兼容 `/v1/chat/completions` 代理**、**本地会话采集器（`engram-watch`）** 以及 **本地 Web 管理控制台**（支持提炼任务中心、带引用的可核查问答 `/v1/ask`、未决问题队列、完整体检与令牌确认的选择性遗忘）。

- **一键配置本地 MCP（无需外部服务，数据落盘 `~/.engram/data`）**：
  ```bash
  engram-agent-bootstrap --local --dry-run --namespace me
  engram-agent-bootstrap --local --namespace me
  ```
  或手动运行 `python -m engram.mcp`（各客户端接入模板见 [`docs/agent-adapters.md`](docs/agent-adapters.md)，跨智能体生命周期见 [`docs/cross-agent-memory.md`](docs/cross-agent-memory.md)）。
- **自动从本机 Claude Code / Codex 会话记录蒸馏长期记忆**：
  ```bash
  engram-watch --dry-run
  engram-watch --install --url http://127.0.0.1:8000 --key me --interval 30m
  ```
- **Docker 自托管（非 root、只读根文件系统、默认失败关闭鉴权）**：
  ```bash
  cp deploy/.env.example deploy/.env
  docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d --build
  curl -fsS http://127.0.0.1:8000/ready
  ```
  完整 HTTP 文档：[`API.md`](API.md) · 部署与备份升级手册：[`deploy/README.md`](deploy/README.md) · 安全策略：[`SECURITY.md`](SECURITY.md)。

---

## 自己复现每一个数字

```bash
# 1. 零依赖冒烟 + 公开证据日志校验
python scripts/check_zero_setup.py

# 2. 完整离线单元测试（950+ 用例，Linux & Windows CI 覆盖）
pytest

# 3. 读路径缩放与 LanceDB 租户过滤下推基准（纯离线确定性）
python eval/scaling.py --sizes 100,1000,5000 --trials 10

# 4. LongMemEval_S 检索召回评测（本地 BGE，无需 LLM API key）
python eval/longmemeval.py --mode recall --data s --limit 500

# 5. LongMemEval_S 全量 500 题端到端 QA（官方判分 prompt，同场对比 full_context）
#    可选开启 v0.2.0 读路径消融：--ablate +focused_excerpts,+update_recency_anchor,+packing_summary_fallback
python eval/bench.py --data s --limit 500 --systems engram_lean,full_context \
    --answerer volcano:doubao-seed-2-0-pro-260215 --judge deepseek \
    --extractor volcano:doubao-seed-1-6-flash-250615 --reasoning --persona \
    --chunks 2 --topk 15 --extract-k 8 --summ-k 28 --n-summaries 28
```

如果你在相同配置下无法复现我们公布的任何数字，这就是一个 bug——欢迎直接提 Issue。

---

## 引用（Citation）

如果 Engram 或评测套件对你的研究有帮助，欢迎引用：

```bibtex
@misc{wang2026engram,
  title         = {Less Context, More Accuracy: A Bi-Temporal Memory Engine for LLM Agents Where a Lean Retrieved Context Beats the Full History},
  author        = {Liuyin Wang},
  year          = {2026},
  eprint        = {2606.09900},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2606.09900}
}
```

## 开源与商业许可

Engram 采用 **双许可模式**：

- **开源使用 —— [GNU AGPL-3.0](LICENSE)**：可免费使用、学习、修改与自托管（含个人本地 MCP 使用与学术研究）。依据 AGPL §13，若修改后对外提供网络服务，须向用户以 AGPL 开放完整源码。
- **商业授权 —— [商业许可说明](COMMERCIAL-LICENSE.md)**：若用于闭源商业产品或不想承担 AGPL 网络源码公开义务的托管/SaaS 服务，需取得单独商业授权。
