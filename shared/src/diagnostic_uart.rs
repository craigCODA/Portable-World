//! A missing diagnostic transmitter must not hold up the portable build.
//! Each separately linked boot stage owns its own latch.

use core::sync::atomic::{AtomicBool, Ordering};

const POLLS: usize = 16_384;
const EMPTY: u8 = 0x20;

pub fn ready(status: impl FnMut() -> u8) -> bool {
    static DISABLED: AtomicBool = AtomicBool::new(false);
    poll(&DISABLED, status)
}

fn poll(disabled: &AtomicBool, mut status: impl FnMut() -> u8) -> bool {
    if disabled.load(Ordering::Relaxed) {
        return false;
    }
    for _ in 0..POLLS {
        match status() {
            0xff => break, // Unmapped I/O commonly reads back all ones.
            value if value & EMPTY != 0 => return true,
            _ => core::hint::spin_loop(),
        }
    }
    disabled.store(true, Ordering::Relaxed);
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn absent_or_stalled_port_is_bounded_once_per_stage() {
        for (lsr, expected) in [(0xff, 1), (0, POLLS)] {
            let disabled = AtomicBool::new(false);
            let mut reads = 0;
            assert!(!poll(&disabled, || {
                reads += 1;
                lsr
            }));
            assert_eq!(reads, expected);
            assert!(!poll(&disabled, || panic!("retried missing port")));
        }
    }

    #[test]
    fn a_delayed_ready_status_still_allows_later_output() {
        let disabled = AtomicBool::new(false);
        let mut reads = [0, 1, 0x60].into_iter();
        assert!(poll(&disabled, || reads.next().unwrap()));
        assert!(poll(&disabled, || EMPTY));
    }
}
