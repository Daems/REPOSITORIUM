# ADR 0001 — BENCHFLOW_DRAGONBUS v0.1

- **Status:** Accepted (prototype slice)
- **Date:** 2026-06-21
- **Scope:** Optional, opt-in hot-path transport. Lives under `dragonbus/`.
  It is **not** a dependency of the Python warroom core and never participates in
  the audit trail.

## Context

The warroom needs ultra-low-latency local communication between agent/skill
workers and evaluators/scorers, without contaminating the durable evidence the
Kaggle/BenchFlow scoring and replay story depends on. High-throughput transport
and canonical truth are two different jobs with two different failure modes, so
they get two different planes.

## Decision: three planes

```
Control plane   ── commands, lifecycle, config  ── ordinary process/container orchestration
Hot data plane  ── observations, model deltas,   ── POSIX shared memory + SPSC ring (DRAGONBUS)
                   evaluator events, telemetry
Evidence plane  ── replayable receipts            ── JSONL / SQLite / Parquet (the warroom)
```

Guiding principle: **the ring buffer is the bloodstream; the ledger is the fossil
record.** The hot data plane is fast but disposable. The evidence plane is slower
but canonical. Scoring, replay, and safety audit read only the evidence plane.

## The five production fixes (vs. a naive ring)

1. **Per-atomic cache-line separation.** `#[repr(C, align(64))]` on the *struct*
   aligns the struct, not each field — `head`/`tail` can still share a line and
   cause false sharing. Each control counter is its own 64-byte-aligned padded
   atomic.
2. **No reset of a live segment.** Creation uses `shm_open(O_CREAT | O_EXCL)` so
   exactly one process initializes. Others *open* and wait on a
   `magic`/`version`/`state` header until `state == READY`. A restarting producer
   never zeroes indices under a live consumer.
3. **Wrapping counters.** Capacity check is `tail.wrapping_sub(head) >= CAPACITY`,
   never `tail - head`. Monotonic `u64` SPSC counters; invariant
   `tail - head <= CAPACITY` (mod 2^64, capacity ≪ half the counter range).
4. **Every syscall checked.** `shm_open`, `ftruncate`, `mmap` (`!= MAP_FAILED`),
   `close`, `munmap`, `shm_unlink` all return-checked; `mmap` failure never blindly
   cast.
5. **Container IPC, not host IPC.** Producer owns the namespace
   (`--ipc=shareable` / compose `ipc: "shareable"`); consumers join via
   `--ipc=container:<owner>` / `ipc: "service:<owner>"`. Host IPC only when
   host-wide visibility is deliberately wanted.

## Generalized frame schema

Not audio-specific. A fixed-size slot = header + inline payload; large objects go
to a tmpfs blob and travel as a reference.

```rust
#[repr(C)]
pub struct FrameHeader {
    pub seq: u64,          // monotonic per producer
    pub run_id: u64,       // ties frames to a warroom run_id
    pub channel_id: u32,
    pub kind: u32,         // see FrameKind
    pub len: u32,          // payload bytes used
    pub flags: u32,
    pub timestamp_ns: u64, // CLOCK_MONOTONIC at publish
}
```

`FrameKind`: `1 audio_frame · 2 observation · 3 model_delta · 4 skill_call ·
5 evaluator_event · 6 trace_span · 7 binary_blob_ref · 8 safety_signal`.

## Zero-copy nuance (wording that keeps us honest)

This is **zero-copy inter-container transport** once data is in the mapped slot.
It is **not necessarily zero-copy end-to-end ingestion**: a device/source callback
may still copy once into the slot unless it can write directly into the mapping.

## Boundary (non-negotiable)

- DRAGONBUS carries no source of truth. Scoring/replay/audit consume the evidence
  ledger only.
- The bus emits *into* the ledger (receipts) but the ledger never reads back from
  the bus.
- Local-only. No network transport. Falls back to Unix domain sockets / plain
  files when shared IPC is unavailable.

## Production checklist (v0.1 status)

- [x] padded atomics
- [x] `magic` / `version` / `state` header
- [x] `O_EXCL` creator + consumer wait-for-ready
- [x] `wrapping_sub` capacity check
- [x] full syscall error handling
- [x] `Drop` with `munmap`; owner-only `shm_unlink`
- [x] per-frame sequence numbers
- [x] dropped-frame counter
- [x] producer/consumer heartbeat fields
- [x] benchmark harness (p50/p95/p99) over a real cross-process mapping
- [x] oversized/corrupt frame `len` rejected before copy (no over-read past slot)
- [x] stale-segment recovery (`create_reclaiming` probes producer heartbeat;
      refuses to clobber a live owner; `unlink` for controlled teardown)
- [ ] corruption test matrix — producer restart / stale segment / version
      mismatch / oversized len covered; consumer-crash recovery still future work
- [ ] Unix-domain-socket / file fallback path — documented, not yet implemented

## Consequences

- Adds an optional Rust + Linux/`/dev/shm` component. The Python core keeps its
  lightweight, portable, three-pip-package footprint and is unaffected if
  `dragonbus/` is absent.
- Two planes to operate, but a clean audit story: the spicy part never becomes the
  source of truth.
