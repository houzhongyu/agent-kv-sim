"""Deterministic realistic Agentic workload trace generators (Mooncake-compatible + lifecycle metadata)."""

from __future__ import annotations

import hashlib
import random
from typing import Callable

from .schema import TraceEvent


def _chain_hash(parent: int, token_tag: str) -> int:
    """Prefix-chained 60-bit integer hash matching RadixAttention block identity."""
    digest = hashlib.blake2b(f"{parent}:{token_tag}".encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") & ((1 << 60) - 1)


def _extend_chain(prefix_hashes: list[int], prefix_roles: list[str], count: int, role: str, tag_base: str) -> tuple[list[int], list[str]]:
    hashes = list(prefix_hashes)
    roles = list(prefix_roles)
    parent = hashes[-1] if hashes else 0
    for i in range(count):
        parent = _chain_hash(parent, f"{role}:{tag_base}:{i}")
        hashes.append(parent)
        roles.append(role)
    return hashes, roles


def gen_react_coding_agent(seed: int = 42, num_sessions: int = 24, block_size: int = 512) -> list[TraceEvent]:
    """Multi-turn coding agents with shared system/tool schemas, repo context, and 2-9s tool pauses."""
    rng = random.Random(seed)
    # 3 shared coding-agent system+tool_schema prefixes across 24 sessions
    sys_prefixes: list[tuple[list[int], list[str]]] = []
    for p in range(3):
        h, r = _extend_chain([], [], 3, "system", f"coding-sys-{p}")
        h, r = _extend_chain(h, r, 4, "tool_schema", f"coding-tools-{p}")
        sys_prefixes.append((h, r))

    events: list[TraceEvent] = []
    req_idx = 0
    for s in range(num_sessions):
        t = rng.randint(0, 18_000)
        base_h, base_r = sys_prefixes[s % len(sys_prefixes)]
        # Repo context unique to this coding session (8-14 blocks = 4k-7k tokens)
        repo_blocks = rng.randint(8, 14)
        cur_h, cur_r = _extend_chain(base_h, base_r, repo_blocks, "shared_prefix", f"repo-{s}")
        turns = rng.randint(6, 10)
        for turn in range(turns):
            # Each turn adds assistant thought + tool output (some turns have large pytest/build logs)
            if turn > 0:
                is_big_log = rng.random() < 0.35
                tool_blocks = rng.randint(6, 14) if is_big_log else rng.randint(1, 3)
                cur_h, cur_r = _extend_chain(cur_h, cur_r, tool_blocks, "tool_output", f"s{s}-t{turn}-tool")
            cur_h, cur_r = _extend_chain(cur_h, cur_r, 1, "history", f"s{s}-t{turn}-msg")

            is_last = turn == turns - 1
            wait_ms = 0 if is_last else rng.randint(2_200, 9_500)
            events.append(
                TraceEvent(
                    timestamp=t,
                    input_length=len(cur_h) * block_size - rng.randint(0, block_size // 2),
                    output_length=rng.randint(120, 420),
                    hash_ids=tuple(cur_h),
                    request_id=f"react-{req_idx:05d}",
                    session_id=f"coding-{s:03d}",
                    turn_index=turn,
                    block_roles=tuple(cur_r),
                    next_state="completed" if is_last else "waiting_tool",
                    expected_resume_ms=wait_ms,
                    workload="react_coding_agent",
                    block_size=block_size,
                )
            )
            req_idx += 1
            t += wait_ms + rng.randint(350, 900)

    events.sort(key=lambda e: (e.timestamp, e.request_id))
    return events


def gen_long_tool_output_rag(seed: int = 42, num_sessions: int = 28, block_size: int = 512) -> list[TraceEvent]:
    """Agents interleaving reusable instructions with massive 10k-24k token one-shot tool/RAG dumps."""
    rng = random.Random(seed + 101)
    sys_h, sys_r = _extend_chain([], [], 4, "system", "rag-agent-sys")
    sys_h, sys_r = _extend_chain(sys_h, sys_r, 4, "tool_schema", "rag-agent-tools")

    events: list[TraceEvent] = []
    req_idx = 0
    for s in range(num_sessions):
        t = rng.randint(0, 22_000)
        # Session anchor (6-10 blocks) reused across all turns in this session
        anchor_h, anchor_r = _extend_chain(sys_h, sys_r, rng.randint(6, 10), "shared_prefix", f"rag-anchor-{s}")
        turns = rng.randint(5, 8)
        summary_h, summary_r = list(anchor_h), list(anchor_r)

        for turn in range(turns):
            # Ephemeral tool dump attached to THIS request only (e.g., 16-44 blocks = 8k-22k tokens!),
            # followed by compact distilled summary carried into subsequent turns.
            ephemeral_blocks = rng.randint(14, 38) if rng.random() < 0.55 else rng.randint(2, 6)
            req_h, req_r = _extend_chain(summary_h, summary_r, ephemeral_blocks, "tool_output", f"rag-dump-{s}-{turn}")
            req_h, req_r = _extend_chain(req_h, req_r, 1, "user_turn", f"rag-q-{s}-{turn}")

            is_last = turn == turns - 1
            wait_ms = 0 if is_last else rng.randint(1_500, 6_500)
            events.append(
                TraceEvent(
                    timestamp=t,
                    input_length=len(req_h) * block_size - rng.randint(0, 200),
                    output_length=rng.randint(140, 380),
                    hash_ids=tuple(req_h),
                    request_id=f"rag-{req_idx:05d}",
                    session_id=f"rag-{s:03d}",
                    turn_index=turn,
                    block_roles=tuple(req_r),
                    next_state="completed" if is_last else "waiting_tool",
                    expected_resume_ms=wait_ms,
                    workload="long_tool_output_rag",
                    block_size=block_size,
                )
            )
            req_idx += 1
            # Next turn keeps compact distilled history instead of raw dump
            summary_h, summary_r = _extend_chain(summary_h, summary_r, 1, "history", f"rag-sum-{s}-{turn}")
            t += wait_ms + rng.randint(400, 1_100)

    events.sort(key=lambda e: (e.timestamp, e.request_id))
    return events


def gen_subagent_tree_fanout(seed: int = 42, num_trees: int = 12, block_size: int = 512) -> list[TraceEvent]:
    """Coordinator builds a deep shared context, then spawns 4-6 parallel subagents branching from it."""
    rng = random.Random(seed + 202)
    sys_h, sys_r = _extend_chain([], [], 4, "system", "swarm-sys")
    sys_h, sys_r = _extend_chain(sys_h, sys_r, 3, "tool_schema", "swarm-tools")

    events: list[TraceEvent] = []
    req_idx = 0
    for tree in range(num_trees):
        t0 = rng.randint(0, 16_000)
        parent_id = f"coord-{tree:03d}"
        # Coordinator builds a 16-24 block shared repository/spec prefix
        shared_h, shared_r = _extend_chain(sys_h, sys_r, rng.randint(16, 24), "shared_prefix", f"coord-ctx-{tree}")
        events.append(
            TraceEvent(
                timestamp=t0,
                input_length=len(shared_h) * block_size,
                output_length=rng.randint(250, 500),
                hash_ids=tuple(shared_h),
                request_id=f"tree-{req_idx:05d}",
                session_id=parent_id,
                turn_index=0,
                block_roles=tuple(shared_r),
                next_state="waiting_tool",
                expected_resume_ms=8_000,
                workload="subagent_tree_fanout",
                block_size=block_size,
            )
        )
        req_idx += 1

        # Spawn 5 subagents branching from shared_h with 3 turns each
        num_children = rng.randint(4, 6)
        max_child_t = t0 + 1_200
        for child in range(num_children):
            ct = t0 + rng.randint(400, 2_500)
            ch_h, ch_r = _extend_chain(shared_h, shared_r, rng.randint(2, 5), "history", f"t{tree}-c{child}-brief")
            for cturn in range(3):
                if cturn > 0:
                    ch_h, ch_r = _extend_chain(ch_h, ch_r, rng.randint(3, 8), "tool_output", f"t{tree}-c{child}-tool-{cturn}")
                is_last = cturn == 2
                cwait = 0 if is_last else rng.randint(1_500, 4_500)
                events.append(
                    TraceEvent(
                        timestamp=ct,
                        input_length=len(ch_h) * block_size,
                        output_length=rng.randint(140, 320),
                        hash_ids=tuple(ch_h),
                        request_id=f"tree-{req_idx:05d}",
                        session_id=f"{parent_id}-sub-{child}",
                        parent_session_id=parent_id,
                        turn_index=cturn,
                        block_roles=tuple(ch_r),
                        next_state="completed" if is_last else "waiting_tool",
                        expected_resume_ms=cwait,
                        workload="subagent_tree_fanout",
                        block_size=block_size,
                    )
                )
                req_idx += 1
                ct += cwait + rng.randint(300, 700)
            max_child_t = max(max_child_t, ct)

        # Coordinator resumes after all subagents finish to synthesize final plan
        synth_h, synth_r = _extend_chain(shared_h, shared_r, num_children * 2, "tool_output", f"coord-synth-{tree}")
        events.append(
            TraceEvent(
                timestamp=max_child_t + 500,
                input_length=len(synth_h) * block_size,
                output_length=rng.randint(350, 700),
                hash_ids=tuple(synth_h),
                request_id=f"tree-{req_idx:05d}",
                session_id=parent_id,
                turn_index=1,
                block_roles=tuple(synth_r),
                next_state="completed",
                expected_resume_ms=0,
                workload="subagent_tree_fanout",
                block_size=block_size,
            )
        )
        req_idx += 1

    events.sort(key=lambda e: (e.timestamp, e.request_id))
    return events


def gen_mixed_chat_agent_contention(seed: int = 42, block_size: int = 512) -> list[TraceEvent]:
    """High-QPS single-turn chat flood contending for HBM against multi-turn deep coding agents."""
    rng = random.Random(seed + 303)
    events = gen_react_coding_agent(seed=seed + 304, num_sessions=18, block_size=block_size)
    max_t = max(e.timestamp for e in events) if events else 40_000

    # Inject 160 single-turn / ephemeral chat requests with diverse large prompts that thrash naive LRU
    chat_sys_h, chat_sys_r = _extend_chain([], [], 2, "system", "generic-chat-sys")
    for c in range(160):
        t = rng.randint(0, max_t)
        prompt_blocks = rng.randint(8, 26)
        h, r = _extend_chain(chat_sys_h, chat_sys_r, prompt_blocks, "tool_output" if prompt_blocks > 14 else "user_turn", f"chat-oneshot-{c}")
        events.append(
            TraceEvent(
                timestamp=t,
                input_length=len(h) * block_size - rng.randint(0, 200),
                output_length=rng.randint(80, 260),
                hash_ids=tuple(h),
                request_id=f"chat-{c:05d}",
                session_id=f"oneshot-{c:04d}",
                turn_index=0,
                block_roles=tuple(r),
                next_state="completed",
                expected_resume_ms=0,
                workload="mixed_chat_agent_contention",
                block_size=block_size,
            )
        )

    # Normalize workload tag
    normalized = [
        TraceEvent(
            timestamp=e.timestamp,
            input_length=e.input_length,
            output_length=e.output_length,
            hash_ids=e.hash_ids,
            request_id=e.request_id,
            session_id=e.session_id,
            parent_session_id=e.parent_session_id,
            turn_index=e.turn_index,
            block_roles=e.block_roles,
            next_state=e.next_state,
            expected_resume_ms=e.expected_resume_ms,
            workload="mixed_chat_agent_contention",
            block_size=e.block_size,
        )
        for e in events
    ]
    normalized.sort(key=lambda e: (e.timestamp, e.request_id))
    return normalized


def gen_bursty_idle_sessions(seed: int = 42, num_sessions: int = 30, block_size: int = 512) -> list[TraceEvent]:
    """Mix of active coding sessions and abandoned/idle sessions that occupy zombie KV blocks under LRU."""
    rng = random.Random(seed + 404)
    sys_h, sys_r = _extend_chain([], [], 4, "system", "ide-copilot-sys")
    events: list[TraceEvent] = []
    req_idx = 0

    for s in range(num_sessions):
        t = rng.randint(0, 20_000)
        abandoned = (s % 2 == 0)  # Half of sessions finish early and go completed/idle
        ctx_blocks = rng.randint(12, 22)
        cur_h, cur_r = _extend_chain(sys_h, sys_r, ctx_blocks, "shared_prefix", f"ide-ws-{s}")
        turns = rng.randint(1, 2) if abandoned else rng.randint(7, 11)
        for turn in range(turns):
            if turn > 0:
                cur_h, cur_r = _extend_chain(cur_h, cur_r, rng.randint(2, 5), "history", f"ide-{s}-t{turn}")
            is_last = turn == turns - 1
            wait_ms = 0 if is_last else rng.randint(3_000, 12_000)
            events.append(
                TraceEvent(
                    timestamp=t,
                    input_length=len(cur_h) * block_size,
                    output_length=rng.randint(100, 300),
                    hash_ids=tuple(cur_h),
                    request_id=f"idle-{req_idx:05d}",
                    session_id=f"ide-{s:03d}",
                    turn_index=turn,
                    block_roles=tuple(cur_r),
                    next_state="completed" if is_last else "waiting_tool",
                    expected_resume_ms=wait_ms,
                    workload="bursty_idle_sessions",
                    block_size=block_size,
                )
            )
            req_idx += 1
            t += wait_ms + rng.randint(300, 800)

    events.sort(key=lambda e: (e.timestamp, e.request_id))
    return events


WORKLOADS: dict[str, tuple[str, Callable[[int], list[TraceEvent]]]] = {
    "mixed_chat_agent_contention": (
        "Mixed Chat + Coding Agent Contention (160 one-shot chats vs 18 multi-turn coding agents)",
        lambda seed=42: gen_mixed_chat_agent_contention(seed=seed),
    ),
    "long_tool_output_rag": (
        "Long Tool-Output RAG Agent (8k-22k ephemeral tool dumps interleaved with reusable session anchors)",
        lambda seed=42: gen_long_tool_output_rag(seed=seed),
    ),
    "react_coding_agent": (
        "ReAct Coding Agent Loop (24 multi-turn sessions with 2-9s compiler/test tool pauses)",
        lambda seed=42: gen_react_coding_agent(seed=seed),
    ),
    "subagent_tree_fanout": (
        "Subagent Tree Fan-out (12 coordinator trees spawning 4-6 parallel subagents sharing prefixes)",
        lambda seed=42: gen_subagent_tree_fanout(seed=seed),
    ),
    "bursty_idle_sessions": (
        "Bursty Active vs Abandoned Sessions (explicit session close vs zombie LRU retention)",
        lambda seed=42: gen_bursty_idle_sessions(seed=seed),
    ),
}


def generate_workload(name: str, seed: int = 42) -> list[TraceEvent]:
    if name not in WORKLOADS:
        raise ValueError(f"Unknown workload '{name}'. Available: {sorted(WORKLOADS)}")
    return WORKLOADS[name][1](seed)
