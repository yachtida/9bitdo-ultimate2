SECTIONS {
 .hook_rx 0x000012c4 : { *(.hook_rx) }
 .hook_poll 0x00001cc2 : { *(.hook_poll) }
 .tail 0x0000ee00 : { *(.text .text.*) . = ALIGN(4); *(.rodata .rodata.*) }
 /DISCARD/ : { *(.comment) *(.ARM.*) *(.note.*) }
}
