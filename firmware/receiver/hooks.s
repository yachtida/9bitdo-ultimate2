/* Relocated RAM call sites, addresses below correspond to image offsets. */
.section .hook_rx, "ax"
tjl keyboard_rx
.section .hook_poll, "ax"
tjl keyboard_poll

/* Stock vendor forwarder at flash 0xc2b0 whitelists command IDs; the
 * final compare/branch at 0xc31a rejects every unknown command. Preserve
 * all existing choices and add exactly 0x9b00. r0/r1 (forward args) and
 * r3 (command) stay intact; saved outer LR is on the stock stack.
 * tjl return address = 0xc31e (accept); reject = 0xc326. */
.section .hook_vendor, "ax"
tjl custom_vendor_allow
.section .text.vendor, "ax"
.align 2
.thumb_func
custom_vendor_allow:
    tcmp r3,#19
    tjeq vendor_yes
    tmov r2,#0x9b
    tshftl r2,r2,#8
    tcmp r3,r2
    tjeq vendor_yes
    tmov r2,lr
    tadd r2,r2,#8
    tjex r2
vendor_yes:
    tjex lr
