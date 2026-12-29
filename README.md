# AgentKVSim — Agentic 负载 KV-Cache Trace 集、多级离线仿真器与会话感知编排器 (SLKO)

> **ModelScope AI Hackathon Tour 2027（魔搭 AI 公开赛 2027 · 推理经济性优化赛道）开源提交作品**
>
> **在线交互式仿真器与基准看板（Live Demo）：** https://houzhongyu.github.io/agent-kv-sim/

## 1. 背景与痛点（Why AgentKVSim）

在 SGLang RadixAttention 与 Mooncake 多级分布式 KV Cache（GPU HBM + 池化 Host DRAM）生产部署中，**多轮 Agentic 负载**与传统单轮 Chat 存在根本差异：

1. **工具调用挂起期的误杀淘汰（Premature Eviction during Tool Wait）**：编码/检索 Agent 执行工具（单测、编译、API 请求）需停顿 2–12 秒，传统 **Leaf-LRU** 仅看最近访问时间，极易在工具执行期间把活跃会话的共享仓库前缀淘汰，导致下一轮重算全部 Prefill。
2. **一次性超长工具输出污染缓存（Ephemeral Tool-Output Pollution）**：RAG/爬虫/日志工具单次返回 8k–22k Token 的一次性文本块，灌入 GPU HBM 后迅速冲刷掉所有可复用的系统提示词与多轮会话前缀。
3. **废弃/结束会话的僵尸驻留（Zombie KV Occupancy）**：单轮问答或已结束会话的 KV 块在 LRU 中被动滞留，挤占活跃多轮会话空间。
4. **缺少零 GPU 门槛的标准化评测地基**：难以在不占用大规模集群的前提下，对比不同 KV 淘汰策略、多级预取和跨机路由算法对命中率、TTFT 与百万 Token 推理成本的真实影响。

## 2. 核心设计

`AgentKVSim` 采用 **零第三方依赖（纯 Python 3.11+ 标准库）** 构建，完全兼容 **Mooncake FAST'25 JSONL 格式**（`timestamp`, `input_length`, `output_length`, `hash_ids`），并扩展了 Agentic 会话生命周期与块语义角色字段（`session_id`, `parent_session_id`, `block_roles`, `next_state`, `expected_resume_ms`）：

- **5 类可复现 Agentic 负载基准集（`agentkvsim/traces.py`）**：
  1. `mixed_chat_agent_contention`：160 条高频单轮对话冲击 18 个多轮编码 Agent。
  2. `long_tool_output_rag`：8k–22k Token 一次性长工具输出与可复用会话锚点交错。
  3. `react_coding_agent`：24 个多轮编码 Agent 伴随 2–9 秒编译/测试工具停顿。
  4. `subagent_tree_fanout`：12 个协调者各自扇出 4–6 个共享代码库前缀树的子 Agent。
  5. `bursty_idle_sessions`：活跃长会话与提前结束/废弃会话混合。
- **事件驱动多级前缀树仿真器（`agentkvsim/simulator.py`）**：严格执行 Radix 前缀链命中不变量（父块缺失则子块不可命中）与叶子优先淘汰，内置 6 种策略：
  - `lru`（SGLang 默认 Leaf-LRU 基线）
  - `lfu`（频次加权淘汰）
  - `ephemeral_bypass`（一次性大工具输出绕过 L1 HBM 准入）
  - `slko_evict`（**SLKO 纯淘汰版**：工具等待期宽限锁定 + 大工具输出降权 + `completed` 会话显式回收）
  - `session_aware`（**SLKO + 异步预取版**：在 `waiting_tool` 停顿尾部将溢出至 Mooncake L2 DRAM 的前缀异步预热回 HBM，隐藏 RDMA 传输延迟）
  - `belady_oracle`（离线先知单层 L1 HBM 理论上限）
- **多节点分布式路由仿真器（`agentkvsim/cluster.py`）**：对比 `round_robin`、`least_loaded` 与 **`session_affinity`**（父子 Agent 前缀亲和 + 二选一有界负载均衡）。

## 3. 可复现实测结果（Qwen2.5-32B BF16 · 16 GiB HBM + 128 GiB Mooncake DRAM · `seed=42`）

| 负载场景 | Leaf-LRU HBM 命中 | SLKO 纯淘汰 HBM 命中 | Belady L1 理论上限 | **SLKO + 异步预取** | 误杀淘汰降幅 (LRU→SLKO) | 4 节点平均 TTFT (RR+LRU → Aff+SLKO) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `mixed_chat_agent_contention` | `10.0%` | `20.1%` | `27.1%` | **`31.5%` (3.15×)** | `3,967 → 40` (**-99.0%**) | `447.3 ms → 386.3 ms` (**-13.6%**) |
| `long_tool_output_rag` | `21.9%` | `29.4%` | `37.1%` | **`45.9%` (2.10×)** | `1,601 → 0` (**-100.0%**) | `496.0 ms → 403.1 ms` (**-18.7%**) |
| `react_coding_agent` | `14.3%` | `21.4%` | `30.1%` | **`44.4%` (3.10×)** | `5,336 → 56` (**-99.0%**) | `554.0 ms → 424.2 ms` (**-23.4%**) |
| `subagent_tree_fanout` | `49.4%` | `65.1%` | `70.7%` | **`75.5%` (1.53×)** | `1,918 → 298` (**-84.5%**) | `287.8 ms → 164.7 ms` (**-42.8%**) |
| `bursty_idle_sessions` | `16.3%` | `20.0%` | `38.9%` | **`81.7%` (5.01×)** | `3,406 → 0` (**-100.0%**) | `343.9 ms → 130.2 ms` (**-62.1%**) |

> 关键发现：`SLKO-Evict` 在全部 5 类负载上严格满足 `LRU < SLKO-Evict ≤ Belady Oracle L1`（例如 `subagent_tree_fanout` 达到单层理论上限的 `92.1%`）；当结合 `waiting_tool` 生命周期信号与 Mooncake L2 DRAM 异步预热时，**有效 HBM 就绪命中率进一步突破单层 L1 理论上限**，在 4 节点集群下将平均 TTFT 降低 `13.6%–62.1%`，同时负载均衡度控制在 `1.03×–1.24×`。

## 4. 一键复现

```bash
# 1. 运行全部单元测试、Radix 前缀不变量与策略优势验证（8/8 通过）
python3 -m unittest discover -s tests -v

# 2. 生成全部 5 类 Mooncake 兼容 Agentic JSONL Trace
python3 -m agentkvsim generate --workload all --seed 42 --out traces/

# 3. 对任意 Mooncake 或 Agentic JSONL Trace 执行 6 种策略离线回放
python3 -m agentkvsim replay --trace traces/mixed_chat_agent_contention.jsonl --hbm-gib 16 --dram-gib 128

# 4. 完整复现单机、HBM 容量扫描与 4 节点集群基准数据
python3 -m agentkvsim bench --hbm-gib 16.0 --dram-gib 128.0 --out benchmarks/results.json --out-js benchmark-data.js
```

## 5. 目录结构

- `agentkvsim/schema.py` — Mooncake FAST'25 + Agentic JSONL 协议与 Qwen2.5-32B / Llama-3.1-70B / DeepSeek-R1-14B KV 显存模型
- `agentkvsim/traces.py` — 5 类确定性 Agentic 负载 Trace 生成器
- `agentkvsim/simulator.py` — 多级 Radix 前缀树 KV 仿真器与 6 种调度策略（含 SLKO 与 Belady Oracle）
- `agentkvsim/cluster.py` — 多节点分布式 KV 路由仿真器
- `agentkvsim/cli.py` — 命令行工具 (`generate` / `replay` / `bench`)
- `tests/test_agentkvsim.py` — 8 项自动化测试（格式兼容、前缀不变量、确定性、策略 dominance）
- `index.html` / `styles.css` / `app.js` / `benchmark-data.js` — 浏览器端交互式基准看板与 Radix 淘汰演练沙盒

## 6. 开源协议

Apache License 2.0（详见 `LICENSE`）。
