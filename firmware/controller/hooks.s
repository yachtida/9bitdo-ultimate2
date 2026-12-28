.section .hook_stack, "a"
.long 0x00847c00
.section .hook_scan, "ax"
tjl custom_scan_stub
.section .hook_report, "ax"
tjl custom_report_stub
.section .hook_queue, "ax"
tjl custom_queue
.section .hook_ring, "ax"
tjl custom_ring_head
.section .hook_send, "ax"
tjl custom_rf_send
.section .hook_config_rf, "ax"
tjl custom_config_dispatch
.section .hook_init, "ax"
tjl custom_24g_init
.section .hook_config_usb, "ax"
tjl custom_config_dispatch
.section .hook_ack, "ax"
tjl custom_rf_ack
.section .text.stubs, "ax"
.align 2
.thumb_func
custom_scan_stub:
    tpush {r0,r1,r2,lr}
    tadd r0,r4,#0
    tjl custom_scan
    tstorer r0,[r5,#0]
    tmov r3,#128
    tpop {r0,r1,r2,pc}
.align 2
.thumb_func
custom_report_stub:
    tpush {r0,r1,lr}
    tadd r0,r5,#0
    tjl custom_report
    tloadr r3,[r5,#0]
    tloadrh r2,[r5,#12]
    tloadr r6,stock_last_report_addr
    tloadr r7,[r6,#0]
    tcmp r0,#0
    tjeq no_force
    tadd r7,r3,#1
no_force:
    tpop {r0,r1,pc}
.align 2
stock_last_report_addr:
    .long 0x00846d24
