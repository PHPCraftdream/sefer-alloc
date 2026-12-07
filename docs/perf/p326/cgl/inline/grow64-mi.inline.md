
### _mi_page_malloc_zero: instructions by LL/D1 read misses

load base: 0x0
- Ir=4194304 D1mr=0 DLmr=0 at 0xb75a0
    - _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:119
    - insn: b75a0:	endbr64
- Ir=4194304 D1mr=0 DLmr=0 at 0xb75a4
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:41
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120
    - insn: b75a4:	mov    0x8(%rsi),%r8
- Ir=4194304 D1mr=0 DLmr=0 at 0xb75a8
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:42 (discriminator 1)
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120 (discriminator 1)
    - insn: b75a8:	test   %r8,%r8
- Ir=4194304 D1mr=0 DLmr=0 at 0xb75ab
    - mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:42 (discriminator 1)
    - (inlined by) _mi_page_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:120 (discriminator 1)
    - insn: b75ab:	je     b75d0 <_mi_page_malloc_zero+0x30>

### mi_page_free_list_extend: instructions by LL/D1 read misses

- Ir=65601 D1mr=0 DLmr=0 at 0xa26a0
    - mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:598
    - insn: a26a0:	movzwl 0x12(%rdi),%eax
- Ir=65601 D1mr=0 DLmr=0 at 0xa26a4
    - mi_page_start at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:686
    - (inlined by) mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:596
    - insn: a26a4:	mov    0x30(%rdi),%rcx
- Ir=65601 D1mr=0 DLmr=0 at 0xa26a8
    - mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:589
    - insn: a26a8:	mov    %rdi,%r8
- Ir=65601 D1mr=0 DLmr=0 at 0xa26ab
    - mi_page_block_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:37
    - (inlined by) mi_page_free_list_extend at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:598
    - insn: a26ab:	mov    %rax,%rdi

### mi_free: instructions by LL/D1 read misses

- Ir=4098 D1mr=2050 DLmr=2050 at 0xb54f6
    - mi_free_block_mt at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:75
    - (inlined by) mi_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:199
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:209
    - insn: b54f6:	mov    0x20(%rdi),%rax
- Ir=4194305 D1mr=514 DLmr=514 at 0xb54a5
    - _mi_unchecked_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:654 (discriminator 1)
    - (inlined by) _mi_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:673 (discriminator 1)
    - (inlined by) mi_validate_ptr_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:173 (discriminator 1)
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:208 (discriminator 1)
    - insn: b54a5:	mov    (%rdx,%rax,8),%rdi
- Ir=4194304 D1mr=513 DLmr=513 at 0xb54ae
    - mi_page_xthread_id at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:815
    - (inlined by) mi_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:185
    - (inlined by) mi_free at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:209
    - insn: b54ae:	mov    (%rdi),%rax
- Ir=4098 D1mr=512 DLmr=512 at 0xb52ce
    - mi_free_try_collect_mt at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/free.c:363
    - insn: b52ce:	rex.W

### mi_find_page: instructions by LL/D1 read misses

- Ir=65601 D1mr=1 DLmr=1 at 0xb723f
    - mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:952 (discriminator 2)
    - insn: b723f:	rex.W
- Ir=65601 D1mr=0 DLmr=0 at 0xb7200
    - mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:944
    - insn: b7200:	push   %rbp
- Ir=65601 D1mr=0 DLmr=0 at 0xb7201
    - mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:944
    - insn: b7201:	mov    %rsp,%rbp
- Ir=65601 D1mr=0 DLmr=0 at 0xb7204
    - mi_find_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:944
    - insn: b7204:	push   %r13

### mi_page_queue_find_free_ex: instructions by LL/D1 read misses

- Ir=65601 D1mr=1 DLmr=0 at 0xb6c6c
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:749 (discriminator 1)
    - insn: b6c6c:	rex.WR
- Ir=65601 D1mr=0 DLmr=0 at 0xb6c40
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:745
    - insn: b6c40:	push   %rbp
- Ir=65601 D1mr=0 DLmr=0 at 0xb6c41
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:745
    - insn: b6c41:	xor    %r8d,%r8d
- Ir=65601 D1mr=0 DLmr=0 at 0xb6c44
    - mi_page_queue_find_free_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/page.c:745
    - insn: b6c44:	mov    %rsp,%rbp

### mi_theap_malloc: instructions by LL/D1 read misses

- Ir=4194304 D1mr=1 DLmr=1 at 0xb7640
    - mi_theap_malloc_zero_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:215
    - (inlined by) mi_theap_malloc_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:240
    - (inlined by) mi_theap_malloc_aligned at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:244
    - insn: b7640:	mov    0x8(%r8),%rax
- Ir=4194304 D1mr=1 DLmr=0 at 0xb7638
    - _mi_theap_get_free_small_page at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/include/mimalloc/internal.h:581
    - (inlined by) mi_theap_malloc_zero_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:214
    - (inlined by) mi_theap_malloc_aligned_at at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:240
    - (inlined by) mi_theap_malloc_aligned at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc-aligned.c:244
    - insn: b7638:	rex.WR
- Ir=65601 D1mr=0 DLmr=0 at 0xb7dc0
    - _mi_theap_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:243
    - insn: b7dc0:	endbr64
- Ir=65601 D1mr=0 DLmr=0 at 0xb7dc4
    - _mi_theap_malloc_zero_ex at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:232 (discriminator 1)
    - (inlined by) _mi_theap_malloc_zero at /home/runner/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/libmimalloc-sys-0.1.49/c_src/mimalloc/v3/src/alloc.c:244 (discriminator 1)
    - insn: b7dc4:	rex.W
