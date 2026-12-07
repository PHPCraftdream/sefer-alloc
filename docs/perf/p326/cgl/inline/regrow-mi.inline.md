
### _mi_page_malloc_zero: instructions by LL/D1 read misses

load base: 0x0
- Ir=273475 D1mr=150947 DLmr=15292 at 0xb75ad
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:49 (discriminator 1)
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120 (discriminator 1)
    - insn: b75ad:	mov    (%r8),%rax
- Ir=273475 D1mr=0 DLmr=0 at 0xb75a0
    - _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:119
    - insn: b75a0:	endbr64
- Ir=273475 D1mr=0 DLmr=0 at 0xb75a4
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:41
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120
    - insn: b75a4:	mov    0x8(%rsi),%r8
- Ir=273475 D1mr=0 DLmr=0 at 0xb75a8
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:42 (discriminator 1)
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120 (discriminator 1)
    - insn: b75a8:	test   %r8,%r8

### mi_page_free_list_extend: instructions by LL/D1 read misses

- Ir=42848 D1mr=0 DLmr=0 at 0xa26a0
    - mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:598
    - insn: a26a0:	movzwl 0x12(%rdi),%eax
- Ir=42848 D1mr=0 DLmr=0 at 0xa26a4
    - mi_page_start at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:686
    - (inlined by) mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:596
    - insn: a26a4:	mov    0x30(%rdi),%rcx
- Ir=42848 D1mr=0 DLmr=0 at 0xa26a8
    - mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:589
    - insn: a26a8:	mov    %rdi,%r8
- Ir=42848 D1mr=0 DLmr=0 at 0xa26ab
    - mi_page_block_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:37
    - (inlined by) mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:598
    - insn: a26ab:	mov    %rax,%rdi

### mi_free: instructions by LL/D1 read misses

- Ir=4355 D1mr=2179 DLmr=91 at 0xb54f6
    - mi_free_block_mt at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:75
    - (inlined by) mi_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:199
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:209
    - insn: b54f6:	mov    0x20(%rdi),%rax
- Ir=274563 D1mr=6361 DLmr=87 at 0xb54ae
    - mi_page_xthread_id at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:815
    - (inlined by) mi_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:185
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:209
    - insn: b54ae:	mov    (%rdi),%rax
- Ir=274564 D1mr=2603 DLmr=57 at 0xb54a5
    - _mi_unchecked_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:654 (discriminator 1)
    - (inlined by) _mi_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:673 (discriminator 1)
    - (inlined by) mi_validate_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:173 (discriminator 1)
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:208 (discriminator 1)
    - insn: b54a5:	mov    (%rdx,%rax,8),%rdi
- Ir=4355 D1mr=543 DLmr=22 at 0xb52ce
    - mi_free_try_collect_mt at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:363
    - insn: b52ce:	rex.W

### mi_find_page: instructions by LL/D1 read misses

- Ir=79212 D1mr=2757 DLmr=13 at 0xb723f
    - mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:952 (discriminator 2)
    - insn: b723f:	rex.W
- Ir=79212 D1mr=1940 DLmr=1 at 0xb7250
    - mi_find_free_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:864
    - (inlined by) mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:960
    - insn: b7250:	rex.W
- Ir=79184 D1mr=2647 DLmr=0 at 0xb725c
    - mi_page_free_quick_collect at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:197
    - (inlined by) mi_find_free_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:865
    - (inlined by) mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:960
    - insn: b725c:	cmpq   $0x0,0x8(%rax)
- Ir=47204 D1mr=1380 DLmr=0 at 0xb7278
    - mi_page_free_quick_collect at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:198
    - (inlined by) mi_find_free_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:865
    - (inlined by) mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:960
    - insn: b7278:	mov    0x18(%rax),%rdx

### mi_page_queue_find_free_ex: instructions by LL/D1 read misses

- Ir=136444 D1mr=26871 DLmr=9 at 0xb6c94
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:763
    - insn: b6c94:	cmpq   $0x0,0x8(%rbx)
- Ir=134177 D1mr=31729 DLmr=0 at 0xb6d1a
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:755
    - insn: b6d1a:	mov    0x48(%rbx),%r15
- Ir=879 D1mr=107 DLmr=0 at 0xb6cad
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:790
    - insn: b6cad:	movzwl 0x10(%rbx),%ecx
- Ir=540 D1mr=38 DLmr=0 at 0xb6eae
    - mi_theap_queue_first_update at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page-queue.c:220
    - (inlined by) mi_page_queue_push at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page-queue.c:302
    - (inlined by) mi_page_queue_move_to_front at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page-queue.c:340
    - (inlined by) mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:846
    - insn: b6eae:	rex.WXB

### mi_theap_malloc: instructions by LL/D1 read misses

- Ir=1088 D1mr=703 DLmr=20 at 0xb7df2
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:49 (discriminator 1)
    - (inlined by) mi_theap_malloc_small_zero_nonnull at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:149 (discriminator 1)
    - (inlined by) _mi_theap_malloc_zero_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:236 (discriminator 1)
    - (inlined by) _mi_theap_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:244 (discriminator 1)
    - insn: b7df2:	mov    (%r8),%rcx
- Ir=64404 D1mr=9 DLmr=2 at 0xb7efe
    - _mi_page_map_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:648
    - (inlined by) _mi_unchecked_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:654
    - (inlined by) _mi_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:673
    - (inlined by) mi_theap_malloc_zero_aligned_at_overalloc at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:110
    - insn: b7efe:	mov    (%rdx,%rcx,8),%rdx
- Ir=205989 D1mr=8545 DLmr=1 at 0xb7640
    - mi_theap_malloc_zero_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:215
    - (inlined by) mi_theap_malloc_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:240
    - (inlined by) mi_theap_malloc_aligned at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:244
    - insn: b7640:	mov    0x8(%r8),%rax
- Ir=205989 D1mr=8144 DLmr=1 at 0xb7638
    - _mi_theap_get_free_small_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:581
    - (inlined by) mi_theap_malloc_zero_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:214
    - (inlined by) mi_theap_malloc_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:240
    - (inlined by) mi_theap_malloc_aligned at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:244
    - insn: b7638:	rex.WR
