# BENCHFLOW_DRAGONBUS v0.1

> Optional hot-path transport. **Not** a dependency of the Python warroom core.
> If this directory is absent, the warroom still works exactly the same.

A local-only POSIX shared-memory **SPSC ring buffer** for low-latency
agent ↔ evaluator communication. It is the *bloodstream*; the warroom evidence
ledger (`replays/*.jsonl`) is the *fossil record*. Scoring, replay, and safety
audit read the ledger only — never this bus.

See `../docs/adr/0001-benchflow-dragonbus.md` for the full design and the
three-plane architecture (control / hot data / evidence).

## What's implemented (the five production fixes)

1. **Per-atomic cache-line separation** — `PaddedAtomicU64` (each counter owns a
   64-byte line), not just `#[repr(align(64))]` on the struct.
2. **No live-segment reset** — creator uses `shm_open(O_CREAT | O_EXCL)`;
   consumers wait on a `magic`/`version`/`state` header and validate it.
3. **Wrapping counters** — capacity via `tail.wrapping_sub(head) >= CAPACITY`.
4. **Every syscall checked** — `shm_open`, `ftruncate`, `mmap != MAP_FAILED`,
   `fstat`, `close`, `munmap`, `shm_unlink`.
5. **Owner-only cleanup** — `Drop` always `munmap`s; only the producer (owner)
   `shm_unlink`s.

Plus: per-frame sequence numbers, an honest dropped-frame counter
(`try_push` signals `BufferFull` without counting a loss; `try_push_or_drop`
applies a drop policy and counts), producer/consumer heartbeats, and a
generalized `FrameHeader` + `FrameKind` schema.

## Build, test, bench

```bash
cd dragonbus
cargo test --release          # 4 unit tests (roundtrip, full, wraparound, oversize)
cargo build --release
./target/release/dragonbus-bench [frames] [payload_bytes]   # default 1_000_000 64
```

The benchmark **forks into two processes** that mmap the same segment — a real
inter-process path — and reports p50/p95/p99 from per-frame `CLOCK_MONOTONIC`
timestamps.

### Reading the numbers

The transport floor (`min`) is sub-microsecond. When the producer outpaces the
consumer, frames queue in the ring and the measured p50 reflects **queueing
latency**, not transport cost — both processes busy-spin, so results are
scheduling-bound on a shared core. For a true latency-vs-throughput curve, rate-
limit the producer; for raw transport cost, read `min`.

## Zero-copy nuance

Zero-copy **inter-container transport** once data is in the mapped slot. Not
necessarily zero-copy **end-to-end ingestion**: a source callback may copy once
into the slot unless it writes directly into the mapping.

## Deployment

See `docker-compose.example.yml`. Producer owns the namespace
(`ipc: "shareable"`); consumer joins via `ipc: "service:producer-node"`. Local
only; no network transport. Documented fallback (not yet implemented): Unix
domain sockets / plain files when shared IPC is unavailable.

## Recently hardened (from PR review)

- Consumer rejects a corrupt/oversized frame `len` (> `PAYLOAD_SIZE`) **before**
  copying, so a bad header can't over-read past its slot into adjacent shared
  memory. The poisoned slot is dropped so the ring stays drainable.
- `Producer::create_reclaiming(name, stale_after)` recovers a leftover segment
  from a SIGKILLed producer: it probes the producer heartbeat and only unlinks +
  recreates if the previous owner looks dead, returning `LiveProducerPresent`
  otherwise. `Producer::unlink(name)` supports controlled teardown.

## Not yet done (tracked in the ADR checklist)

- Consumer-crash recovery in the corruption-test matrix.
- UDS/file fallback implementation.
- Multi-consumer / MPSC variants (current design is strictly SPSC).
