# Development notes

Historical reverse-engineering and validation notes; refer to the root README for the current supported installation procedure and release status.

# 9BitDo Studio — Ultimate 2 Wireless
Target: controller v1.10, USB 2.4G receiver v1.06, XInput + standard keyboard HID; no Steam or resident virtual controller software.
**Experimental development preview.** [Download the Windows configuration tools from GitHub Releases](https://github.com/yachtida/9bitdo-ultimate2/releases). One physical controller/receiver pair has passed staged flashing, ordinary wireless input, wireless settings read/save, a direct button remap and L4/R4 double-tap. Broader hardware compatibility, keyboard layers and physical recovery still need verification. The release contains guarded qualification tools; it does not distribute proprietary stock images. Do not flash unqualified hardware.

## Requirements
- Preserve normal gamepad operation, sticks, analog trigger behavior, rumble, and stock recovery.
- Existing Square (Map) + extra-button binding gesture: preserve chronological press edges for a held chord, not simply a bitmask. Capture RT then LT and LT then RT independently; replay in that order for configurable duration. Hold continues until physical mapped button release. Genuine simultaneous edges are ambiguous; reject rather than secretly reorder.
- Four independently configurable layers (normal, PL, PR, PL+PR); optional layer modifier outputs for PL/PR. Key binding is latched at the physical down edge and released when that same physical key is released, including after changing layer. Unassigned layer slots inherit base.
- Keyboard key and modifier combinations are produced as normal keyboard reports, not PC-side key injection. Verify key bindings in the target application and resolve shortcut conflicts.
- One-time configuration through dedicated software, stored on controller. Custom capability must be verified before writes; configuration reserves the stock XInput profile 3 / macro 4 sector (0x6b000) and refuses active or unknown macro data. It backs up the previous sector and commits the profile header last. No bootloader, pairing, calibration or existing recovery metadata is written by the settings program.

## Evidence and remaining work
Controller's user-supplied .dat matched upstream pinned SHA-256 968edee528c23d56e2059288f90c109fa5135f060de5b403e72d0b6c50f5eb87 (app image 43d8cd222586f8a118d867cb60b0711dee504aed1354d548958d0e985dac30e7).
Upstream [MIT patch project](https://github.com/ClosetPie107/8bitdo-ultimate2-custom-firmware), commit c3672c83224ac9e40666faa1ae0265322e4df07b, builds against that stock image with Telink TC32 GCC 4.5.1. Its full Switch2 build takes almost all controller patch space; use minimal relevant hooks, not full feature patch. Existing RF sender hook at relocated 0x06be queues stick packets, shared protocol has negotiated 19/31-byte packets and existing ACK capability byte; need a new independently negotiated report format for keyboard status, preserving standalone IMU. Receiver currently has only a 512-byte known flash cave: identify additional safe code space and HID configuration/EP dispatch on its exact v1.06 image before writing a patch. Do not modify bootloader or recovery sector, partition, calibration, pairing or unknown flash. Do not program unknown or mismatching hardware. Capture of stock Square+extra binding sequence must be integrated at physical scan before stock mapping; stock analog trigger path must be preserved for pass-through, and digital trigger path only for deliberate mappings. Verify true output ordering under radio delay, retry and loss, and USB queue acceptance, not only RF receipt. Keyboard disconnect/unpair must clear all held keys.
Receiver v1.06 stock app SHA-256 verified: e5bc101ea9b9f1c970a7fbffe4a92261400ad49cbdb58d4190d08a6fd404b3fe. Static analysis found its existing XInput USB configuration already includes a keyboard HID interface (interface 1, EP2 IN, 8 ms; report ID 1), eliminating the need to change USB descriptors. The candidate receiver patch uses that endpoint with neutral-on-loss watchdog. Controller candidate uses a negotiated 31-byte stick/keyboard packet, raw scan/compositor and ring snapshots, with stock fallback on a receiver that lacks the capability. Both build offline against pinned images, with 10 controller hooks and 3 receiver hooks. **This remains an experimental integration candidate**: verify endpoint buffering/ready semantics, raw extra-button identities, actual analog and radio output ordering, short taps under USB backpressure, reconnect/stock fallback, as well as the button-record gesture and config persistence on hardware. Do not flash either candidate until read-only preflight, recovery and hardware-test plan are ready. Square and Home reserved for existing on-device registration and power/mode control.

## Host tests (Linux)
```
gcc -std=c11 -Wall -Wextra -Werror core/remap.c tests/test_remap.c -o remap-test
./remap-test
python3 tests/test_profile.py
gcc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined tests/test_keyboard_rf.c -o rf-test && ./rf-test
gcc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined tests/test_raw_bridge.c -o raw-test && ./raw-test
```
Target compilation: `tc32-elf-gcc -std=c99 -Os -ffreestanding -fno-builtin -Wall -Wextra -Werror -c core/remap.c` (produced 1360 bytes of text; requires firmware memset binding).
Settings app: Python 3.10+ with PySide6-Essentials 6.8.3 (install with pip). `python config/editor.py` supports JSON/binary export and guarded experimental HID read/write via hidapi. No firmware flashing. The app will refuse stock firmware, active macro slot, unknown slot contents or missing receiver capability. Before every explicit device save, the previous 4 KB settings slot is automatically saved to a unique local file under `%LOCALAPPDATA%\9BitDo Studio\backups` (Linux: `$XDG_DATA_HOME/9BitDo Studio/backups`, default `~/.local/share`). No backup-location dialog; any backup failure aborts before erase. Existing backups are never overwritten or silently deleted.

Sources are independently authored except upstream references. No vendor binary or personal config included.

## Experimental offline patch verification
Both builders require your own exact stock .dat and a local TC32 toolchain (TC32_BIN).
They verify stock SHA-256 and original instructions, allowed modifications, and firmware checksums; emit only JSON patch metadata marked UNTESTED_DO_NOT_FLASH. Do not use these JSONs with a flasher.
```
python firmware/controller/build.py --stock /path/to/controller-v1.10.dat --profile /path/to/profile.json --out controller-dev.json
python firmware/receiver/build.py --stock /path/to/receiver-v1.06.dat --out receiver-dev.json
```
Controller embedded fallback is a build-time profile. A valid persistent profile supersedes it after host provisioning of the reserved sector. The Square + extra-button gesture appends a power-loss-tolerant ordered binding record without erasing the sector. The settings app reads the resulting journal. Journal-full writes are refused; save the profile again in the app to compact it. Physical support is unverified. User-provided stock binary data is not included in repository or CI.

## Read-only Windows preflight
Install Python 3.10+ and hidapi (`py -3 -m pip install hidapi`). Close Ultimate Software; disconnect other 8BitDo devices.
- Controller: turn it off, hold LB+RB, plug it in via USB. Run `py -3 tools/preflight.py controller`.
- Receiver: disconnect controller from USB, turn it off so its adapter is idle. Run `py -3 tools/preflight.py receiver --enter-receiver-boot`. This only reboots the verified idle receiver into update mode and reads stock bytes; it cannot erase/program flash. Unplug/replug afterwards.
The script verifies exact logical model, bootloader and stock app hashes, update metadata and receiver recovery staging image. Success is necessary but not sufficient for safe flashing. It does not read pairing/calibration records. Optional `--backup <new.bin>` saves the verified stock app locally.

## Remaining hardware qualification
Before permitting actual programming, verify receiver endpoint-2 buffer layout and real poll/ACK behavior, controller stack headroom after reserving 1024 B, stock raw extra-button identity, fast tap capture, neutral release after radio loss, normal XInput/analog behavior, journal save and recoverability on physical hardware. These experimental candidates do not constitute a supported firmware release. 

## Hold-sequence development checkpoint (profile v2)

The firmware now uses one bounded hold-sequence engine for ordered holds, a trigger double-tap followed by a hold, mixed keyboard/pad transitions and optional per-transition delay. The sequence never loops; the final state belongs to the physical input that invoked it. An optional LT/RT-only guard cancels face/direction presses that begin before the final trigger state has been RF-acknowledged, requiring a fresh press to avoid unintended inputs. RF ACK is not USB acceptance; verify actual XInput/HID reports physically.

The profile record remains 20 bytes (16-byte instruction payload); v2 recognizes sequence bindings, while v1 profiles remain importable. The config capability version is bumped to 2 to prevent accidental configuration of an old firmware candidate. The Square gesture now records press/release edges while one extra is held, allowing RT→release→RT capture; ambiguous scans are rejected. The receiver patch is unchanged. Windows 9BitDo Studio GUI includes a native dark theme, clickable front/rear/top reference-based Ultimate 2 Wireless controller illustration, simple Normal / ordered chord / double-tap (optional final hold) / keyboard / layer modes, advanced visual step editor, optional profile presets (standard profile on first launch), and a local focused read-only XInput/keyboard input monitor.

See the [quick start and physical preflight](quick-start.md) and [sample profiles](../samples/). New host tests cover ACK-gated transition, cancellation, ownership, timer wrap, trigger transition guard, profile format and C/Python validator parity. The firmware and configuration transport remain experimental; broader hardware and recovery verification are pending.

Controller art is an independently drawn interactive schematic based on the [Ultimate 2 Wireless product photographs](https://www.8bitdo.com/ultimate-2-wireless-controller/) and the [official control layout](https://download.8bitdo.com/Manual/Controller/Ultimate/Ultimate-2-Wireless-Controller.pdf). No manufacturer product image is distributed. Rear and top views are oriented from the back (physical right is at image left).

## Staged receiver hardware qualification

After the stock controller and receiver both pass read-only preflight, the separate
[receiver qualification tool](receiver-qualification.md) can make and verify
a local stock backup without writing to the device (menu 1).
Menus 2 and 3 require typed confirmation and are restricted to the exact v1.06
receiver and the three affected application sectors (two sectors for the v1-to-v2 upgrade), with checksum-sector invalidation,
checksum-last programming and full-image readback. The stock recovery copy and
bootloader remain untouched. Receiver v2 explicitly forwards command 0x9b00, which the stock receiver whitelist rejected. Physical programming has succeeded on one pair; hardware recovery has **not yet been
validated**. Do not treat this experimental tool as a general firmware release or flash the controller
together with the receiver. No stock binaries are shipped. The generated candidate
contains only our patch and its pinned hashes.

The separate [controller qualification tool](controller-qualification.md)
is stage two only after the receiver passes compatibility testing. It builds a
pinned standard-profile candidate from the device's own exact stock app and
requires a verified local backup, typed confirmation, bounded sector writes,
header-last erase order and checksum-last commit. A restoration transaction
cannot change bootloader, pairing, calibration or unrelated app sectors.



