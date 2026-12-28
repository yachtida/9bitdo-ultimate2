/* Relocated RAM call sites, addresses below correspond to image offsets. */
.section .hook_rx, "ax"
tjl keyboard_rx
.section .hook_poll, "ax"
tjl keyboard_poll
