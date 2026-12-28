# Ultimate 2 Wireless custom input (development checkpoint)
Target: controller v1.10, USB 2.4G receiver v1.06, XInput + standard keyboard HID; no Steam or resident virtual controller software.
**EXPERIMENTAL SOURCE, DO NOT FLASH.** Both controller and receiver patch candidates now cross-compile and pass local base-image/size/checksum verification. Neither has been tested on hardware. The controller uses a build-time profile, and live configuration or permanent on-pad registration is not yet implemented. No installable release or proprietary stock image is included.

## Requirements
- Preserve normal gamepad operation, sticks, analog trigger behavior, rumble, and stock recovery.
- Existing Square (Map) + extra-button binding gesture: preserve chronological press edges for a held chord, not simply a bitmask. Capture RT then LT and LT then RT independently; replay in that order for configurable duration. Hold continues until physical mapped button release. Genuine simultaneous edges are ambiguous; reject rather than secretly reorder.
- Four independently configurable layers (normal, PL, PR, PL+PR); optional layer modifier outputs for PL/PR. Key binding is latched at the physical down edge and released when that same physical key is released, including after changing layer. Unassigned layer slots inherit base.
- Keyboard key and modifier combinations are produced as normal keyboard reports, not PC-side key injection. First verify the physical keyboard hotbar binding in FF14 gamepad mode (direct chat can consume printable keys).
- One-time configuration through dedicated software, stored on controller. Config reads/writes only after model/version negotiation; invalid profiles never activate. Protect pairing, calibration and existing recovery metadata.

## Evidence and remaining work
Controller's user-supplied .dat matched upstream pinned SHA-256 968edee528c23d56e2059288f90c109fa5135f060de5b403e72d0b6c50f5eb87 (app image 43d8cd222586f8a118d867cb60b0711dee504aed1354d548958d0e985dac30e7).
Upstream [MIT patch project](https://github.com/ClosetPie107/8bitdo-ultimate2-custom-firmware), commit c3672c83224ac9e40666faa1ae0265322e4df07b, builds against that stock image with Telink TC32 GCC 4.5.1. Its full Switch2 build takes almost all controller patch space; use minimal relevant hooks, not full feature patch. Existing RF sender hook at relocated 0x06be queues stick packets, shared protocol has negotiated 19/31-byte packets and existing ACK capability byte; need a new independently negotiated report format for keyboard status, preserving standalone IMU. Receiver currently has only a 512-byte known flash cave: identify additional safe code space and HID configuration/EP dispatch on its exact v1.06 image before writing a patch. Do not modify bootloader or recovery sector, partition, calibration, pairing or unknown flash. Do not program unknown or mismatching hardware. Capture of stock Square+extra binding sequence must be integrated at physical scan before stock mapping; stock analog trigger path must be preserved for pass-through, and digital trigger path only for deliberate mappings. Verify true output ordering under radio delay, retry and loss, and USB queue acceptance, not only RF receipt. Keyboard disconnect/unpair must clear all held keys.
Receiver v1.06 stock app SHA-256 verified: e5bc101ea9b9f1c970a7fbffe4a92261400ad49cbdb58d4190d08a6fd404b3fe. Static analysis found its existing XInput USB configuration already includes a keyboard HID interface (interface 1, EP2 IN, 8 ms; report ID 1), eliminating the need to change USB descriptors. The candidate receiver patch uses that endpoint with neutral-on-loss watchdog. Controller candidate uses a negotiated 31-byte stick/keyboard packet, raw scan/compositor and ring snapshots, with stock fallback on a receiver that lacks the capability. Both build offline against pinned images, with 7 controller hooks and 2 receiver hooks. **This remains an untested integration candidate**: verify endpoint buffering/ready semantics, raw extra-button identities, actual analog and radio output ordering, short taps under USB backpressure, reconnect/stock fallback, as well as the button-record gesture and config persistence. Do not flash either candidate until dry-run restoration and hardware-test plan are ready. Square and Home reserved for existing on-device registration and power/mode control.

## Host tests (Linux)
```
gcc -std=c11 -Wall -Wextra -Werror core/remap.c tests/test_remap.c -o remap-test
./remap-test
python3 tests/test_profile.py
gcc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined tests/test_keyboard_rf.c -o rf-test && ./rf-test
gcc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined tests/test_raw_bridge.c -o raw-test && ./raw-test
```
Target compilation: `tc32-elf-gcc -std=c99 -Os -ffreestanding -fno-builtin -Wall -Wextra -Werror -c core/remap.c` (produced 1360 bytes of text; requires firmware memset binding).
Offline config prototype: Python 3.10+ with Tkinter, `python config/editor.py`. JSON and experimental binary export only; no USB writes.

Sources are independently authored except upstream references. No vendor binary or personal config included.

## Experimental offline patch verification
Both builders require your own exact stock .dat and a local TC32 toolchain (TC32_BIN).
They verify stock SHA-256 and original instructions, allowed modifications, and firmware checksums; emit only JSON patch metadata marked UNTESTED_DO_NOT_FLASH. Do not use these JSONs with a flasher.
```
python firmware/controller/build.py --stock /path/to/controller-v1.10.dat --profile /path/to/profile.json --out controller-dev.json
python firmware/receiver/build.py --stock /path/to/receiver-v1.06.dat --out receiver-dev.json
```
Controller build-time profile changes require rebuild; live config needs safe, validated storage and a device protocol. User-provided stock binary data is not included in repository or CI.
