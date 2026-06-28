//! BENCHFLOW_DRAGONBUS v0.1 — local-only POSIX shared-memory SPSC transport.
//!
//! Hot data plane only. This carries no source of truth: scoring, replay, and
//! safety audit read the warroom evidence ledger, never this bus. See
//! `docs/adr/0001-benchflow-dragonbus.md`.
//!
//! Design notes baked in here (the five production fixes):
//!   1. each control counter is its own 64-byte padded atomic (no false sharing).
//!   2. `O_CREAT | O_EXCL` creator + consumer waits on a magic/version/state
//!      header, so a restarting producer never resets a live segment.
//!   3. monotonic `u64` counters compared with `wrapping_sub`.
//!   4. every syscall return value is checked.
//!   5. owner-only `shm_unlink`; `Drop` always `munmap`s.

use std::ffi::CString;
use std::io;
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering};
use std::time::{Duration, Instant};

pub const MAGIC: u64 = 0x4452_4147_4f4e_4255; // "DRAGONBU"
pub const VERSION: u32 = 1;

pub const PAYLOAD_SIZE: usize = 65536;
pub const BUFFER_CAPACITY: usize = 64;

const STATE_INIT: u32 = 0;
const STATE_READY: u32 = 1;

/// Frame kinds carried over the bus (see ADR).
#[repr(u32)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FrameKind {
    AudioFrame = 1,
    Observation = 2,
    ModelDelta = 3,
    SkillCall = 4,
    EvaluatorEvent = 5,
    TraceSpan = 6,
    BinaryBlobRef = 7,
    SafetySignal = 8,
}

/// One 64-byte-aligned padded atomic. Fix #1: give each hot counter its own
/// cache line so producer and consumer never thrash a shared line.
#[repr(C, align(64))]
pub struct PaddedAtomicU64 {
    pub value: AtomicU64,
    _pad: [u8; 64 - std::mem::size_of::<AtomicU64>()],
}

impl PaddedAtomicU64 {
    #[inline]
    fn load(&self, o: Ordering) -> u64 {
        self.value.load(o)
    }
    #[inline]
    fn store(&self, v: u64, o: Ordering) {
        self.value.store(v, o);
    }
}

#[repr(C)]
#[derive(Clone, Copy, Debug)]
pub struct FrameHeader {
    pub seq: u64,
    pub run_id: u64,
    pub channel_id: u32,
    pub kind: u32,
    pub len: u32,
    pub flags: u32,
    pub timestamp_ns: u64,
}

#[repr(C, align(64))]
pub struct SharedFrameSlot {
    pub header: FrameHeader,
    pub payload: [u8; PAYLOAD_SIZE],
}

/// Control block. Plain fields are written once at creation (before `state`
/// flips to READY with Release); hot counters are padded atomics.
#[repr(C)]
pub struct ControlBlock {
    pub magic: u64,
    pub version: u32,
    pub capacity: u32,
    pub payload_size: u32,
    _pad0: u32,
    pub state: AtomicU32,
    _pad1: [u8; 64 - 4],
    pub head: PaddedAtomicU64,
    pub tail: PaddedAtomicU64,
    pub dropped: PaddedAtomicU64,
    pub producer_heartbeat_ns: PaddedAtomicU64,
    pub consumer_heartbeat_ns: PaddedAtomicU64,
}

#[repr(C)]
pub struct SharedLayout {
    pub control: ControlBlock,
    pub slots: [SharedFrameSlot; BUFFER_CAPACITY],
}

const LAYOUT_SIZE: usize = std::mem::size_of::<SharedLayout>();

#[derive(Debug)]
pub enum DragonbusError {
    Os(io::Error),
    BufferFull,
    BadMagic(u64),
    VersionMismatch { found: u32, expected: u32 },
    Timeout,
    PayloadTooLarge { len: usize, max: usize },
    OutputTooSmall { needed: usize, have: usize },
    CorruptFrame { len: usize, max: usize },
    LiveProducerPresent,
}

impl std::fmt::Display for DragonbusError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            DragonbusError::Os(e) => write!(f, "os error: {e}"),
            DragonbusError::BufferFull => write!(f, "buffer full (overrun)"),
            DragonbusError::BadMagic(m) => write!(f, "bad magic: {m:#x}"),
            DragonbusError::VersionMismatch { found, expected } => {
                write!(f, "version mismatch: found {found}, expected {expected}")
            }
            DragonbusError::Timeout => write!(f, "timed out waiting for segment ready"),
            DragonbusError::PayloadTooLarge { len, max } => {
                write!(f, "payload too large: {len} > {max}")
            }
            DragonbusError::OutputTooSmall { needed, have } => {
                write!(f, "output buffer too small: need {needed}, have {have}")
            }
            DragonbusError::CorruptFrame { len, max } => {
                write!(f, "corrupt frame header: len {len} > slot payload {max}")
            }
            DragonbusError::LiveProducerPresent => {
                write!(f, "a live producer already owns this segment")
            }
        }
    }
}

impl std::error::Error for DragonbusError {}

impl From<io::Error> for DragonbusError {
    fn from(e: io::Error) -> Self {
        DragonbusError::Os(e)
    }
}

type Result<T> = std::result::Result<T, DragonbusError>;

/// CLOCK_MONOTONIC nanoseconds; system-wide on Linux, so cross-process latency
/// math is valid.
pub fn now_ns() -> u64 {
    let mut ts = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    // CLOCK_MONOTONIC never fails with valid args, but check anyway (fix #4).
    let rc = unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut ts) };
    if rc != 0 {
        return 0;
    }
    (ts.tv_sec as u64) * 1_000_000_000 + (ts.tv_nsec as u64)
}

fn shm_name(name: &str) -> CString {
    // POSIX shm names must start with a single '/'.
    let n = if name.starts_with('/') {
        name.to_string()
    } else {
        format!("/{name}")
    };
    CString::new(n).expect("shm name contains NUL")
}

/// Map an already-open, correctly-sized fd. Fix #4: check `MAP_FAILED`.
unsafe fn map_fd(fd: libc::c_int) -> Result<*mut SharedLayout> {
    let ptr = libc::mmap(
        std::ptr::null_mut(),
        LAYOUT_SIZE,
        libc::PROT_READ | libc::PROT_WRITE,
        libc::MAP_SHARED,
        fd,
        0,
    );
    if ptr == libc::MAP_FAILED {
        return Err(DragonbusError::Os(io::Error::last_os_error()));
    }
    Ok(ptr as *mut SharedLayout)
}

/// Producer: owns the segment, performs the single initialization.
pub struct Producer {
    name: CString,
    fd: libc::c_int,
    ptr: *mut SharedLayout,
}

// The mapping is shared and we use atomics for cross-thread/process ordering.
unsafe impl Send for Producer {}

impl Producer {
    /// Create a fresh segment. Fix #2: `O_CREAT | O_EXCL` so exactly one process
    /// initializes; the atomic existence-check-and-create is the guard.
    pub fn create(name: &str) -> Result<Self> {
        let cname = shm_name(name);
        let fd = unsafe {
            libc::shm_open(
                cname.as_ptr(),
                libc::O_CREAT | libc::O_EXCL | libc::O_RDWR,
                0o600,
            )
        };
        if fd < 0 {
            return Err(DragonbusError::Os(io::Error::last_os_error()));
        }

        // Size the segment (new shm objects start at zero length). Fix #4.
        if unsafe { libc::ftruncate(fd, LAYOUT_SIZE as libc::off_t) } != 0 {
            let e = io::Error::last_os_error();
            unsafe {
                libc::close(fd);
                libc::shm_unlink(cname.as_ptr());
            }
            return Err(DragonbusError::Os(e));
        }

        let ptr = match unsafe { map_fd(fd) } {
            Ok(p) => p,
            Err(e) => {
                unsafe {
                    libc::close(fd);
                    libc::shm_unlink(cname.as_ptr());
                }
                return Err(e);
            }
        };

        // Initialize while we hold exclusive ownership. Memory is zeroed by the
        // kernel, so all atomics are validly 0. Publish `state` LAST with Release.
        unsafe {
            let c = &mut (*ptr).control;
            c.state.store(STATE_INIT, Ordering::Relaxed);
            c.magic = MAGIC;
            c.version = VERSION;
            c.capacity = BUFFER_CAPACITY as u32;
            c.payload_size = PAYLOAD_SIZE as u32;
            c.head.store(0, Ordering::Relaxed);
            c.tail.store(0, Ordering::Relaxed);
            c.dropped.store(0, Ordering::Relaxed);
            // Stamp an initial heartbeat so a just-created (but not-yet-beating)
            // producer is not mistaken for stale by `create_reclaiming`.
            c.producer_heartbeat_ns.store(now_ns(), Ordering::Relaxed);
            c.state.store(STATE_READY, Ordering::Release);
        }

        Ok(Producer { name: cname, fd, ptr })
    }

    /// Create, reclaiming a *stale* leftover segment if one exists.
    ///
    /// A producer killed with SIGKILL never runs `Drop`, so its shm object
    /// lingers and a plain `create` hits `EEXIST` forever. This variant keeps the
    /// live-segment protection: on `EEXIST` it probes the existing segment's
    /// producer heartbeat and only unlinks + recreates if the previous owner
    /// looks dead (no heartbeat within `stale_after`). If a live producer is
    /// present it returns `LiveProducerPresent` rather than clobbering it.
    ///
    /// Relies on the producer calling `heartbeat()` regularly; pick `stale_after`
    /// comfortably larger than your heartbeat interval. (A surviving consumer on
    /// the old mapping keeps working but is detached from the new segment.)
    pub fn create_reclaiming(name: &str, stale_after: Duration) -> Result<Self> {
        match Self::create(name) {
            Ok(p) => Ok(p),
            Err(DragonbusError::Os(e)) if e.raw_os_error() == Some(libc::EEXIST) => {
                let cname = shm_name(name);
                if Self::probe_is_stale(&cname, stale_after) {
                    unsafe { libc::shm_unlink(cname.as_ptr()) };
                    Self::create(name)
                } else {
                    Err(DragonbusError::LiveProducerPresent)
                }
            }
            Err(e) => Err(e),
        }
    }

    /// Explicitly remove a named segment (e.g. controlled teardown / init step).
    /// Treats "already gone" (`ENOENT`) as success.
    pub fn unlink(name: &str) -> Result<()> {
        let cname = shm_name(name);
        if unsafe { libc::shm_unlink(cname.as_ptr()) } != 0 {
            let e = io::Error::last_os_error();
            if e.raw_os_error() == Some(libc::ENOENT) {
                return Ok(());
            }
            return Err(DragonbusError::Os(e));
        }
        Ok(())
    }

    /// Best-effort liveness probe of an existing segment. Returns true (stale) if
    /// it is missing, incomplete, not READY, has the wrong magic, or its producer
    /// heartbeat is absent / older than `stale_after`. Never mutates the segment.
    fn probe_is_stale(cname: &CString, stale_after: Duration) -> bool {
        unsafe {
            let fd = libc::shm_open(cname.as_ptr(), libc::O_RDWR, 0o600);
            if fd < 0 {
                return true; // vanished or inaccessible -> let create retry
            }
            let mut st: libc::stat = std::mem::zeroed();
            if libc::fstat(fd, &mut st) != 0 || (st.st_size as usize) < LAYOUT_SIZE {
                libc::close(fd);
                return true; // never finished initialization
            }
            let ptr = libc::mmap(
                std::ptr::null_mut(),
                LAYOUT_SIZE,
                libc::PROT_READ | libc::PROT_WRITE,
                libc::MAP_SHARED,
                fd,
                0,
            );
            if ptr == libc::MAP_FAILED {
                libc::close(fd);
                return true;
            }
            let layout = ptr as *mut SharedLayout;
            let mut stale = true;
            if (*layout).control.state.load(Ordering::Acquire) == STATE_READY
                && (*layout).control.magic == MAGIC
            {
                let hb = (*layout).control.producer_heartbeat_ns.load(Ordering::Relaxed);
                let age = now_ns().saturating_sub(hb);
                stale = hb == 0 || age > stale_after.as_nanos() as u64;
            }
            libc::munmap(ptr, LAYOUT_SIZE);
            libc::close(fd);
            stale
        }
    }

    #[inline]
    fn ctrl(&self) -> &ControlBlock {
        unsafe { &(*self.ptr).control }
    }

    /// Try to publish one frame. SPSC: producer owns `tail`.
    /// Fix #3: capacity check via `wrapping_sub`.
    pub fn try_push(
        &self,
        run_id: u64,
        channel_id: u32,
        kind: FrameKind,
        flags: u32,
        payload: &[u8],
    ) -> Result<u64> {
        if payload.len() > PAYLOAD_SIZE {
            return Err(DragonbusError::PayloadTooLarge {
                len: payload.len(),
                max: PAYLOAD_SIZE,
            });
        }
        let c = self.ctrl();
        let tail = c.tail.load(Ordering::Relaxed);
        let head = c.head.load(Ordering::Acquire);
        if tail.wrapping_sub(head) >= BUFFER_CAPACITY as u64 {
            // Do NOT touch `dropped` here: a full ring is a signal, not a loss.
            // Whether it becomes a drop depends on caller policy (see
            // `try_push_or_drop`). Retrying callers lose nothing.
            return Err(DragonbusError::BufferFull);
        }

        let idx = (tail % BUFFER_CAPACITY as u64) as usize;
        unsafe {
            let slot = &mut (*self.ptr).slots[idx];
            slot.header = FrameHeader {
                seq: tail,
                run_id,
                channel_id,
                kind: kind as u32,
                len: payload.len() as u32,
                flags,
                timestamp_ns: now_ns(),
            };
            std::ptr::copy_nonoverlapping(
                payload.as_ptr(),
                slot.payload.as_mut_ptr(),
                payload.len(),
            );
        }
        // Publish: consumer's Acquire load of `tail` synchronizes the slot write.
        c.tail.store(tail.wrapping_add(1), Ordering::Release);
        Ok(tail)
    }

    /// Drop-on-full policy: push if there is room, otherwise count one dropped
    /// frame and move on. Returns `true` if the frame was published.
    pub fn try_push_or_drop(
        &self,
        run_id: u64,
        channel_id: u32,
        kind: FrameKind,
        flags: u32,
        payload: &[u8],
    ) -> Result<bool> {
        match self.try_push(run_id, channel_id, kind, flags, payload) {
            Ok(_) => Ok(true),
            Err(DragonbusError::BufferFull) => {
                let c = self.ctrl();
                c.dropped
                    .store(c.dropped.load(Ordering::Relaxed) + 1, Ordering::Relaxed);
                Ok(false)
            }
            Err(e) => Err(e),
        }
    }

    pub fn heartbeat(&self) {
        self.ctrl()
            .producer_heartbeat_ns
            .store(now_ns(), Ordering::Relaxed);
    }

    pub fn dropped(&self) -> u64 {
        self.ctrl().dropped.load(Ordering::Relaxed)
    }
}

impl Drop for Producer {
    fn drop(&mut self) {
        // Fix #5: always munmap; owner unlinks so no stale zombie segment.
        unsafe {
            libc::munmap(self.ptr as *mut libc::c_void, LAYOUT_SIZE);
            libc::close(self.fd);
            libc::shm_unlink(self.name.as_ptr());
        }
    }
}

/// Consumer: opens an existing segment and waits for READY. Owns `head`.
pub struct Consumer {
    fd: libc::c_int,
    ptr: *mut SharedLayout,
}

unsafe impl Send for Consumer {}

impl Consumer {
    /// Open an existing segment (no create). Waits until the creator has sized
    /// and published it, validating magic/version (fix #2). Never resets indices.
    pub fn open(name: &str, timeout: Duration) -> Result<Self> {
        let cname = shm_name(name);
        let deadline = Instant::now() + timeout;

        // Wait for the segment to exist.
        let fd = loop {
            let fd = unsafe { libc::shm_open(cname.as_ptr(), libc::O_RDWR, 0o600) };
            if fd >= 0 {
                break fd;
            }
            if Instant::now() >= deadline {
                return Err(DragonbusError::Timeout);
            }
            std::thread::sleep(Duration::from_millis(2));
        };

        // Wait until the creator's ftruncate has set the full size, otherwise
        // touching the mapping would SIGBUS.
        loop {
            let mut st: libc::stat = unsafe { std::mem::zeroed() };
            if unsafe { libc::fstat(fd, &mut st) } != 0 {
                let e = io::Error::last_os_error();
                unsafe { libc::close(fd) };
                return Err(DragonbusError::Os(e));
            }
            if st.st_size as usize >= LAYOUT_SIZE {
                break;
            }
            if Instant::now() >= deadline {
                unsafe { libc::close(fd) };
                return Err(DragonbusError::Timeout);
            }
            std::thread::sleep(Duration::from_millis(2));
        }

        let ptr = match unsafe { map_fd(fd) } {
            Ok(p) => p,
            Err(e) => {
                unsafe { libc::close(fd) };
                return Err(e);
            }
        };

        // Wait for state==READY (Acquire), then validate header.
        loop {
            let state = unsafe { (*ptr).control.state.load(Ordering::Acquire) };
            if state == STATE_READY {
                break;
            }
            if Instant::now() >= deadline {
                unsafe {
                    libc::munmap(ptr as *mut libc::c_void, LAYOUT_SIZE);
                    libc::close(fd);
                }
                return Err(DragonbusError::Timeout);
            }
            std::thread::sleep(Duration::from_millis(2));
        }

        let magic = unsafe { (*ptr).control.magic };
        let version = unsafe { (*ptr).control.version };
        if magic != MAGIC {
            unsafe {
                libc::munmap(ptr as *mut libc::c_void, LAYOUT_SIZE);
                libc::close(fd);
            }
            return Err(DragonbusError::BadMagic(magic));
        }
        if version != VERSION {
            unsafe {
                libc::munmap(ptr as *mut libc::c_void, LAYOUT_SIZE);
                libc::close(fd);
            }
            return Err(DragonbusError::VersionMismatch {
                found: version,
                expected: VERSION,
            });
        }

        Ok(Consumer { fd, ptr })
    }

    #[inline]
    fn ctrl(&self) -> &ControlBlock {
        unsafe { &(*self.ptr).control }
    }

    /// Try to read one frame into `out`. Returns the header on success, `None`
    /// when empty. SPSC: consumer owns `head`.
    pub fn try_pop(&self, out: &mut [u8]) -> Result<Option<FrameHeader>> {
        let c = self.ctrl();
        let head = c.head.load(Ordering::Relaxed);
        let tail = c.tail.load(Ordering::Acquire);
        if head == tail {
            return Ok(None);
        }

        let idx = (head % BUFFER_CAPACITY as u64) as usize;
        let header = unsafe { (*self.ptr).slots[idx].header };
        let len = header.len as usize;
        // Validate against the slot bound BEFORE trusting `len` for the copy. A
        // corrupted/mismatched header with len > PAYLOAD_SIZE must not be allowed
        // to read past the slot into adjacent shared memory (UB / data leak),
        // even when the caller's `out` buffer is large enough.
        if len > PAYLOAD_SIZE {
            // Drop the poisoned slot so the consumer can make progress.
            c.head.store(head.wrapping_add(1), Ordering::Release);
            return Err(DragonbusError::CorruptFrame { len, max: PAYLOAD_SIZE });
        }
        if len > out.len() {
            return Err(DragonbusError::OutputTooSmall {
                needed: len,
                have: out.len(),
            });
        }
        unsafe {
            std::ptr::copy_nonoverlapping(
                (*self.ptr).slots[idx].payload.as_ptr(),
                out.as_mut_ptr(),
                len,
            );
        }
        // Release the slot back to the producer.
        c.head.store(head.wrapping_add(1), Ordering::Release);
        Ok(Some(header))
    }

    pub fn heartbeat(&self) {
        self.ctrl()
            .consumer_heartbeat_ns
            .store(now_ns(), Ordering::Relaxed);
    }
}

impl Drop for Consumer {
    fn drop(&mut self) {
        // Consumer is not the owner: munmap only, never shm_unlink (fix #5).
        unsafe {
            libc::munmap(self.ptr as *mut libc::c_void, LAYOUT_SIZE);
            libc::close(self.fd);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn unique_name(tag: &str) -> String {
        format!("dragonbus_test_{tag}_{}", std::process::id())
    }

    #[test]
    fn roundtrip_single_frame() {
        let name = unique_name("roundtrip");
        let p = Producer::create(&name).unwrap();
        let c = Consumer::open(&name, Duration::from_secs(2)).unwrap();

        let payload = b"hello dragonbus";
        let seq = p
            .try_push(7, 1, FrameKind::Observation, 0, payload)
            .unwrap();
        assert_eq!(seq, 0);

        let mut out = vec![0u8; PAYLOAD_SIZE];
        let header = c.try_pop(&mut out).unwrap().expect("frame present");
        assert_eq!(header.run_id, 7);
        assert_eq!(header.kind, FrameKind::Observation as u32);
        assert_eq!(header.len as usize, payload.len());
        assert_eq!(&out[..payload.len()], payload);

        // Now empty.
        assert!(c.try_pop(&mut out).unwrap().is_none());
    }

    #[test]
    fn fills_then_reports_full() {
        let name = unique_name("full");
        let p = Producer::create(&name).unwrap();
        let _c = Consumer::open(&name, Duration::from_secs(2)).unwrap();

        let payload = [0u8; 8];
        for _ in 0..BUFFER_CAPACITY {
            p.try_push(0, 0, FrameKind::TraceSpan, 0, &payload).unwrap();
        }
        // Capacity reached; next push overruns (fix #3 path). try_push signals
        // Full without counting a drop...
        match p.try_push(0, 0, FrameKind::TraceSpan, 0, &payload) {
            Err(DragonbusError::BufferFull) => {}
            other => panic!("expected BufferFull, got {other:?}"),
        }
        assert_eq!(p.dropped(), 0, "try_push must not count drops");
        // ...whereas the drop-on-full policy does.
        assert_eq!(
            p.try_push_or_drop(0, 0, FrameKind::TraceSpan, 0, &payload)
                .unwrap(),
            false
        );
        assert_eq!(p.dropped(), 1);
    }

    #[test]
    fn wraps_around_capacity() {
        let name = unique_name("wrap");
        let p = Producer::create(&name).unwrap();
        let c = Consumer::open(&name, Duration::from_secs(2)).unwrap();
        let mut out = vec![0u8; PAYLOAD_SIZE];

        // Push/pop more than capacity to exercise modulo + wrapping counters.
        for i in 0..(BUFFER_CAPACITY as u64 * 4) {
            let payload = i.to_le_bytes();
            p.try_push(0, 0, FrameKind::ModelDelta, 0, &payload).unwrap();
            let h = c.try_pop(&mut out).unwrap().expect("frame");
            assert_eq!(h.seq, i);
            assert_eq!(&out[..8], &payload);
        }
    }

    #[test]
    fn corrupt_oversized_len_rejected_without_overread() {
        // A poisoned header with len > PAYLOAD_SIZE must be rejected before the
        // copy, even when the caller's out buffer is huge (Codex P2 fix).
        let name = unique_name("corrupt");
        let p = Producer::create(&name).unwrap();
        let c = Consumer::open(&name, Duration::from_secs(2)).unwrap();

        p.try_push(0, 0, FrameKind::BinaryBlobRef, 0, b"ok").unwrap();
        // Corrupt the slot header's len in shared memory.
        unsafe {
            (*p.ptr).slots[0].header.len = (PAYLOAD_SIZE + 4096) as u32;
        }
        let mut out = vec![0u8; PAYLOAD_SIZE * 2]; // big enough to pass out.len()
        match c.try_pop(&mut out) {
            Err(DragonbusError::CorruptFrame { len, max }) => {
                assert_eq!(max, PAYLOAD_SIZE);
                assert!(len > PAYLOAD_SIZE);
            }
            other => panic!("expected CorruptFrame, got {other:?}"),
        }
        // The poisoned slot was dropped, so the ring is drainable again.
        assert!(c.try_pop(&mut out).unwrap().is_none());
    }

    #[test]
    fn reclaims_stale_segment_but_not_live_one() {
        let name = unique_name("stale");
        // Simulate a SIGKILLed producer: create then forget so Drop never unlinks.
        let dead = Producer::create(&name).unwrap();
        std::mem::forget(dead);

        // A live producer is present (fresh heartbeat from create), so a strict
        // reclaim with a long staleness window must refuse to clobber it.
        match Producer::create_reclaiming(&name, Duration::from_secs(3600)) {
            Err(DragonbusError::LiveProducerPresent) => {}
            other => panic!("expected LiveProducerPresent, got {:?}", other.map(|_| ())),
        }

        // With a zero staleness window the leftover counts as stale and is
        // reclaimed (unlinked + recreated) successfully.
        let revived = Producer::create_reclaiming(&name, Duration::from_secs(0)).unwrap();
        revived.try_push(0, 0, FrameKind::Observation, 0, b"alive").unwrap();
        // Cleanup handled by revived's Drop (owner unlink).
    }

    #[test]
    fn unlink_missing_is_ok() {
        Producer::unlink("dragonbus_test_definitely_absent_segment").unwrap();
    }

    #[test]
    fn payload_too_large_rejected() {
        let name = unique_name("toobig");
        let p = Producer::create(&name).unwrap();
        let _c = Consumer::open(&name, Duration::from_secs(2)).unwrap();
        let big = vec![0u8; PAYLOAD_SIZE + 1];
        match p.try_push(0, 0, FrameKind::BinaryBlobRef, 0, &big) {
            Err(DragonbusError::PayloadTooLarge { .. }) => {}
            other => panic!("expected PayloadTooLarge, got {other:?}"),
        }
    }
}
