//! Cross-process latency benchmark for BENCHFLOW_DRAGONBUS.
//!
//! Forks into a producer child and a consumer parent that mmap the SAME POSIX
//! shared-memory segment — a real inter-process path, not two threads. Each
//! frame carries a CLOCK_MONOTONIC publish timestamp; the consumer measures
//! end-to-end pop latency and reports p50/p95/p99.
//!
//! Usage: dragonbus-bench [frames] [payload_bytes]

use std::time::Duration;

use dragonbus::{Consumer, FrameKind, Producer, PAYLOAD_SIZE};

const FLAG_END: u32 = 1;

fn percentile(sorted: &[u64], p: f64) -> u64 {
    if sorted.is_empty() {
        return 0;
    }
    let rank = (p / 100.0 * (sorted.len() as f64 - 1.0)).round() as usize;
    sorted[rank.min(sorted.len() - 1)]
}

fn main() {
    let mut args = std::env::args().skip(1);
    let frames: u64 = args
        .next()
        .and_then(|s| s.parse().ok())
        .unwrap_or(1_000_000);
    let payload_bytes: usize = args
        .next()
        .and_then(|s| s.parse().ok())
        .unwrap_or(64)
        .min(PAYLOAD_SIZE);

    let name = format!("dragonbus_bench_{}", std::process::id());

    // Parent creates and owns the segment BEFORE forking, so the child inherits
    // a ready bus and there is exactly one owner that will shm_unlink on drop.
    let producer = Producer::create(&name).expect("create segment");

    let pid = unsafe { libc::fork() };
    if pid < 0 {
        panic!("fork failed: {}", std::io::Error::last_os_error());
    }

    if pid == 0 {
        // ---- child: consumer ----
        // Do NOT run the producer Drop here: it would shm_unlink the name (owner
        // cleanup) before we open it. forget() leaves the segment for the parent;
        // process exit reclaims the inherited mapping.
        std::mem::forget(producer);
        let consumer = Consumer::open(&name, Duration::from_secs(5)).expect("open segment");
        let mut out = vec![0u8; PAYLOAD_SIZE];
        let mut samples: Vec<u64> = Vec::with_capacity(frames as usize);

        loop {
            match consumer.try_pop(&mut out) {
                Ok(Some(header)) => {
                    if header.flags & FLAG_END != 0 {
                        break;
                    }
                    let lat = dragonbus::now_ns().saturating_sub(header.timestamp_ns);
                    samples.push(lat);
                }
                Ok(None) => std::hint::spin_loop(),
                Err(e) => {
                    eprintln!("consumer error: {e}");
                    break;
                }
            }
        }

        // Drop a warmup window, then report.
        let warmup = (samples.len() / 100).max(1);
        let mut s = samples.split_off(warmup.min(samples.len()));
        s.sort_unstable();
        let n = s.len().max(1);
        let mean = s.iter().copied().sum::<u64>() / n as u64;
        println!("dragonbus cross-process latency  (n={}, payload={}B)", s.len(), payload_bytes);
        println!("  min   {:>8} ns", s.first().copied().unwrap_or(0));
        println!("  p50   {:>8} ns", percentile(&s, 50.0));
        println!("  p95   {:>8} ns", percentile(&s, 95.0));
        println!("  p99   {:>8} ns", percentile(&s, 99.0));
        println!("  max   {:>8} ns", s.last().copied().unwrap_or(0));
        println!("  mean  {:>8} ns", mean);
        std::process::exit(0);
    }

    // ---- parent: producer ----
    let payload = vec![0xABu8; payload_bytes];
    for i in 0..frames {
        // Busy-retry on a full ring so we measure transport latency, not drops.
        loop {
            match producer.try_push(1, 0, FrameKind::Observation, 0, &payload) {
                Ok(_) => break,
                Err(dragonbus::DragonbusError::BufferFull) => std::hint::spin_loop(),
                Err(e) => panic!("producer error: {e}"),
            }
        }
        if i % 4096 == 0 {
            producer.heartbeat();
        }
    }
    // Send end sentinel.
    loop {
        match producer.try_push(1, 0, FrameKind::Observation, FLAG_END, &[]) {
            Ok(_) => break,
            Err(dragonbus::DragonbusError::BufferFull) => std::hint::spin_loop(),
            Err(e) => panic!("producer error: {e}"),
        }
    }

    // Reap the consumer child.
    let mut status: libc::c_int = 0;
    unsafe { libc::waitpid(pid, &mut status, 0) };

    println!("producer done: {frames} frames, dropped={}", producer.dropped());
    // producer drops here -> munmap + shm_unlink (owner cleanup).
}
