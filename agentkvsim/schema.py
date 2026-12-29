"""Mooncake FAST'25 compatible + Agentic-extended KV-cache trace schema and hardware/model profiles."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any, Iterable

BLOCK_ROLES = (
    "system",
    "tool_schema",
    "shared_prefix",
    "history",
    "tool_output",
    "user_turn",
)

SESSION_STATES = (
    "active",
    "waiting_tool",
    "idle",
    "completed",
)


@dataclass(frozen=True)
class ModelProfile:
    """KV-cache byte footprint and prefill compute rate for a target LLM."""

    name: str
    num_layers: int
    num_kv_heads: int
    head_dim: int
    dtype_bytes: int = 2  # FP16 / BF16
    prefill_toks_per_sec: float = 28_000.0  # Effective single-GPU prefill throughput (tok/s)
    decode_ms_per_tok: float = 18.0
    gpu_hourly_usd: float = 2.40  # e.g., 1x H100/H800 or equivalent cloud rate

    @property
    def kv_bytes_per_token(self) -> int:
        # 2 (K and V) * layers * kv_heads * head_dim * dtype_bytes
        return 2 * self.num_layers * self.num_kv_heads * self.head_dim * self.dtype_bytes

    def kv_mib_per_block(self, block_size: int = 512) -> float:
        return (self.kv_bytes_per_token * block_size) / (1024.0 * 1024.0)


MODEL_PROFILES: dict[str, ModelProfile] = {
    "qwen2.5-32b": ModelProfile(
        name="Qwen2.5-32B-Instruct (GQA-8, BF16)",
        num_layers=64,
        num_kv_heads=8,
        head_dim=128,
        dtype_bytes=2,
        prefill_toks_per_sec=26_000.0,
        decode_ms_per_tok=16.5,
        gpu_hourly_usd=2.20,
    ),
    "llama3-70b": ModelProfile(
        name="Llama-3.1-70B-Instruct (GQA-8, BF16)",
        num_layers=80,
        num_kv_heads=8,
        head_dim=128,
        dtype_bytes=2,
        prefill_toks_per_sec=16_000.0,
        decode_ms_per_tok=24.0,
        gpu_hourly_usd=4.40,
    ),
    "deepseek-r1-distill-14b": ModelProfile(
        name="DeepSeek-R1-Distill-Qwen-14B (GQA-8, BF16)",
        num_layers=48,
        num_kv_heads=8,
        head_dim=128,
        dtype_bytes=2,
        prefill_toks_per_sec=36_000.0,
        decode_ms_per_tok=11.0,
        gpu_hourly_usd=1.40,
    ),
}


@dataclass(frozen=True)
class HardwareSpec:
    """Multi-tier KV-cache storage capacities and transfer bandwidths (SGLang HiCache + Mooncake)."""

    hbm_gib: float = 16.0
    dram_gib: float = 128.0
    ssd_gib: float = 0.0
    hbm_bw_gbps: float = 2000.0
    dram_bw_gbps: float = 48.0  # PCIe Gen4/5 or RDMA pooled Mooncake DRAM
    ssd_bw_gbps: float = 6.0
    base_schedule_overhead_ms: float = 8.0

    def capacity_blocks(self, tier: str, model: ModelProfile, block_size: int = 512) -> int:
        gib = {"hbm": self.hbm_gib, "dram": self.dram_gib, "ssd": self.ssd_gib}[tier]
        if gib <= 0:
            return 0
        block_bytes = model.kv_bytes_per_token * block_size
        return max(1, int((gib * (1024**3)) // block_bytes))

    def transfer_ms(self, tier: str, num_blocks: int, model: ModelProfile, block_size: int = 512) -> float:
        if num_blocks <= 0 or tier == "hbm":
            return 0.0
        bw_gbps = self.dram_bw_gbps if tier == "dram" else self.ssd_bw_gbps
        total_bytes = num_blocks * model.kv_bytes_per_token * block_size
        return (total_bytes / (bw_gbps * 1e9)) * 1000.0


@dataclass(frozen=True)
class TraceEvent:
    """Single inference request in Mooncake FAST'25 + Agentic extended JSONL schema.

    Core Mooncake fields:
      - timestamp: arrival time in milliseconds
      - input_length: prompt tokens
      - output_length: generated decode tokens
      - hash_ids: ordered prefix-block hash sequence (length ~= ceil(input_length / block_size))

    Agentic extension fields:
      - request_id: unique id
      - session_id: logical agent/user session
      - parent_session_id: non-null when spawned as a subagent sharing an ancestor prefix
      - turn_index: 0-based turn within the session
      - block_roles: per-block semantic role matching hash_ids
      - next_state: session lifecycle state immediately AFTER this turn completes
      - expected_resume_ms: expected pause (e.g. tool execution latency) before next turn, or 0
      - workload: workload label
      - block_size: tokens per KV block (default 512, matching Mooncake FAST'25)
    """

    timestamp: int
    input_length: int
    output_length: int
    hash_ids: tuple[int, ...]
    request_id: str = ""
    session_id: str = "s0"
    parent_session_id: str | None = None
    turn_index: int = 0
    block_roles: tuple[str, ...] = ()
    next_state: str = "completed"
    expected_resume_ms: int = 0
    workload: str = "generic"
    block_size: int = 512

    def to_mooncake_dict(self, include_agentic: bool = True) -> dict[str, Any]:
        row: dict[str, Any] = {
            "timestamp": self.timestamp,
            "input_length": self.input_length,
            "output_length": self.output_length,
            "hash_ids": list(self.hash_ids),
        }
        if include_agentic:
            row.update(
                {
                    "request_id": self.request_id,
                    "session_id": self.session_id,
                    "parent_session_id": self.parent_session_id,
                    "turn_index": self.turn_index,
                    "block_roles": list(self.block_roles),
                    "next_state": self.next_state,
                    "expected_resume_ms": self.expected_resume_ms,
                    "workload": self.workload,
                    "block_size": self.block_size,
                }
            )
        return row

    @classmethod
    def from_dict(cls, raw: dict[str, Any], idx: int = 0) -> "TraceEvent":
        hash_ids = tuple(int(h) for h in raw["hash_ids"])
        raw_roles = raw.get("block_roles")
        if raw_roles and len(raw_roles) == len(hash_ids):
            roles = tuple(str(r) for r in raw_roles)
        else:
            # Graceful fallback for vanilla Mooncake traces without agentic annotations
            roles = tuple("system" if i < 2 else "history" for i in range(len(hash_ids)))
        return cls(
            timestamp=int(raw["timestamp"]),
            input_length=int(raw["input_length"]),
            output_length=int(raw["output_length"]),
            hash_ids=hash_ids,
            request_id=str(raw.get("request_id") or f"req-{idx:05d}"),
            session_id=str(raw.get("session_id") or f"session-{idx:05d}"),
            parent_session_id=raw.get("parent_session_id"),
            turn_index=int(raw.get("turn_index", 0)),
            block_roles=roles,
            next_state=str(raw.get("next_state", "completed")),
            expected_resume_ms=int(raw.get("expected_resume_ms", 0)),
            workload=str(raw.get("workload", "imported")),
            block_size=int(raw.get("block_size", 512)),
        )


def save_jsonl(events: Iterable[TraceEvent], path: str | Path, include_agentic: bool = True) -> int:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev.to_mooncake_dict(include_agentic=include_agentic), separators=(",", ":")) + "\n")
            count += 1
    return count


def load_jsonl(path: str | Path) -> list[TraceEvent]:
    events: list[TraceEvent] = []
    with Path(path).open("r", encoding="utf-8") as fh:
        for idx, line in enumerate(fh):
            line = line.strip()
            if not line:
                continue
            events.append(TraceEvent.from_dict(json.loads(line), idx=idx))
    events.sort(key=lambda e: (e.timestamp, e.request_id))
    return events


def dataclass_to_dict(obj: Any) -> dict[str, Any]:
    return asdict(obj)
