"""Event-driven Multi-Tier Radix Prefix-Tree KV-Cache Simulator & Session-Lifecycle-Aware KV Orchestrator (SLKO)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import math
from typing import Any

from .schema import HardwareSpec, MODEL_PROFILES, ModelProfile, TraceEvent

POLICIES = (
    "lru",
    "lfu",
    "ephemeral_bypass",
    "slko_evict",
    "session_aware",
    "belady_oracle",
)


@dataclass
class SimConfig:
    model_key: str = "qwen2.5-32b"
    hbm_gib: float = 12.0
    dram_gib: float = 96.0
    ssd_gib: float = 0.0
    dram_bw_gbps: float = 48.0
    ssd_bw_gbps: float = 6.0
    block_size: int = 512
    # SLKO (session_aware) parameters
    wait_pin_grace_ms: int = 15_000
    ephemeral_tool_threshold_blocks: int = 4
    reclaim_on_complete: bool = True
    proactive_prefetch: bool = True
    # Snapshot interval for timeline visualization
    timeline_points: int = 24

    def model(self) -> ModelProfile:
        return MODEL_PROFILES[self.model_key]

    def hardware(self) -> HardwareSpec:
        return HardwareSpec(
            hbm_gib=self.hbm_gib,
            dram_gib=self.dram_gib,
            ssd_gib=self.ssd_gib,
            dram_bw_gbps=self.dram_bw_gbps,
            ssd_bw_gbps=self.ssd_bw_gbps,
        )


@dataclass
class _BlockEntry:
    block_id: int
    parent_id: int | None
    role: str
    last_access_ts: int
    access_count: int = 1
    owner_sessions: set[str] = field(default_factory=set)
    children: set[int] = field(default_factory=set)
    ephemeral_run: bool = False


class _RadixTier:
    """Radix prefix-tree cache tier enforcing exact prefix-chain hit & leaf-first eviction invariants."""

    def __init__(self, name: str, capacity_blocks: int) -> None:
        self.name = name
        self.capacity = capacity_blocks
        self.entries: dict[int, _BlockEntry] = {}

    def __len__(self) -> int:
        return len(self.entries)

    def has_prefix_block(self, block_id: int, parent_id: int | None) -> bool:
        if block_id not in self.entries:
            return False
        if parent_id is not None and parent_id not in self.entries:
            return False
        return True

    def touch(self, block_id: int, ts: int, session_id: str, role: str, ephemeral_run: bool) -> None:
        entry = self.entries[block_id]
        entry.last_access_ts = ts
        entry.access_count += 1
        entry.owner_sessions.add(session_id)
        if role in ("system", "tool_schema", "shared_prefix"):
            entry.role = role
            entry.ephemeral_run = False
        elif not ephemeral_run:
            entry.ephemeral_run = False

    def insert(
        self,
        block_id: int,
        parent_id: int | None,
        ts: int,
        session_id: str,
        role: str,
        ephemeral_run: bool,
    ) -> None:
        if block_id in self.entries:
            self.touch(block_id, ts, session_id, role, ephemeral_run)
            return
        entry = _BlockEntry(
            block_id=block_id,
            parent_id=parent_id,
            role=role,
            last_access_ts=ts,
            access_count=1,
            owner_sessions={session_id},
            ephemeral_run=ephemeral_run,
        )
        self.entries[block_id] = entry
        if parent_id is not None and parent_id in self.entries:
            self.entries[parent_id].children.add(block_id)

    def leaves(self) -> list[_BlockEntry]:
        return [e for e in self.entries.values() if not e.children]

    def remove_leaf(self, block_id: int) -> _BlockEntry:
        entry = self.entries.pop(block_id)
        if entry.parent_id is not None and entry.parent_id in self.entries:
            self.entries[entry.parent_id].children.discard(block_id)
        return entry

    def detach_session_completed(self, session_id: str) -> list[_BlockEntry]:
        """Reclaim leaves exclusively owned by a completed session (bottom-up)."""
        removed: list[_BlockEntry] = []
        changed = True
        while changed:
            changed = False
            for bid, entry in list(self.entries.items()):
                entry.owner_sessions.discard(session_id)
            for bid, entry in list(self.entries.items()):
                if (
                    not entry.children
                    and not entry.owner_sessions
                    and entry.role not in ("system", "tool_schema")
                ):
                    removed.append(self.remove_leaf(bid))
                    changed = True
        return removed


@dataclass
class SimMetrics:
    policy: str
    workload: str
    model_key: str
    hbm_gib: float
    dram_gib: float
    hbm_capacity_blocks: int
    dram_capacity_blocks: int
    total_requests: int
    total_prompt_blocks: int
    hbm_hit_blocks: int
    dram_hit_blocks: int
    miss_blocks: int
    hbm_hit_rate: float
    total_hit_rate: float
    token_reuse_rate: float
    p50_ttft_ms: float
    p95_ttft_ms: float
    p99_ttft_ms: float
    mean_ttft_ms: float
    evictions_hbm: int
    premature_evictions: int  # Evicted while an owner session was waiting_tool, then missed later
    reclaimed_completed_blocks: int
    proactive_prefetches: int
    prefill_compute_sec: float
    est_gpu_cost_per_1m_prompt_toks_usd: float
    timeline: list[dict[str, Any]] = field(default_factory=list)


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return ordered[int(k)]
    return ordered[f] * (c - k) + ordered[c] * (k - f)


def _build_next_use_map(events: list[TraceEvent]) -> list[dict[int, int]]:
    """For Belady MIN oracle: for each request index i, map block_id -> next request index > i (or INF)."""
    next_seen: dict[int, int] = {}
    future_by_req: list[dict[int, int]] = [{} for _ in range(len(events))]
    for i in range(len(events) - 1, -1, -1):
        row = {}
        for bid in events[i].hash_ids:
            row[bid] = next_seen.get(bid, 10**9)
            next_seen[bid] = i
        future_by_req[i] = row
    return future_by_req


def _build_global_next_use(events: list[TraceEvent]) -> dict[int, list[int]]:
    positions: dict[int, list[int]] = defaultdict(list)
    for idx, ev in enumerate(events):
        for bid in ev.hash_ids:
            positions[bid].append(idx)
    return positions


def _next_use_after(positions: dict[int, list[int]], block_id: int, req_idx: int) -> int:
    lst = positions.get(block_id)
    if not lst:
        return 10**9
    lo, hi = 0, len(lst)
    while lo < hi:
        mid = (lo + hi) // 2
        if lst[mid] <= req_idx:
            lo = mid + 1
        else:
            hi = mid
    return lst[lo] if lo < len(lst) else 10**9


def simulate_trace(events: list[TraceEvent], policy: str = "session_aware", config: SimConfig | None = None) -> SimMetrics:
    """Simulate multi-tier Radix KV-cache behavior across an ordered trace of Agentic requests."""
    if policy not in POLICIES:
        raise ValueError(f"Unknown policy '{policy}'. Available: {POLICIES}")

    cfg = config or SimConfig()
    model = cfg.model()
    hw = cfg.hardware()
    hbm_cap = hw.capacity_blocks("hbm", model, cfg.block_size)
    dram_cap = hw.capacity_blocks("dram", model, cfg.block_size)

    hbm = _RadixTier("hbm", hbm_cap)
    dram = _RadixTier("dram", dram_cap)

    # Track live session lifecycles: session_id -> (state, resume_deadline_ts, last_blocks)
    session_state: dict[str, str] = {}
    session_pin_until: dict[str, int] = {}
    session_recent_prefix: dict[str, tuple[tuple[int, ...], tuple[str, ...]]] = {}

    # Track blocks evicted while their owner was actively waiting for a tool
    premature_evicted_blocks: set[int] = set()
    premature_eviction_hits = 0

    # Belady oracle lookup table
    next_use_positions = _build_global_next_use(events) if policy == "belady_oracle" else {}

    total_prompt_blocks = 0
    hbm_hit_blocks = 0
    dram_hit_blocks = 0
    miss_blocks = 0
    evictions_hbm = 0
    reclaimed_completed = 0
    proactive_prefetches = 0
    ttfts_ms: list[float] = []
    prefill_compute_sec = 0.0

    # Timeline sampling
    n_events = len(events)
    stride = max(1, n_events // max(1, cfg.timeline_points))
    timeline: list[dict[str, Any]] = []

    def is_pinned(entry: _BlockEntry, now_ts: int) -> bool:
        for sid in entry.owner_sessions:
            if session_state.get(sid) == "waiting_tool" and now_ts <= session_pin_until.get(sid, -1):
                return True
        return False

    def choose_victim(tier: _RadixTier, now_ts: int, req_idx: int, protected: set[int]) -> int | None:
        candidates = [e for e in tier.leaves() if e.block_id not in protected]
        if not candidates:
            return None

        if policy == "lru":
            victim = min(candidates, key=lambda e: (e.last_access_ts, e.block_id))
            return victim.block_id

        if policy == "lfu":
            victim = min(candidates, key=lambda e: (e.access_count, e.last_access_ts, e.block_id))
            return victim.block_id

        if policy == "ephemeral_bypass":
            # Evict ephemeral tool dumps before anything else, otherwise LRU
            victim = min(
                candidates,
                key=lambda e: (0 if e.ephemeral_run else 1, e.last_access_ts, e.block_id),
            )
            return victim.block_id

        if policy == "belady_oracle":
            victim = max(candidates, key=lambda e: (_next_use_after(next_use_positions, e.block_id, req_idx), -e.last_access_ts))
            return victim.block_id

        # policy in ("slko_evict", "session_aware")
        # Priority tiers (lowest score evicted FIRST):
        # 0: completed / ownerless non-system leaves
        # 1: ephemeral tool_output dumps (non-pinned or completed)
        # 2: unpinned idle history/user_turn leaves
        # 3: shared_prefix / multi-owner / system / tool_schema (ordered by refcount + recency)
        # 4: actively pinned waiting_tool prefix (evicted only as last resort, earliest expiry first)
        def slko_key(e: _BlockEntry) -> tuple[int, int, int, int]:
            live_owners = [s for s in e.owner_sessions if session_state.get(s) != "completed"]
            pinned = is_pinned(e, now_ts)
            if e.ephemeral_run and e.role == "tool_output":
                return (0 if not pinned else 1, len(live_owners), e.last_access_ts, e.block_id)
            if not live_owners and e.role not in ("system", "tool_schema"):
                return (0, 0, e.last_access_ts, e.block_id)
            if e.role in ("system", "tool_schema"):
                return (4, len(live_owners) + e.access_count, e.last_access_ts, e.block_id)
            if pinned:
                # Among pinned blocks, prefer keeping shared_prefix over single-turn tail
                role_rank = 1 if e.role == "shared_prefix" else 0
                return (3, role_rank + len(live_owners), e.last_access_ts, e.block_id)
            return (2, len(live_owners), e.last_access_ts, e.block_id)

        victim = min(candidates, key=slko_key)
        return victim.block_id

    def evict_if_needed(tier: _RadixTier, now_ts: int, req_idx: int, protected: set[int], spill_to: _RadixTier | None) -> None:
        nonlocal evictions_hbm
        while len(tier) >= tier.capacity and tier.capacity > 0:
            vid = choose_victim(tier, now_ts, req_idx, protected)
            if vid is None:
                break
            removed = tier.remove_leaf(vid)
            if tier.name == "hbm":
                evictions_hbm += 1
                if any(session_state.get(s) == "waiting_tool" for s in removed.owner_sessions):
                    premature_evicted_blocks.add(removed.block_id)
            if spill_to is not None and spill_to.capacity > 0 and not removed.ephemeral_run:
                # Spill only if parent is also present in spill tier (maintaining Radix invariant)
                if removed.parent_id is None or removed.parent_id in spill_to.entries:
                    evict_if_needed(spill_to, now_ts, req_idx, protected, spill_to=None)
                    if len(spill_to) < spill_to.capacity:
                        spill_to.insert(
                            removed.block_id,
                            removed.parent_id,
                            removed.last_access_ts,
                            next(iter(removed.owner_sessions), "spill"),
                            removed.role,
                            removed.ephemeral_run,
                        )

    def admit_block(
        tier: _RadixTier,
        bid: int,
        parent_id: int | None,
        now_ts: int,
        req_idx: int,
        session_id: str,
        role: str,
        ephemeral_run: bool,
        protected: set[int],
        spill_to: _RadixTier | None,
    ) -> bool:
        if tier.capacity <= 0:
            return False
        if parent_id is not None and parent_id not in tier.entries:
            return False
        if bid in tier.entries:
            tier.touch(bid, now_ts, session_id, role, ephemeral_run)
            return True
        if len(tier) >= tier.capacity:
            evict_if_needed(tier, now_ts, req_idx, protected, spill_to)
        if len(tier) < tier.capacity:
            tier.insert(bid, parent_id, now_ts, session_id, role, ephemeral_run)
            return True
        return False

    for req_idx, ev in enumerate(events):
        now_ts = ev.timestamp
        blocks = ev.hash_ids
        roles = ev.block_roles
        n_blocks = len(blocks)
        total_prompt_blocks += n_blocks

        # Identify long contiguous tool_output spans (> threshold blocks) as ephemeral
        tool_run_len = sum(1 for r in roles if r == "tool_output")
        is_large_tool_turn = tool_run_len >= cfg.ephemeral_tool_threshold_blocks

        # Proactive SLKO prefetch check: if session was waiting_tool and its prefix spilled to Mooncake DRAM,
        # asynchronous prefetch overlaps with the final ~250ms of tool execution!
        prefetched_this_req = 0
        if (
            policy == "session_aware"
            and cfg.proactive_prefetch
            and session_state.get(ev.session_id) == "waiting_tool"
            and ev.session_id in session_recent_prefix
        ):
            prev_blocks, prev_roles = session_recent_prefix[ev.session_id]
            protected_pf: set[int] = set()
            for idx_p, (pbid, prole) in enumerate(zip(prev_blocks, prev_roles)):
                pparent = prev_blocks[idx_p - 1] if idx_p > 0 else None
                if prole == "tool_output":
                    break
                if hbm.has_prefix_block(pbid, pparent):
                    protected_pf.add(pbid)
                elif dram.has_prefix_block(pbid, pparent):
                    if admit_block(hbm, pbid, pparent, now_ts, req_idx, ev.session_id, prole, False, protected_pf, spill_to=None):
                        protected_pf.add(pbid)
                        prefetched_this_req += 1
                        proactive_prefetches += 1
                else:
                    break

        # Exact Radix prefix match walk
        req_hbm_hits = 0
        req_dram_hits = 0
        req_misses = 0
        hbm_chain_alive = True
        dram_chain_alive = True
        protected: set[int] = set()

        for i, bid in enumerate(blocks):
            parent_id = blocks[i - 1] if i > 0 else None
            role = roles[i] if i < len(roles) else "history"
            ephemeral = (role == "tool_output" and is_large_tool_turn)

            if hbm_chain_alive and hbm.has_prefix_block(bid, parent_id):
                req_hbm_hits += 1
                hbm.touch(bid, now_ts, ev.session_id, role, ephemeral)
                protected.add(bid)
                if dram.has_prefix_block(bid, parent_id):
                    dram.touch(bid, now_ts, ev.session_id, role, ephemeral)
                continue

            hbm_chain_alive = False

            if dram_chain_alive and dram.has_prefix_block(bid, parent_id):
                req_dram_hits += 1
                if bid in premature_evicted_blocks:
                    premature_eviction_hits += 1
                    premature_evicted_blocks.discard(bid)
                dram.touch(bid, now_ts, ev.session_id, role, ephemeral)
                # Promote hit block back to HBM unless bypassed
                oracle_dead = (policy == "belady_oracle" and _next_use_after(next_use_positions, bid, req_idx) >= 10**9)
                skip_hbm = oracle_dead or (policy in ("ephemeral_bypass", "slko_evict", "session_aware") and ephemeral)
                if not skip_hbm:
                    if admit_block(hbm, bid, parent_id, now_ts, req_idx, ev.session_id, role, ephemeral, protected, spill_to=dram):
                        protected.add(bid)
                continue

            dram_chain_alive = False
            req_misses += 1
            if bid in premature_evicted_blocks:
                premature_eviction_hits += 1
                premature_evicted_blocks.discard(bid)

            # Admission after prefill computation
            oracle_dead = (policy == "belady_oracle" and _next_use_after(next_use_positions, bid, req_idx) >= 10**9)
            skip_hbm = oracle_dead or (policy in ("ephemeral_bypass", "slko_evict", "session_aware") and ephemeral)
            if not skip_hbm:
                if admit_block(hbm, bid, parent_id, now_ts, req_idx, ev.session_id, role, ephemeral, protected, spill_to=dram):
                    protected.add(bid)
            # Also mirror reusable prefix into L2 Mooncake DRAM pool (when DRAM configured)
            if dram.capacity > 0 and not ephemeral and not oracle_dead:
                admit_block(dram, bid, parent_id, now_ts, req_idx, ev.session_id, role, False, protected, spill_to=None)

        hbm_hit_blocks += req_hbm_hits
        dram_hit_blocks += req_dram_hits
        miss_blocks += req_misses

        # Compute realistic TTFT: scheduling overhead + DRAM fetch transfer + uncached prefill compute
        uncached_tokens = min(ev.input_length, req_misses * cfg.block_size)
        prefill_ms = (uncached_tokens / model.prefill_toks_per_sec) * 1000.0
        dram_fetch_ms = hw.transfer_ms("dram", req_dram_hits, model, cfg.block_size)
        # Note: proactive prefetch overlaps asynchronously with tool wait, so zero critical-path fetch stall!
        ttft_ms = hw.base_schedule_overhead_ms + dram_fetch_ms + prefill_ms
        ttfts_ms.append(ttft_ms)
        prefill_compute_sec += prefill_ms / 1000.0

        # Update session lifecycle state
        session_state[ev.session_id] = ev.next_state
        if ev.next_state == "waiting_tool":
            pin_window = min(cfg.wait_pin_grace_ms, max(2_000, ev.expected_resume_ms + 2_000))
            session_pin_until[ev.session_id] = now_ts + pin_window
            session_recent_prefix[ev.session_id] = (blocks, roles)
        elif ev.next_state == "completed":
            session_pin_until.pop(ev.session_id, None)
            session_recent_prefix.pop(ev.session_id, None)
            if policy in ("slko_evict", "session_aware") and cfg.reclaim_on_complete:
                freed = hbm.detach_session_completed(ev.session_id)
                reclaimed_completed += len(freed)
                if dram.capacity > 0:
                    dram.detach_session_completed(ev.session_id)

        if req_idx % stride == 0 or req_idx == n_events - 1:
            cum_hbm = hbm_hit_blocks / max(1, total_prompt_blocks)
            cum_tot = (hbm_hit_blocks + dram_hit_blocks) / max(1, total_prompt_blocks)
            timeline.append(
                {
                    "req": req_idx + 1,
                    "ts_s": round(now_ts / 1000.0, 2),
                    "hbm_hit_rate": round(cum_hbm * 100.0, 2),
                    "total_hit_rate": round(cum_tot * 100.0, 2),
                    "ttft_ms": round(ttft_ms, 2),
                    "hbm_used_pct": round((len(hbm) / max(1, hbm.capacity)) * 100.0, 1),
                }
            )

    total_hits = hbm_hit_blocks + dram_hit_blocks
    hbm_hit_rate = hbm_hit_blocks / max(1, total_prompt_blocks)
    total_hit_rate = total_hits / max(1, total_prompt_blocks)
    total_prompt_tokens = sum(e.input_length for e in events)
    # GPU cost per 1M prompt tokens based on prefill compute seconds + DRAM transfer GPU stall
    total_gpu_sec = sum(t / 1000.0 for t in ttfts_ms)
    cost_usd = (total_gpu_sec / 3600.0) * model.gpu_hourly_usd
    cost_per_1m = (cost_usd / max(1, total_prompt_tokens)) * 1_000_000.0

    workload_name = events[0].workload if events else "empty"
    return SimMetrics(
        policy=policy,
        workload=workload_name,
        model_key=cfg.model_key,
        hbm_gib=cfg.hbm_gib,
        dram_gib=cfg.dram_gib,
        hbm_capacity_blocks=hbm_cap,
        dram_capacity_blocks=dram_cap,
        total_requests=n_events,
        total_prompt_blocks=total_prompt_blocks,
        hbm_hit_blocks=hbm_hit_blocks,
        dram_hit_blocks=dram_hit_blocks,
        miss_blocks=miss_blocks,
        hbm_hit_rate=round(hbm_hit_rate, 4),
        total_hit_rate=round(total_hit_rate, 4),
        token_reuse_rate=round(total_hit_rate, 4),
        p50_ttft_ms=round(_percentile(ttfts_ms, 0.50), 2),
        p95_ttft_ms=round(_percentile(ttfts_ms, 0.95), 2),
        p99_ttft_ms=round(_percentile(ttfts_ms, 0.99), 2),
        mean_ttft_ms=round(sum(ttfts_ms) / max(1, len(ttfts_ms)), 2),
        evictions_hbm=evictions_hbm,
        premature_evictions=premature_eviction_hits,
        reclaimed_completed_blocks=reclaimed_completed,
        proactive_prefetches=proactive_prefetches,
        prefill_compute_sec=round(prefill_compute_sec, 3),
        est_gpu_cost_per_1m_prompt_toks_usd=round(cost_per_1m, 4),
        timeline=timeline,
    )
