"""Multi-node distributed KV-cache cluster routing simulator (Round-Robin vs Least-Loaded vs Session-Affinity)."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib

from .schema import TraceEvent
from .simulator import SimConfig, simulate_trace

ROUTERS = ("round_robin", "least_loaded", "session_affinity")


@dataclass
class ClusterMetrics:
    router: str
    policy: str
    num_workers: int
    workload: str
    hbm_hit_rate: float
    total_hit_rate: float
    mean_ttft_ms: float
    p95_ttft_ms: float
    p99_ttft_ms: float
    load_imbalance_ratio: float  # max_worker_blocks / avg_worker_blocks
    est_gpu_cost_per_1m_prompt_toks_usd: float


def _stable_bucket(key: str, n: int) -> int:
    digest = hashlib.blake2b(key.encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(digest, "big") % n


def simulate_cluster(
    events: list[TraceEvent],
    num_workers: int = 4,
    router: str = "session_affinity",
    policy: str = "session_aware",
    config: SimConfig | None = None,
) -> ClusterMetrics:
    """Route an Agentic trace across K GPU workers and aggregate cluster-wide KV hit rate & TTFT."""
    if router not in ROUTERS:
        raise ValueError(f"Unknown router '{router}'. Available: {ROUTERS}")
    if num_workers < 1:
        raise ValueError("num_workers must be >= 1")

    cfg = config or SimConfig()
    worker_events: list[list[TraceEvent]] = [[] for _ in range(num_workers)]
    worker_load: list[int] = [0 for _ in range(num_workers)]
    session_owner: dict[str, int] = {}

    for idx, ev in enumerate(events):
        if router == "round_robin":
            w = idx % num_workers
        elif router == "least_loaded":
            w = min(range(num_workers), key=lambda k: (worker_load[k], k))
        else:
            # session_affinity: route child subagents to their parent coordinator's worker to share Radix prefix,
            # with a 1.35x bounded-load safeguard to prevent hot-spotting.
            affinity_key = ev.parent_session_id or ev.session_id
            preferred = session_owner.get(affinity_key)
            if preferred is None:
                # Choose least-loaded among 2 consistent-hash choices (Power of Two Choices)
                c1 = _stable_bucket(affinity_key, num_workers)
                c2 = _stable_bucket(affinity_key + ":alt", num_workers)
                preferred = c1 if worker_load[c1] <= worker_load[c2] else c2
                session_owner[affinity_key] = preferred
            avg_load = (sum(worker_load) / num_workers) if any(worker_load) else 1.0
            if worker_load[preferred] > avg_load * 1.45 and worker_load[preferred] > 400:
                w = min(range(num_workers), key=lambda k: (worker_load[k], k))
            else:
                w = preferred
            session_owner[ev.session_id] = w

        worker_events[w].append(ev)
        worker_load[w] += len(ev.hash_ids)

    per_worker = [simulate_trace(we, policy=policy, config=cfg) for we in worker_events if we]
    tot_blocks = sum(m.total_prompt_blocks for m in per_worker)
    hbm_hits = sum(m.hbm_hit_blocks for m in per_worker)
    dram_hits = sum(m.dram_hit_blocks for m in per_worker)
    tot_reqs = sum(m.total_requests for m in per_worker)
    mean_ttft = sum(m.mean_ttft_ms * m.total_requests for m in per_worker) / max(1, tot_reqs)
    p95_ttft = max(m.p95_ttft_ms for m in per_worker) if per_worker else 0.0
    p99_ttft = max(m.p99_ttft_ms for m in per_worker) if per_worker else 0.0
    avg_worker_load = sum(worker_load) / num_workers
    imbalance = (max(worker_load) / avg_worker_load) if avg_worker_load > 0 else 1.0
    avg_cost = sum(m.est_gpu_cost_per_1m_prompt_toks_usd * m.total_prompt_blocks for m in per_worker) / max(1, tot_blocks)

    return ClusterMetrics(
        router=router,
        policy=policy,
        num_workers=num_workers,
        workload=events[0].workload if events else "empty",
        hbm_hit_rate=round(hbm_hits / max(1, tot_blocks), 4),
        total_hit_rate=round((hbm_hits + dram_hits) / max(1, tot_blocks), 4),
        mean_ttft_ms=round(mean_ttft, 2),
        p95_ttft_ms=round(p95_ttft, 2),
        p99_ttft_ms=round(p99_ttft, 2),
        load_imbalance_ratio=round(imbalance, 3),
        est_gpu_cost_per_1m_prompt_toks_usd=round(avg_cost, 4),
    )
