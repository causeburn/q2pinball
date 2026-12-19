/* glibc-style MIPS __start for a dynamic binary on the Q2 (glibc 2.28, nan2008): calls
 * __libc_start_main(main, argc, argv, 0, 0, rtld_fini, stack_end). */
__asm__(".set noreorder\n.globl __start\n__start:\n"
        "lui $28, %hi(_gp)\naddiu $28, $28, %lo(_gp)\n"
        "move $31, $0\nlw $5, 0($29)\naddiu $6, $29, 4\n"
        "li $8, -8\nand $29, $29, $8\naddiu $29, $29, -32\n"
        "lui $4, %hi(main)\naddiu $4, $4, %lo(main)\nmove $7, $0\n"
        "sw $0, 16($29)\nsw $2, 20($29)\nsw $29, 24($29)\n"
        "lw $25, %call16(__libc_start_main)($28)\njalr $25\nnop\n"
        "1: b 1b\nnop\n.set reorder\n");
const int _IO_stdin_used = 0x20001; /* crt1.o's marker: the new libio */
