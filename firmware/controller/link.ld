SECTIONS {
 .hook_stack 0x000000d4 : { *(.hook_stack) }
 .hook_ring 0x000002ee : { *(.hook_ring) }
 .hook_send 0x00000372 : { *(.hook_send) }
 .hook_scan 0x00000622 : { *(.hook_scan) }
 .hook_report 0x000006ae : { *(.hook_report) }
 .hook_queue 0x000006be : { *(.hook_queue) }
 .hook_ack 0x00000cae : { *(.hook_ack) }
 .cave 0x0000a040 : { *(.text .text.*) . = ALIGN(4); *(.rodata .rodata.*) }
 /DISCARD/ : { *(.comment) *(.ARM.*) *(.note.*) }
}
