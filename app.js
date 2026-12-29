import { BENCHMARK_DATA } from "./benchmark-data.js";

const I18N = {
  zh: {
    brandSub: "兼容 Mooncake 的 Agentic KV-Cache 仿真器与会话感知编排器 (SLKO)",
    workloadLabel: "负载场景",
    eyebrow: "魔搭 AI 公开赛 2027 · 推理经济性优化 · SGLang × Mooncake 赛道",
    heroTitle: "面向多轮 Agentic 负载的会话感知 KV Cache 编排与多级仿真基准",
    metaModel: "目标模型",
    metaTier: "多级存储配置",
    metaBlock: "单块 KV 显存",
    metaTrace: "Trace 规模",
    kpiSlkoFull: "SLKO + 异步预取 HBM 命中率",
    kpiSlkoEvict: "SLKO 纯淘汰 HBM 命中率",
    kpiPremature: "工具等待期误杀淘汰降幅",
    kpiCluster: "4 节点集群平均 TTFT",
    policyChartTitle: "KV 淘汰与编排策略实测对比",
    policyChartSub: "单机 RadixAttention 前缀树仿真（16 GiB HBM + 128 GiB Mooncake DRAM）",
    mHit: "HBM 命中率",
    mTtft: "平均 TTFT",
    mPrem: "误杀淘汰数",
    thPolicy: "调度策略",
    thHbm: "HBM 命中",
    thTot: "多级命中",
    thMean: "平均 TTFT",
    thP95: "P95 TTFT",
    thPrem: "误杀数",
    thCost: "$/1M Tok",
    sweepTitle: "HBM 容量扩展曲线 & 4 节点分布式路由",
    sweepSub: "混合对话 + 编码 Agent 竞争场景（8 GiB – 48 GiB GPU HBM）",
    clusterTitle: "4 节点分布式路由对比（每节点 8 GiB HBM 配额）",
    cHit: "HBM 命中率",
    cTtft: "平均 TTFT",
    cImb: "负载不均度",
    sandboxTitle: "浏览器实时 Radix KV-Cache 淘汰演练沙盒",
    sandboxSub: "交互式对比传统 LRU 与 SLKO 在工具等待挂起、16 块一次性长工具输出冲击及会话关闭回收下的显存块变化。",
    sbPolicy: "策略",
    sbCap: "HBM 槽位数",
    sbStep: "单步推进",
    sbRun: "连续运行 10 轮",
    sbReset: "重置",
    legSys: "系统/工具定义",
    legPin: "活跃锁定 (waiting_tool)",
    legHist: "会话历史前缀",
    legDump: "一次性长工具输出",
    legFree: "空闲/已回收",
    sbTurn: "当前轮次",
    sbHit: "HBM 命中率",
    sbPrem: "误杀淘汰次数",
    sbReclaim: "关闭立即回收块",
    sbLogTitle: "Trace 回放事件日志",
    reproTitle: "零依赖命令行复现与 Mooncake 兼容 Schema",
    reproSub: "纯 Python 3.11+ 标准库实现，一行命令生成 5 类 Agentic Trace 并复现页面全部实测指标。",
    footerTag: "AgentKVSim · Apache-2.0 · 魔搭 AI 公开赛 2027 (AIHT2027) 推理经济性赛道开源参赛作品",
  },
  en: {
    brandSub: "Mooncake-Compatible Agentic KV-Cache Simulator & Session-Aware Orchestrator",
    workloadLabel: "Workload",
    eyebrow: "ModelScope AIHT 2027 · Inference Economics · SGLang × Mooncake Track",
    heroTitle: "Session-Lifecycle-Aware KV Cache Orchestration for Agentic Workloads",
    metaModel: "Model Profile",
    metaTier: "Storage Hierarchy",
    metaBlock: "Block Footprint",
    metaTrace: "Trace Volume",
    kpiSlkoFull: "SLKO + Async Prefetch HBM Hit",
    kpiSlkoEvict: "SLKO Eviction-Only HBM Hit",
    kpiPremature: "Premature HBM Evictions Cut",
    kpiCluster: "4-Worker Cluster Mean TTFT",
    policyChartTitle: "Eviction & Orchestration Policy Benchmark",
    policyChartSub: "Single-node RadixAttention simulation (16 GiB HBM + 128 GiB Mooncake DRAM)",
    mHit: "HBM Hit %",
    mTtft: "Mean TTFT",
    mPrem: "Prem. Evict",
    thPolicy: "Policy",
    thHbm: "HBM Hit",
    thTot: "HBM+DRAM",
    thMean: "Mean TTFT",
    thP95: "P95 TTFT",
    thPrem: "Prem. Evict",
    thCost: "$/1M Tok",
    sweepTitle: "HBM Capacity Sweep & 4-Worker Routing",
    sweepSub: "Mixed Chat + Coding Agent contention across 8 GiB – 48 GiB GPU HBM",
    clusterTitle: "4-Worker Distributed Routing (8 GiB HBM / Worker)",
    cHit: "HBM Hit",
    cTtft: "Mean TTFT",
    cImb: "Load Imb.",
    sandboxTitle: "Live In-Browser Radix KV-Cache Eviction Sandbox",
    sandboxSub: "Compare how Vanilla LRU vs SLKO handles coding-agent tool pauses, huge ephemeral RAG dumps, and explicit session-close reclamation.",
    sbPolicy: "Policy",
    sbCap: "HBM Slots",
    sbStep: "Step Turn",
    sbRun: "Run 10 Turns",
    sbReset: "Reset",
    legSys: "System / Tools",
    legPin: "Pinned (waiting_tool)",
    legHist: "Session History",
    legDump: "Ephemeral Tool Dump",
    legFree: "Free / Reclaimed",
    sbTurn: "Turn",
    sbHit: "HBM Hit Rate",
    sbPrem: "Premature Evictions",
    sbReclaim: "Reclaimed Closed",
    sbLogTitle: "Trace Replay Event Stream",
    reproTitle: "Deterministic CLI Reproduction & Mooncake Schema",
    reproSub: "Zero third-party dependencies (Python 3.11+ stdlib). Generates Mooncake FAST'25 JSONL + Agentic lifecycle traces and reproduces every figure above.",
    footerTag: "AgentKVSim · Apache-2.0 · Open-Source Submission for ModelScope AI Hackathon Tour 2027 (AIHT2027)",
  },
};

const POLICY_META = {
  lru: { label: "Leaf-LRU (Baseline)", short: "LRU", color: "#64748b" },
  lfu: { label: "Leaf-LFU", short: "LFU", color: "#94a3b8" },
  ephemeral_bypass: { label: "Ephemeral Bypass", short: "Bypass", color: "#0284c7" },
  slko_evict: { label: "SLKO (Evict-Only)", short: "SLKO-Ev", color: "#4f46e5" },
  belady_oracle: { label: "Belady Oracle (L1)", short: "Oracle-L1", color: "#d97706" },
  session_aware: { label: "SLKO + Prefetch", short: "SLKO+PF", color: "#059669" },
};

const WORKLOAD_LABELS = {
  mixed_chat_agent_contention: { zh: "混合对话 + 编码 Agent 竞争", en: "Mixed Chat + Coding Contention" },
  long_tool_output_rag: { zh: "超长工具输出 RAG Agent", en: "Long Tool-Output RAG Agent" },
  react_coding_agent: { zh: "ReAct 多轮编码 Agent", en: "ReAct Coding Agent Loop" },
  subagent_tree_fanout: { zh: "多子代理前缀树扇出 (Swarm)", en: "Subagent Tree Fan-out" },
  bursty_idle_sessions: { zh: "突发活跃 vs 废弃空闲会话", en: "Bursty Active vs Idle Sessions" },
};

const WORKLOAD_DESCS_ZH = {
  mixed_chat_agent_contention: "160 个一次性短对话请求与 18 个多轮编码 Agent 并发竞争同一块 GPU HBM，在工具执行等待期持续冲击活跃前缀。",
  long_tool_output_rag: "多轮 RAG / 检索 Agent 每轮注入超长一次性网页/文档抓取结果，极易在传统 LRU 下冲刷掉高复用的共享前缀与系统提示词。",
  react_coding_agent: "ReAct 多轮代码编辑与测试闭环（read → edit → pytest），每轮伴随数秒工具阻塞窗口，验证活跃锁定与异步 DRAM→HBM 预取收益。",
  subagent_tree_fanout: "主代理向多个并发子代理广播共享仓库上下文前缀树（Tree Fan-out），检验共享分支保护与子树路由亲和性。",
  bursty_idle_sessions: "大量已结束但未显式释放的空闲僵尸会话与突发活跃多轮会话混跑，验证关闭即回收（Completed Reclamation）与异步预热效果。",
};

const state = {
  lang: "zh",
  workload: "mixed_chat_agent_contention",
  metric: "hbm_hit_rate",
};

const $ = (id) => document.getElementById(id);

function populateWorkloads() {
  const sel = $("workloadSelect");
  sel.innerHTML = "";
  Object.keys(BENCHMARK_DATA.workloads).forEach((key) => {
    const opt = document.createElement("option");
    opt.value = key;
    opt.textContent = WORKLOAD_LABELS[key]?.[state.lang] || key;
    if (key === state.workload) opt.selected = true;
    sel.appendChild(opt);
  });
}

function applyI18n() {
  const dict = I18N[state.lang];
  document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const k = el.getAttribute("data-i18n");
    if (dict[k]) el.textContent = dict[k];
  });
  populateWorkloads();
  renderAll();
}

function renderAll() {
  const w = BENCHMARK_DATA.workloads[state.workload];
  const lru = w.policies.lru;
  const slkoEv = w.policies.slko_evict;
  const slko = w.policies.session_aware;
  const oracle = w.policies.belady_oracle;
  const rr = w.cluster_4w.round_robin.lru;
  const aff = w.cluster_4w.session_affinity.session_aware;

  $("workloadDesc").textContent = state.lang === "zh"
    ? (WORKLOAD_DESCS_ZH[state.workload] || w.description)
    : w.description;
  $("metaModel").textContent = BENCHMARK_DATA.model_name;
  $("metaTier").textContent = `${BENCHMARK_DATA.default_hbm_gib} GiB HBM + ${BENCHMARK_DATA.default_dram_gib} GiB DRAM`;
  $("metaBlock").textContent = `${BENCHMARK_DATA.kv_mib_per_block_512} MiB / 512-tok block`;
  $("metaTrace").textContent = `${w.num_requests} reqs · ${(w.total_prompt_tokens / 1e6).toFixed(2)}M prompt toks · ${w.unique_sessions} sessions`;

  const gainMult = lru.hbm_hit_rate > 0 ? (slko.hbm_hit_rate / lru.hbm_hit_rate).toFixed(2) : "—";
  const oracleRatio = oracle.hbm_hit_rate > 0 ? Math.min(100, (slkoEv.hbm_hit_rate / oracle.hbm_hit_rate) * 100).toFixed(1) : "—";
  const premCut = lru.premature_evictions > 0 ? (((lru.premature_evictions - slko.premature_evictions) / lru.premature_evictions) * 100).toFixed(1) : "0.0";
  const ttftDrop = rr.mean_ttft_ms > 0 ? (((rr.mean_ttft_ms - aff.mean_ttft_ms) / rr.mean_ttft_ms) * 100).toFixed(1) : "0.0";

  $("kpiSlkoFull").textContent = `${(slko.hbm_hit_rate * 100).toFixed(1)}%`;
  $("kpiSlkoFullDelta").textContent = state.lang === "zh"
    ? `较 LRU (${(lru.hbm_hit_rate * 100).toFixed(1)}%) 提升 ${gainMult}×`
    : `${gainMult}× vs Leaf-LRU (${(lru.hbm_hit_rate * 100).toFixed(1)}%)`;

  $("kpiSlkoEvict").textContent = `${(slkoEv.hbm_hit_rate * 100).toFixed(1)}%`;
  $("kpiSlkoEvictDelta").textContent = state.lang === "zh"
    ? `达到单层 Belady 理论上限 (${(oracle.hbm_hit_rate * 100).toFixed(1)}%) 的 ${oracleRatio}%`
    : `${oracleRatio}% of L1 Belady Oracle (${(oracle.hbm_hit_rate * 100).toFixed(1)}%)`;

  $("kpiPremature").textContent = `-${premCut}%`;
  $("kpiPrematureDelta").textContent = state.lang === "zh"
    ? `误杀淘汰：${lru.premature_evictions} 次 (LRU) → ${slko.premature_evictions} 次 (SLKO)`
    : `${lru.premature_evictions} (LRU) → ${slko.premature_evictions} (SLKO)`;

  $("kpiCluster").textContent = `${aff.mean_ttft_ms.toFixed(1)} ms`;
  $("kpiClusterDelta").textContent = state.lang === "zh"
    ? `较轮询+LRU (${rr.mean_ttft_ms.toFixed(1)} ms) 降低 ${ttftDrop}% · 命中 ${(aff.hbm_hit_rate * 100).toFixed(1)}%`
    : `-${ttftDrop}% vs RR+LRU (${rr.mean_ttft_ms.toFixed(1)} ms) · ${(aff.hbm_hit_rate * 100).toFixed(1)}% HBM hit`;

  renderPolicyChart(w);
  renderPolicyTable(w);
  renderSweepChart();
  renderClusterCards(w);
}

function renderPolicyChart(w) {
  const keys = ["lru", "lfu", "ephemeral_bypass", "slko_evict", "belady_oracle", "session_aware"];
  const vals = keys.map((k) => {
    const v = w.policies[k][state.metric];
    return state.metric === "hbm_hit_rate" ? v * 100 : v;
  });
  const maxVal = Math.max(...vals, 1) * 1.16;
  const W = 560, H = 224, padL = 86, padR = 66, padT = 14, padB = 16;
  const innerW = W - padL - padR;
  const barH = 23, gap = 10;

  let bars = "";
  keys.forEach((k, idx) => {
    const y = padT + idx * (barH + gap);
    const val = vals[idx];
    const bw = Math.max(3, (val / maxVal) * innerW);
    const meta = POLICY_META[k];
    const formatted = state.metric === "hbm_hit_rate"
      ? `${val.toFixed(1)}%`
      : state.metric === "mean_ttft_ms"
        ? `${val.toFixed(1)} ms`
        : `${Math.round(val)}`;
    bars += `
      <text x="${padL - 8}" y="${y + 16}" text-anchor="end" fill="#334155" font-size="12" font-weight="600">${meta.short}</text>
      <rect x="${padL}" y="${y}" width="${innerW}" height="${barH}" rx="4" fill="#f1f5f9"/>
      <rect x="${padL}" y="${y}" width="${bw.toFixed(1)}" height="${barH}" rx="4" fill="${meta.color}"/>
      <text x="${(padL + bw + 7).toFixed(1)}" y="${y + 16}" fill="#0f172a" font-size="12" font-family="JetBrains Mono, monospace" font-weight="600">${formatted}</text>
    `;
  });

  $("policyChart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Policy Benchmark Bar Chart">${bars}</svg>`;
}

function renderPolicyTable(w) {
  const keys = ["lru", "lfu", "ephemeral_bypass", "slko_evict", "belady_oracle", "session_aware"];
  const tbody = $("policyTableBody");
  tbody.innerHTML = keys.map((k) => {
    const m = w.policies[k];
    const meta = POLICY_META[k];
    const cls = k === "session_aware" ? "row-highlight" : "";
    return `<tr class="${cls}">
      <td><span class="policy-pill"><i class="swatch" style="background:${meta.color}"></i>${meta.label}</span></td>
      <td class="num">${(m.hbm_hit_rate * 100).toFixed(1)}%</td>
      <td class="num">${(m.total_hit_rate * 100).toFixed(1)}%</td>
      <td class="num">${m.mean_ttft_ms.toFixed(1)} ms</td>
      <td class="num">${m.p95_ttft_ms.toFixed(1)} ms</td>
      <td class="num">${m.premature_evictions}</td>
      <td class="num">$${m.est_gpu_cost_per_1m_prompt_toks_usd.toFixed(3)}</td>
    </tr>`;
  }).join("");
}

function renderSweepChart() {
  const rows = BENCHMARK_DATA.capacity_sweep;
  const W = 480, H = 226, padL = 52, padR = 20, padT = 30, padB = 34;
  const plotLeft = padL + 12;
  const plotRight = W - padR - 8;
  const innerH = H - padT - padB;
  const maxY = 55;
  const xAt = (i) => plotLeft + (i / (rows.length - 1)) * (plotRight - plotLeft);
  const yAt = (pct) => padT + innerH - (Math.min(maxY, pct) / maxY) * innerH;

  let grid = "";
  [0, 15, 30, 45].forEach((tick) => {
    const y = yAt(tick);
    grid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3,3"/>
      <text x="${padL - 10}" y="${y + 4}" text-anchor="end" fill="#64748b" font-size="11" font-family="JetBrains Mono, monospace">${tick}%</text>`;
  });
  rows.forEach((r, i) => {
    const x = xAt(i);
    grid += `<text x="${x}" y="${H - 10}" text-anchor="middle" fill="#475569" font-size="11" font-family="JetBrains Mono, monospace">${r.hbm_gib}G</text>`;
  });

  const series = [
    { key: "lru", dash: "4,3" },
    { key: "slko_evict", dash: "" },
    { key: "belady_oracle", dash: "2,2" },
    { key: "session_aware", dash: "" },
  ];

  let lines = "";
  let legend = "";
  series.forEach((s, si) => {
    const meta = POLICY_META[s.key];
    const pts = rows.map((r, i) => `${xAt(i).toFixed(1)},${yAt(r[s.key].hbm_hit_rate * 100).toFixed(1)}`).join(" ");
    lines += `<polyline fill="none" stroke="${meta.color}" stroke-width="${s.key === "session_aware" ? 2.6 : 2}" stroke-dasharray="${s.dash}" points="${pts}"/>`;
    rows.forEach((r, i) => {
      lines += `<circle cx="${xAt(i).toFixed(1)}" cy="${yAt(r[s.key].hbm_hit_rate * 100).toFixed(1)}" r="3.4" fill="${meta.color}"/>`;
    });
    const lx = padL + si * 104;
    legend += `<rect x="${lx}" y="7" width="10" height="4" rx="2" fill="${meta.color}"/>
      <text x="${lx + 14}" y="12" fill="#334155" font-size="11" font-weight="600">${meta.short}</text>`;
  });

  $("sweepChart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="HBM Capacity Sweep Curve">${grid}${lines}${legend}</svg>`;
}

function renderClusterCards(w) {
  const dict = I18N[state.lang];
  $("clusterWorkloadTag").textContent = WORKLOAD_LABELS[state.workload]?.[state.lang] || state.workload;
  const routers = [
    { key: "round_robin", pol: "lru", title: "Round-Robin + LRU" },
    { key: "least_loaded", pol: "lru", title: "Least-Loaded + LRU" },
    { key: "session_affinity", pol: "session_aware", title: "Session-Affinity + SLKO", best: true },
  ];
  $("clusterGrid").innerHTML = routers.map((r) => {
    const c = w.cluster_4w[r.key][r.pol];
    return `<div class="cluster-card ${r.best ? "best" : ""}">
      <div class="cluster-name">${r.title}</div>
      <div class="cluster-stat"><span>${dict.cHit}</span><strong class="mono">${(c.hbm_hit_rate * 100).toFixed(1)}%</strong></div>
      <div class="cluster-stat"><span>${dict.cTtft}</span><strong class="mono">${c.mean_ttft_ms.toFixed(1)} ms</strong></div>
      <div class="cluster-stat"><span>${dict.cImb}</span><strong class="mono">${c.load_imbalance_ratio.toFixed(2)}×</strong></div>
    </div>`;
  }).join("");
}

/* ---------- Live In-Browser Radix KV-Cache Eviction Sandbox ---------- */
const SANDBOX_TRACE = [
  { sid: "agent-A", role: "sys", blocks: ["SYS-0", "SYS-1", "TOOL-0", "TOOL-1"], next: "waiting_tool", desc: "Agent-A starts coding task (loads 4 shared system/tool blocks)." },
  { sid: "agent-A", role: "hist", blocks: ["SYS-0", "SYS-1", "TOOL-0", "TOOL-1", "A-REPO0", "A-REPO1", "A-REPO2", "A-REPO3"], next: "waiting_tool", desc: "Agent-A reads repo context (4 blocks) and invokes pytest (waiting_tool)." },
  { sid: "agent-B", role: "hist", blocks: ["SYS-0", "SYS-1", "TOOL-0", "TOOL-1", "B-CTX0", "B-CTX1", "B-CTX2", "B-CTX3"], next: "waiting_tool", desc: "Agent-B starts parallel review session (4 blocks), invokes linter (waiting_tool)." },
  { sid: "chat-1", role: "dump", blocks: ["SYS-0", "C1-D0", "C1-D1", "C1-D2", "C1-D3", "C1-D4", "C1-D5", "C1-D6", "C1-D7"], next: "completed", desc: "One-shot chat-1 injects 8-block ephemeral web scrape dump and completes." },
  { sid: "chat-2", role: "dump", blocks: ["SYS-0", "C2-D0", "C2-D1", "C2-D2", "C2-D3", "C2-D4", "C2-D5", "C2-D6", "C2-D7"], next: "completed", desc: "One-shot chat-2 injects 8-block ephemeral log dump (pressure spike!)." },
  { sid: "agent-A", role: "hist", blocks: ["SYS-0", "SYS-1", "TOOL-0", "TOOL-1", "A-REPO0", "A-REPO1", "A-REPO2", "A-REPO3", "A-T2"], next: "waiting_tool", desc: "Agent-A resumes after pytest! Checks if pinned repo prefix survived." },
  { sid: "agent-B", role: "hist", blocks: ["SYS-0", "SYS-1", "TOOL-0", "TOOL-1", "B-CTX0", "B-CTX1", "B-CTX2", "B-CTX3", "B-T2"], next: "completed", desc: "Agent-B resumes after linter and completes session." },
  { sid: "chat-3", role: "dump", blocks: ["SYS-0", "C3-D0", "C3-D1", "C3-D2", "C3-D3", "C3-D4", "C3-D5"], next: "completed", desc: "One-shot chat-3 injects 6-block ephemeral dump and completes." },
  { sid: "agent-A", role: "hist", blocks: ["SYS-0", "SYS-1", "TOOL-0", "TOOL-1", "A-REPO0", "A-REPO1", "A-REPO2", "A-REPO3", "A-T2", "A-T3"], next: "waiting_tool", desc: "Agent-A turn 4: writes patch and runs final build check." },
  { sid: "agent-A", role: "hist", blocks: ["SYS-0", "SYS-1", "TOOL-0", "TOOL-1", "A-REPO0", "A-REPO1", "A-REPO2", "A-REPO3", "A-T2", "A-T3", "A-FINAL"], next: "completed", desc: "Agent-A completes task; SLKO immediately reclaims exclusive blocks." },
];

const sb = {
  turn: 0,
  tick: 0,
  cap: 24,
  policy: "slko",
  cache: new Map(), // id -> { id, role, sid, ts, pinned }
  sessions: new Map(),
  premEvictedSet: new Set(),
  hits: 0,
  total: 0,
  prem: 0,
  reclaimed: 0,
  logs: [],
};

function resetSandbox() {
  sb.turn = 0;
  sb.tick = 0;
  sb.cap = Number($("sandboxCap").value);
  sb.policy = $("sandboxPolicy").value;
  sb.cache.clear();
  sb.sessions.clear();
  sb.premEvictedSet.clear();
  sb.hits = 0;
  sb.total = 0;
  sb.prem = 0;
  sb.reclaimed = 0;
  sb.logs = [{ cls: "", text: `[init] policy=${sb.policy.toUpperCase()} hbm_slots=${sb.cap} ready.` }];
  renderSandbox();
}

function stepSandbox() {
  if (sb.turn >= SANDBOX_TRACE.length) return;
  const req = SANDBOX_TRACE[sb.turn];
  sb.turn += 1;
  sb.tick += 1;

  let reqHits = 0;
  let reqMiss = 0;
  let chainAlive = true;

  for (const bid of req.blocks) {
    sb.total += 1;
    const isSys = bid.startsWith("SYS-") || bid.startsWith("TOOL-");
    const isDump = req.role === "dump" && !isSys;
    if (chainAlive && sb.cache.has(bid)) {
      reqHits += 1;
      sb.hits += 1;
      const e = sb.cache.get(bid);
      e.ts = sb.tick;
      if (!isSys) e.sid = req.sid;
    } else {
      chainAlive = false;
      reqMiss += 1;
      if (sb.premEvictedSet.has(bid)) {
        sb.prem += 1;
        sb.premEvictedSet.delete(bid);
      }
      // SLKO bypasses ephemeral 6+ block tool dumps from polluting HBM
      if (sb.policy === "slko" && isDump) {
        continue;
      }
      while (sb.cache.size >= sb.cap) {
        const victim = pickSandboxVictim(req.blocks);
        if (!victim) break;
        sb.cache.delete(victim.id);
        if (sb.sessions.get(victim.sid) === "waiting_tool") {
          sb.premEvictedSet.add(victim.id);
        }
      }
      if (sb.cache.size < sb.cap) {
        sb.cache.set(bid, {
          id: bid,
          kind: isSys ? "sys" : isDump ? "dump" : "hist",
          sid: isSys ? "shared" : req.sid,
          ts: sb.tick,
        });
      }
    }
  }

  sb.sessions.set(req.sid, req.next);
  if (sb.policy === "slko" && req.next === "completed") {
    for (const [bid, e] of Array.from(sb.cache.entries())) {
      if (e.sid === req.sid && e.kind !== "sys") {
        sb.cache.delete(bid);
        sb.reclaimed += 1;
      }
    }
  }

  const cls = reqHits >= req.blocks.length - 2 ? "log-good" : reqHits === 0 ? "log-bad" : "log-warn";
  sb.logs.unshift({
    cls,
    text: `T${sb.turn} [${req.sid} -> ${req.next}] hit=${reqHits}/${req.blocks.length} miss=${reqMiss} | ${req.desc}`,
  });
  renderSandbox();
}

function pickSandboxVictim(activeBlocks) {
  const active = new Set(activeBlocks);
  const items = Array.from(sb.cache.values()).filter((e) => !active.has(e.id));
  if (!items.length) return null;
  if (sb.policy === "lru") {
    items.sort((a, b) => a.ts - b.ts);
    return items[0];
  }
  const rank = (e) => {
    if (e.kind === "dump") return 0;
    if (sb.sessions.get(e.sid) === "completed") return 1;
    if (e.kind === "sys") return 4;
    if (sb.sessions.get(e.sid) === "waiting_tool") return 3;
    return 2;
  };
  items.sort((a, b) => rank(a) - rank(b) || a.ts - b.ts);
  return items[0];
}

function renderSandbox() {
  const slots = Array.from(sb.cache.values());
  let html = "";
  for (let i = 0; i < sb.cap; i++) {
    const e = slots[i];
    if (!e) {
      html += `<div class="hbm-slot free"><span class="slot-id">SLOT ${i}</span><span class="slot-tag">free</span></div>`;
    } else {
      const pinned = sb.policy === "slko" && sb.sessions.get(e.sid) === "waiting_tool" && e.kind === "hist";
      const cls = pinned ? "pin" : e.kind;
      const tag = pinned ? "pinned" : e.kind === "sys" ? "shared" : e.sid;
      html += `<div class="hbm-slot ${cls}"><span class="slot-id">${e.id}</span><span class="slot-tag">${tag}</span></div>`;
    }
  }
  $("hbmGrid").innerHTML = html;
  $("sbTurn").textContent = `${sb.turn} / ${SANDBOX_TRACE.length}`;
  $("sbHit").textContent = `${sb.total ? ((sb.hits / sb.total) * 100).toFixed(1) : "0.0"}%`;
  $("sbPrem").textContent = String(sb.prem);
  $("sbReclaim").textContent = String(sb.reclaimed);
  $("sbLog").innerHTML = sb.logs.map((l) => `<li class="${l.cls}">${l.text}</li>`).join("");
}

function wireEvents() {
  $("workloadSelect").addEventListener("change", (e) => {
    state.workload = e.target.value;
    renderAll();
  });
  $("langToggle").addEventListener("click", () => {
    state.lang = state.lang === "zh" ? "en" : "zh";
    applyI18n();
  });
  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.metric = btn.getAttribute("data-metric");
      renderAll();
    });
  });
  $("sandboxPolicy").addEventListener("change", resetSandbox);
  $("sandboxCap").addEventListener("input", (e) => {
    $("sandboxCapVal").textContent = e.target.value;
    resetSandbox();
  });
  $("sbStep").addEventListener("click", stepSandbox);
  $("sbRun").addEventListener("click", () => {
    resetSandbox();
    while (sb.turn < SANDBOX_TRACE.length) stepSandbox();
  });
  $("sbReset").addEventListener("click", resetSandbox);
}

wireEvents();
applyI18n();
resetSandbox();
// Pre-run 6 turns so initial state visually demonstrates pinned coding-agent prefixes vs ephemeral dumps!
for (let i = 0; i < 6; i++) stepSandbox();
