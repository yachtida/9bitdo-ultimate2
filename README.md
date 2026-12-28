# 9BitDo Studio

Unofficial custom firmware and a native Windows configuration editor for the **8BitDo Ultimate 2 Wireless** controller.

[Download the Windows ZIP from Releases](https://github.com/yachtida/9bitdo-ultimate2/releases) · [日本語の導入手順](docs/quick-start.md)

## Features

- Remap physical buttons, including PL, PR, L4 and R4.
- Ordered simultaneous holds and one-shot double taps with optional second-press hold. Timing is adjustable from 10 to 255 ms.
- Four input layers: Normal, PL, PR and PL+PR. Assign ordinary gamepad inputs or USB keyboard keys and modifiers.
- Native configuration UI, optional sample profiles, input monitor, automatic local settings backups.
- Settings are stored on the controller; no resident PC remapper is required in the supported wireless mode.

## Compatibility

| Component | Supported target |
| --- | --- |
| Controller | **Ultimate 2 Wireless** (Xbox-style layout), original controller firmware **v1.10** |
| USB receiver | Original Ultimate 2 Wireless 2.4 GHz receiver, firmware **v1.06** |
| Host | Windows 10/11 x64, 2.4 GHz XInput mode |
| Other models / modes | Ultimate 2 Bluetooth, Ultimate 2C, older Ultimate models, other firmware builds, consoles and Bluetooth mode are **not supported by this release**. |

Custom remapping, ordered sequences and keyboard layers are active only over the compatible 2.4 GHz XInput receiver. A normal USB wired connection uses the original controller input/mapping path.

The installers verify exact original firmware hashes, bootloader and update metadata. A matching version number alone is not sufficient. If a device fails inspection, stop; do not force it or use an image from another model.

> **Experimental firmware — use at your own risk.** This is an unofficial independent project, not supported or endorsed by 8BitDo. Flashing may permanently disable the device, affect warranty coverage or leave it unrecoverable. The tools verify backups and restrict writes to known application sectors, but hardware recovery is not guaranteed. No warranty is provided. Do not use on hardware you cannot afford to lose. Follow the terms of the applications where you use the controller.

## Install from the complete Windows ZIP

Extract the entire ZIP into a local writable folder. No separate compiler, vendor firmware file, Python installation or download is required: each installer creates its patch from the exact original firmware read from your own device. Keep the folder and the generated `9bitdo-recovery` backups.

**Already installed compatible custom firmware?** Just open the new editor. Do not flash again for editor/sample updates. Keep previous original backups and transaction files; copy the existing verified recovery files into the complete package's `9bitdo-recovery` folder if you intend to use its recovery tools. Never overwrite a different backup.

### 1. Inspect both devices (no writes)

Close the official 8BitDo software and any game. Connect the PC to AC power, prevent sleep, and disconnect other controllers.

If you previously assigned L4/R4/PL/PR using the controller's Square button, clear those legacy assignments before installation to avoid overlapping with custom layers. In a normal USB wired connection (receiver unplugged, **not** bootloader mode), hold each previously mapped extra button and press Square once. This clears only that button's previous mapping; it is not a factory reset.

- Run `9bitdo-preflight.exe`. Select 1 for the controller: remove the receiver, turn the controller off, hold LB+RB while connecting USB, then press Enter. Select 2 in a separate run for the receiver: turn off and unplug the controller, connect only the receiver. **Both must report PASS.**
- Initial inspection applies to the original firmware. Already-patched devices should use the corresponding qualification tool's read-only inspection instead, with their existing recovery backups.

### 2. Receiver first

1. Turn off and unplug the controller; connect only the receiver.
2. Run `9bitdo-receiver-qualification.exe`, select **1** (read-only inspection and backup). Continue only after PASS.
3. Run it again, select **2**. After inspection, read the warnings and type `INSTALL RECEIVER` only if you accept the risk. Do not unplug anything until PASS.
4. Unplug and reconnect the receiver, turn on the still-original controller, check normal wireless pairing, buttons, sticks and triggers. Stop if anything is unexpected.

### 3. Controller second

1. Remove the receiver, turn off the controller, and connect USB while holding LB+RB.
2. Run `9bitdo-controller-qualification.exe`, select **1** (read-only inspection and backup). Continue only after PASS.
3. Run it again with the same bootloader connection, select **2**, read the warnings and type `INSTALL CONTROLLER` only if you accept the risk.
4. After PASS, unplug USB, reconnect the receiver and resume normal 2.4 GHz wireless mode. Check normal input before customizing.

### 4. Configure

Open `9bitdo-editor.exe`, select **本体から読込** (read from device), choose the buttons and layer, configure a mode, and select **適用する** (apply). Select **本体へ保存** (save to device). The previous slot is backed up automatically and the new profile is read back and verified. The editor must detect compatible firmware on both devices and an unused reserved stock macro slot; it refuses unknown data. Save while the controller is neutral.

The optional `samples/` folder contains importable JSON profiles. Standard gamepad mapping is the default. The input monitor (**入力確認**) can check physical output.

## Recovery and troubleshooting

- **Do not delete** `9bitdo-recovery` (original app images, transaction files). Settings backups created by the editor are separate, in `%LOCALAPPDATA%\9BitDo Studio\backups`.
- Restore only using the matching qualification tool and its verified original backup. For the controller, enter bootloader mode as above, select **3**, and confirm `RESTORE CONTROLLER`. For the receiver, connect only the receiver, select **3**, and confirm `RESTORE RECEIVER`. Verify ordinary wireless operation after restoring both.
- If a flash fails, **do not blindly retry or force update**. Maintain the indicated connection, preserve the exact error and backups, and consult the detailed recovery instructions. Recovery may be impossible.
- If an extra button still performs its old Square-button mapping in addition to a custom layer, unplug the receiver, connect the controller normally via USB, hold that extra button and press Square once, then reconnect via 2.4 GHz. This workaround was confirmed on hardware; no firmware reflash is needed.
- If the editor reports invalid or unknown profile data, stop saving. Use the read-only slot inspector to produce a local diagnostic. It does not write to the device. Do not share your original firmware backups publicly.
- [Receiver details](docs/receiver-qualification.md) · [Controller details](docs/controller-qualification.md) · [Developer notes](docs/development.md)

## Verification status

One physical controller/receiver pair has passed staged installation, normal wireless input, settings read/save, button remapping and double-tap input. Broader hardware compatibility, physical recovery and keyboard layer output need further validation. Automated tests check protocol guards, profile codec, remap behavior and simulated interrupted firmware programming. These tests are not a guarantee of hardware safety.

The project ships custom patches and tools, not proprietary stock firmware. The upstream reference is [ClosetPie107/8bitdo-ultimate2-custom-firmware](https://github.com/ClosetPie107/8bitdo-ultimate2-custom-firmware); its MIT notice is included in the ZIP. Product names identify compatibility only.
