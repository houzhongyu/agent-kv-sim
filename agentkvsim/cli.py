"""CLI entrypoint for AgentKVSim: generate traces, replay Mooncake JSONL, sweep HBM budgets & run benchmarks."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from .cluster import ROUTERS, simulate_cluster
from .schema import MODEL_PROFILES, load_jsonl, save_jsonl
from .simulator import POLICIES, SimConfig, simulate_trace
from .traces import WORKLOADS, generate_workload


def run_full_benchmark(
    seed: int = 42,
    hbm_gib: float = 16.0,
    dram_gib: float = 128.0,
    model_key: str = "qwen2.5-32b",
    out_json: str | Path | None = None,
    out_js: str | Path | None = None,
    traces_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Run deterministic end-to-end single-node, HBM capacity sweep, and 4-node cluster benchmarks.

    Default HBM=16.0 GiB (128 blocks = 65,536 tokens on Qwen2.5-32B BF16, matching typical H100/H800
    remaining KV-cache budget alongside model weights) and DRAM=128.0 GiB Mooncake pool.
    """
    cfg = SimConfig(model_key=model_key, hbm_gib=hbm_gib, dram_gib=dram_gib)
    workload_results: dict[str, Any] = {}

    for wname, (wdesc, _) in WORKLOADS.items():
        events = generate_workload(wname, seed=seed)
        if traces_dir is not None:
            save_jsonl(events, Path(traces_dir) / f"{wname}.jsonl", include_agentic=True)

        policy_rows = {}
        for pol in POLICIES:
            m = simulate_trace(events, policy=pol, config=cfg)
            policy_rows[pol] = asdict(m)

        # Cluster comparison (4 workers, 8 GiB HBM quota per worker)
        cluster_cfg = SimConfig(model_key=model_key, hbm_gib=max(8.0, hbm_gib * 0.5), dram_gib=dram_gib)
        cluster_rows = {}
        for rtr in ROUTERS:
            cm_lru = simulate_cluster(events, num_workers=4, router=rtr, policy="lru", config=cluster_cfg)
            cm_slko = simulate_cluster(events, num_workers=4, router=rtr, policy="session_aware", config=cluster_cfg)
            cluster_rows[rtr] = {"lru": asdict(cm_lru), "session_aware": asdict(cm_slko)}

        workload_results[wname] = {
            "description": wdesc,
            "num_requests": len(events),
            "total_prompt_tokens": sum(e.input_length for e in events),
            "unique_sessions": len({e.session_id for e in events}),
            "policies": policy_rows,
            "cluster_4w": cluster_rows,
        }

    # HBM capacity sweep on the flagship mixed_chat_agent_contention workload
    sweep_events = generate_workload("mixed_chat_agent_contention", seed=seed)
    sweep_gibs = [8.0, 12.0, 16.0, 24.0, 32.0, 48.0]
    capacity_sweep = []
    for gib in sweep_gibs:
        scfg = SimConfig(model_key=model_key, hbm_gib=gib, dram_gib=dram_gib)
        row: dict[str, Any] = {"hbm_gib": gib}
        for pol in ("lru", "lfu", "ephemeral_bypass", "slko_evict", "session_aware", "belady_oracle"):
            m = simulate_trace(sweep_events, policy=pol, config=scfg)
            row[pol] = {
                "hbm_hit_rate": m.hbm_hit_rate,
                "total_hit_rate": m.total_hit_rate,
                "p95_ttft_ms": m.p95_ttft_ms,
                "premature_evictions": m.premature_evictions,
            }
        capacity_sweep.append(row)

    payload = {
        "schema_version": "1.0",
        "seed": seed,
        "model_key": model_key,
        "model_name": MODEL_PROFILES[model_key].name,
        "kv_mib_per_block_512": round(MODEL_PROFILES[model_key].kv_mib_per_block(512), 2),
        "default_hbm_gib": hbm_gib,
        "default_dram_gib": dram_gib,
        "workloads": workload_results,
        "capacity_sweep": capacity_sweep,
    }

    if out_json is not None:
        target = Path(out_json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if out_js is not None:
        target_js = Path(out_js)
        target_js.parent.mkdir(parents=True, exist_ok=True)
        target_js.write_text(
            "// Auto-generated from deterministic Python benchmark (`python3 -m agentkvsim bench`)\n"
            f"export const BENCHMARK_DATA = {json.dumps(payload, separators=(',', ':'))};\n",
            encoding="utf-8",
        )

    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agentkvsim",
        description="Mooncake-compatible Agentic KV-Cache Trace Suite, Replayer & Session-Aware Orchestrator Simulator",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate", help="Generate deterministic Mooncake+Agentic JSONL trace files")
    p_gen.add_argument("--workload", default="all", help="Workload name or 'all'")
    p_gen.add_argument("--seed", type=int, default=42)
    p_gen.add_argument("--out", default="traces")
    p_gen.add_argument("--vanilla-mooncake", action="store_true", help="Strip agentic extension fields")

    p_rep = sub.add_parser("replay", help="Replay a Mooncake/Agentic JSONL trace under one or all policies")
    p_rep.add_argument("--trace", required=True)
    p_rep.add_argument("--policy", default="all", help=f"Policy ({', '.join(POLICIES)}) or 'all'")
    p_rep.add_argument("--model", default="qwen2.5-32b", choices=sorted(MODEL_PROFILES))
    p_rep.add_argument("--hbm-gib", type=float, default=16.0)
    p_rep.add_argument("--dram-gib", type=float, default=128.0)

    p_bench = sub.add_parser("bench", help="Run full multi-workload + HBM sweep + 4-node cluster benchmark")
    p_bench.add_argument("--seed", type=int, default=42)
    p_bench.add_argument("--model", default="qwen2.5-32b", choices=sorted(MODEL_PROFILES))
    p_bench.add_argument("--hbm-gib", type=float, default=16.0)
    p_bench.add_argument("--dram-gib", type=float, default=128.0)
    p_bench.add_argument("--out", default="benchmarks/results.json")
    p_bench.add_argument("--out-js", default=None)
    p_bench.add_argument("--traces-dir", default="traces")

    args = parser.parse_args(argv)

    if args.cmd == "generate":
        names = list(WORKLOADS.keys()) if args.workload == "all" else [args.workload]
        for name in names:
            events = generate_workload(name, seed=args.seed)
            out_path = Path(args.out) / f"{name}.jsonl"
            n = save_jsonl(events, out_path, include_agentic=not args.vanilla_mooncake)
            print(f"Wrote {n} requests -> {out_path}")
        return 0

    if args.cmd == "replay":
        events = load_jsonl(args.trace)
        cfg = SimConfig(model_key=args.model, hbm_gib=args.hbm_gib, dram_gib=args.dram_gib)
        pols = list(POLICIES) if args.policy == "all" else [args.policy]
        print(f"Replaying {args.trace} ({len(events)} reqs, HBM={args.hbm_gib} GiB, DRAM={args.dram_gib} GiB, model={args.model})")
        print(f"{'Policy':<18} {'HBM Hit':>9} {'Tot Hit':>9} {'P50 ms':>8} {'P95 ms':>8} {'PremEvict':>10} {'$/1M tok':>9}")
        for pol in pols:
            m = simulate_trace(events, policy=pol, config=cfg)
            print(
                f"{pol:<18} {m.hbm_hit_rate*100:>8.2f}% {m.total_hit_rate*100:>8.2f}% "
                f"{m.p50_ttft_ms:>8.1f} {m.p95_ttft_ms:>8.1f} {m.premature_evictions:>10d} ${m.est_gpu_cost_per_1m_prompt_toks_usd:>8.4f}"
            )
        return 0

    if args.cmd == "bench":
        data = run_full_benchmark(
            seed=args.seed,
            hbm_gib=args.hbm_gib,
            dram_gib=args.dram_gib,
            model_key=args.model,
            out_json=args.out,
            out_js=args.out_js,
            traces_dir=args.traces_dir,
        )
        print(f"Benchmark complete ({len(data['workloads'])} workloads, model={data['model_name']}) -> {args.out}")
        for wname, wdata in data["workloads"].items():
            lru = wdata["policies"]["lru"]
            slko_ev = wdata["policies"]["slko_evict"]
            slko = wdata["policies"]["session_aware"]
            oracle = wdata["policies"]["belady_oracle"]
            print(
                f"  {wname:<28} | LRU={lru['hbm_hit_rate']*100:5.1f}% Prem={lru['premature_evictions']:4d} "
                f"| SLKO-Ev={slko_ev['hbm_hit_rate']*100:5.1f}% Prem={slko_ev['premature_evictions']:4d} "
                f"| OracleL1={oracle['hbm_hit_rate']*100:5.1f}% "
                f"| SLKO+Prefetch={slko['hbm_hit_rate']*100:5.1f}% P95={slko['p95_ttft_ms']:5.1f}ms"
            )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
