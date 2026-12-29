"""Unit, invariant, determinism, and policy-benchmark tests for AgentKVSim."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from agentkvsim.cli import main as cli_main, run_full_benchmark
from agentkvsim.cluster import simulate_cluster
from agentkvsim.schema import TraceEvent, load_jsonl, save_jsonl
from agentkvsim.simulator import POLICIES, SimConfig, simulate_trace
from agentkvsim.traces import WORKLOADS, generate_workload


class TestSchemaAndMooncakeCompat(unittest.TestCase):
    def test_mooncake_roundtrip_and_vanilla_fallback(self) -> None:
        events = generate_workload("react_coding_agent", seed=7)[:12]
        with tempfile.TemporaryDirectory() as tmp:
            full_path = Path(tmp) / "full.jsonl"
            vanilla_path = Path(tmp) / "vanilla.jsonl"
            self.assertEqual(save_jsonl(events, full_path, include_agentic=True), 12)
            self.assertEqual(save_jsonl(events, vanilla_path, include_agentic=False), 12)

            loaded_full = load_jsonl(full_path)
            self.assertEqual(loaded_full, events)

            # Vanilla Mooncake rows contain only timestamp, input_length, output_length, hash_ids
            first_raw = json.loads(vanilla_path.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(set(first_raw.keys()), {"timestamp", "input_length", "output_length", "hash_ids"})
            loaded_vanilla = load_jsonl(vanilla_path)
            self.assertEqual(len(loaded_vanilla), 12)
            self.assertEqual(loaded_vanilla[0].hash_ids, events[0].hash_ids)


class TestRadixInvariantsAndDeterminism(unittest.TestCase):
    def test_radix_prefix_chain_invariant(self) -> None:
        # Block 10 -> 20 -> 30. Request 2 has 99 -> 20 -> 30 (different root, same tail id).
        # Because root 99 misses, blocks 20 and 30 MUST NOT hit as a prefix chain.
        e1 = TraceEvent(
            timestamp=0,
            input_length=1536,
            output_length=64,
            hash_ids=(10, 20, 30),
            request_id="r1",
            session_id="s1",
            block_roles=("system", "history", "history"),
            next_state="waiting_tool",
            expected_resume_ms=2000,
        )
        e2 = TraceEvent(
            timestamp=500,
            input_length=1536,
            output_length=64,
            hash_ids=(99, 20, 30),
            request_id="r2",
            session_id="s2",
            block_roles=("system", "history", "history"),
            next_state="completed",
        )
        cfg = SimConfig(hbm_gib=4.0, dram_gib=0.0)
        m = simulate_trace([e1, e2], policy="lru", config=cfg)
        self.assertEqual(m.hbm_hit_blocks, 0)
        self.assertEqual(m.miss_blocks, 6)

    def test_deterministic_replay_across_all_policies(self) -> None:
        events = generate_workload("subagent_tree_fanout", seed=13)
        cfg = SimConfig(hbm_gib=1.5, dram_gib=16.0)
        for pol in POLICIES:
            m1 = simulate_trace(events, policy=pol, config=cfg)
            m2 = simulate_trace(events, policy=pol, config=cfg)
            self.assertEqual(m1, m2, f"Non-deterministic output for policy={pol}")


class TestPolicyPerformance(unittest.TestCase):
    def test_slko_beats_lru_under_chat_agent_contention(self) -> None:
        events = generate_workload("mixed_chat_agent_contention", seed=42)
        cfg = SimConfig(hbm_gib=16.0, dram_gib=128.0)
        lru = simulate_trace(events, policy="lru", config=cfg)
        slko_ev = simulate_trace(events, policy="slko_evict", config=cfg)
        slko = simulate_trace(events, policy="session_aware", config=cfg)
        oracle = simulate_trace(events, policy="belady_oracle", config=cfg)
        self.assertGreater(slko_ev.hbm_hit_rate, lru.hbm_hit_rate)
        self.assertGreaterEqual(oracle.hbm_hit_rate + 0.01, slko_ev.hbm_hit_rate)
        self.assertGreater(slko.hbm_hit_rate, lru.hbm_hit_rate)
        self.assertLess(slko.premature_evictions, lru.premature_evictions)
        self.assertLessEqual(slko.mean_ttft_ms, lru.mean_ttft_ms)

    def test_slko_beats_lru_on_long_tool_output_rag(self) -> None:
        events = generate_workload("long_tool_output_rag", seed=42)
        cfg = SimConfig(hbm_gib=16.0, dram_gib=128.0)
        lru = simulate_trace(events, policy="lru", config=cfg)
        slko_ev = simulate_trace(events, policy="slko_evict", config=cfg)
        slko = simulate_trace(events, policy="session_aware", config=cfg)
        self.assertGreater(slko_ev.hbm_hit_rate, lru.hbm_hit_rate)
        self.assertGreater(slko.hbm_hit_rate, lru.hbm_hit_rate)
        self.assertLess(slko.premature_evictions, lru.premature_evictions)

    def test_slko_reclaims_completed_sessions_on_bursty_idle(self) -> None:
        events = generate_workload("bursty_idle_sessions", seed=42)
        cfg = SimConfig(hbm_gib=16.0, dram_gib=128.0)
        lru = simulate_trace(events, policy="lru", config=cfg)
        slko = simulate_trace(events, policy="session_aware", config=cfg)
        self.assertGreater(slko.reclaimed_completed_blocks, 0)
        self.assertGreater(slko.hbm_hit_rate, lru.hbm_hit_rate)

    def test_session_affinity_cluster_beats_round_robin(self) -> None:
        events = generate_workload("subagent_tree_fanout", seed=42)
        cfg = SimConfig(hbm_gib=8.0, dram_gib=128.0)
        rr = simulate_cluster(events, num_workers=4, router="round_robin", policy="lru", config=cfg)
        aff = simulate_cluster(events, num_workers=4, router="session_affinity", policy="session_aware", config=cfg)
        self.assertGreater(aff.hbm_hit_rate, rr.hbm_hit_rate)
        self.assertLess(aff.mean_ttft_ms, rr.mean_ttft_ms)

    def test_all_workloads_and_cli_benchmark(self) -> None:
        self.assertGreaterEqual(len(WORKLOADS), 5)
        with tempfile.TemporaryDirectory() as tmp:
            out_json = Path(tmp) / "results.json"
            out_js = Path(tmp) / "data.js"
            rc = cli_main(["bench", "--hbm-gib", "16.0", "--out", str(out_json), "--out-js", str(out_js), "--traces-dir", str(Path(tmp) / "t")])
            self.assertEqual(rc, 0)
            self.assertTrue(out_json.exists())
            self.assertTrue(out_js.exists())
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(set(payload["workloads"].keys()), set(WORKLOADS.keys()))
            self.assertEqual(len(payload["capacity_sweep"]), 6)


if __name__ == "__main__":
    unittest.main()
