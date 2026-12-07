
### _mi_page_malloc_zero: instructions by LL/D1 read misses

load base: 0x0
- Ir=363614 D1mr=129564 DLmr=0 at 0xb75ad
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:49 (discriminator 1)
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120 (discriminator 1)
    - insn: b75ad:	mov    (%r8),%rax
- Ir=363614 D1mr=0 DLmr=0 at 0xb75a0
    - _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:119
    - insn: b75a0:	endbr64
- Ir=363614 D1mr=0 DLmr=0 at 0xb75a4
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:41
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120
    - insn: b75a4:	mov    0x8(%rsi),%r8
- Ir=363614 D1mr=0 DLmr=0 at 0xb75a8
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:42 (discriminator 1)
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120 (discriminator 1)
    - insn: b75a8:	test   %r8,%r8

### mi_page_free_list_extend: instructions by LL/D1 read misses

- Ir=84890 D1mr=0 DLmr=0 at 0xa26a0
    - mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:598
    - insn: a26a0:	movzwl 0x12(%rdi),%eax
- Ir=84890 D1mr=0 DLmr=0 at 0xa26a4
    - mi_page_start at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:686
    - (inlined by) mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:596
    - insn: a26a4:	mov    0x30(%rdi),%rcx
- Ir=84890 D1mr=0 DLmr=0 at 0xa26a8
    - mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:589
    - insn: a26a8:	mov    %rdi,%r8
- Ir=84890 D1mr=0 DLmr=0 at 0xa26ab
    - mi_page_block_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:37
    - (inlined by) mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:598
    - insn: a26ab:	mov    %rax,%rdi

### mi_free: instructions by LL/D1 read misses

- Ir=365505 D1mr=300812 DLmr=496 at 0xb54ae
    - mi_page_xthread_id at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:815
    - (inlined by) mi_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:185
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:209
    - insn: b54ae:	mov    (%rdi),%rax
- Ir=4450 D1mr=2225 DLmr=468 at 0xb54f6
    - mi_free_block_mt at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:75
    - (inlined by) mi_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:199
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:209
    - insn: b54f6:	mov    0x20(%rdi),%rax
- Ir=365506 D1mr=240921 DLmr=117 at 0xb54a5
    - _mi_unchecked_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:654 (discriminator 1)
    - (inlined by) _mi_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:673 (discriminator 1)
    - (inlined by) mi_validate_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:173 (discriminator 1)
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:208 (discriminator 1)
    - insn: b54a5:	mov    (%rdx,%rax,8),%rdi
- Ir=4450 D1mr=556 DLmr=116 at 0xb52ce
    - mi_free_try_collect_mt at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:363
    - insn: b52ce:	rex.W

### mi_find_page: instructions by LL/D1 read misses

- Ir=110168 D1mr=4593 DLmr=14 at 0xb723f
    - mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:952 (discriminator 2)
    - insn: b723f:	rex.W
- Ir=110168 D1mr=3228 DLmr=1 at 0xb7250
    - mi_find_free_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:864
    - (inlined by) mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:960
    - insn: b7250:	rex.W
- Ir=110140 D1mr=4093 DLmr=0 at 0xb725c
    - mi_page_free_quick_collect at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:197
    - (inlined by) mi_find_free_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:865
    - (inlined by) mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:960
    - insn: b725c:	cmpq   $0x0,0x8(%rax)
- Ir=84862 D1mr=2685 DLmr=0 at 0xb7278
    - mi_page_free_quick_collect at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:198
    - (inlined by) mi_find_free_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:865
    - (inlined by) mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:960
    - insn: b7278:	mov    0x18(%rax),%rdx

### mi_page_queue_find_free_ex: instructions by LL/D1 read misses

- Ir=253143 D1mr=53616 DLmr=0 at 0xb6d1a
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:755
    - insn: b6d1a:	mov    0x48(%rbx),%r15
- Ir=253143 D1mr=40877 DLmr=0 at 0xb6c94
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:763
    - insn: b6c94:	cmpq   $0x0,0x8(%rbx)
- Ir=84890 D1mr=2 DLmr=0 at 0xb6c6c
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:749 (discriminator 1)
    - insn: b6c6c:	rex.WR
- Ir=84890 D1mr=0 DLmr=0 at 0xb6c40
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:745
    - insn: b6c40:	push   %rbp

### mi_theap_malloc: instructions by LL/D1 read misses

- Ir=274281 D1mr=14236 DLmr=1 at 0xb7640
    - mi_theap_malloc_zero_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:215
    - (inlined by) mi_theap_malloc_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:240
    - (inlined by) mi_theap_malloc_aligned at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:244
    - insn: b7640:	mov    0x8(%r8),%rax
- Ir=89810 D1mr=4 DLmr=1 at 0xb7efe
    - _mi_page_map_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:648
    - (inlined by) _mi_unchecked_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:654
    - (inlined by) _mi_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:673
    - (inlined by) mi_theap_malloc_zero_aligned_at_overalloc at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:110
    - insn: b7efe:	mov    (%rdx,%rcx,8),%rdx
- Ir=274281 D1mr=13737 DLmr=0 at 0xb7638
    - _mi_theap_get_free_small_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:581
    - (inlined by) mi_theap_malloc_zero_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:214
    - (inlined by) mi_theap_malloc_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:240
    - (inlined by) mi_theap_malloc_aligned at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:244
    - insn: b7638:	rex.WR
- Ir=1891 D1mr=1148 DLmr=0 at 0xb7df2
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:49 (discriminator 1)
    - (inlined by) mi_theap_malloc_small_zero_nonnull at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:149 (discriminator 1)
    - (inlined by) _mi_theap_malloc_zero_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:236 (discriminator 1)
    - (inlined by) _mi_theap_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:244 (discriminator 1)
    - insn: b7df2:	mov    (%r8),%rcx
