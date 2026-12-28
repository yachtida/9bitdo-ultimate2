# 9BitDo Ultimate 2 — development
Target: controller v1.10, USB 2.4G receiver v1.06, XInput + standard keyboard HID; no Steam or resident virtual controller software.
**NOT FLASHABLE. No firmware image for the new feature is included.** The portable remap core builds for the TC32 target but is not injected into the controller, and the receiver USB/2.4G code is not yet implemented.

## Requirements
- Preserve normal gamepad operation, sticks, analog trigger behavior, rumble, and stock recovery.
- Existing Square (Map) + extra-button binding gesture: preserve chronological press edges for a held chord, not simply a bitmask. Capture RT then LT and LT then RT independently; replay in that order for configurable duration. Hold continues until physical mapped button release. Genuine simultaneous edges are ambiguous; reject rather than secretly reorder.
- Four independently configurable layers (normal, PL, PR, PL+PR); optional layer modifier outputs for PL/PR. Key binding is latched at the physical down edge and released when that same physical key is released, including after changing layer. Unassigned layer slots inherit base.
- Keyboard key and modifier combinations are produced as normal keyboard reports, not PC-side key injection. First verify the physical keyboard hotbar binding in FF14 gamepad mode (direct chat can consume printable keys).
- One-time configuration through dedicated software, stored on controller. Config reads/writes only after model/version negotiation; invalid profiles never activate. Protect pairing, calibration and existing recovery metadata.

## Evidence and remaining work
Verified official controller .dat matched upstream pinned SHA-256 968edee528c23d56e2059288f90c109fa5135f060de5b403e72d0b6c50f5eb87 (app image 43d8cd222586f8a118d867cb60b0711dee504aed1354d548958d0e985dac30e7).
Upstream [MIT patch project](https://github.com/ClosetPie107/8bitdo-ultimate2-custom-firmware), commit c3672c83224ac9e40666faa1ae0265322e4df07b, builds against that stock image with Telink TC32 GCC 4.5.1. Its full Switch2 build takes almost all controller patch space; use minimal relevant hooks, not full feature patch. Existing RF sender hook at relocated 0x06be queues stick packets, shared protocol has negotiated 19/31-byte packets and existing ACK capability byte; need a new independently negotiated report format for keyboard status, preserving standalone IMU. Receiver currently has only a 512-byte known flash cave: identify additional safe code space and HID configuration/EP dispatch on its exact v1.06 image before writing a patch. Do not modify bootloader or recovery sector, partition, calibration, pairing or unknown flash. Do not program unknown or mismatching hardware. Capture of stock Square+extra binding sequence must be integrated at physical scan before stock mapping; stock analog trigger path must be preserved for pass-through, and digital trigger path only for deliberate mappings. Verify true output ordering under radio delay, retry and loss, and USB queue acceptance, not only RF receipt. Keyboard disconnect/unpair must clear all held keys.
Receiver stock data file pending. Planned firmware integration, storage, on-device config protocol, keyboard USB descriptors and physical-device validation are not complete.

## Host tests (Linux)
```
gcc -std=c11 -Wall -Wextra -Werror core/remap.c tests/test_remap.c -o remap-test
./remap-test
python3 tests/test_profile.py
```
Target compilation: `tc32-elf-gcc -std=c99 -Os -ffreestanding -fno-builtin -Wall -Wextra -Werror -c core/remap.c` (produced 1360 bytes of text; requires firmware memset binding).
Offline config prototype: Python 3.10+ with Tkinter, `python config/editor.py`. JSON and experimental binary export only; no USB writes.

Sources are independently authored except upstream references. No vendor binary or personal config included.
