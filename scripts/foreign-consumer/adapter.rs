//! The same for `sefer-alloc-api`: collections on `SeferAllocator`.

use sefer_alloc_api::SeferAllocator;

fn main() {
    let mut numbers = Vec::new_in(SeferAllocator::new());
    numbers.extend(0..100_000_u32);
    assert_eq!(numbers[99_999], 99_999);
    let boxed = Box::new_in([7_u8; 4096], SeferAllocator::new());
    assert!(boxed.iter().all(|&byte| byte == 7));
    println!("consumer: ok");
}
