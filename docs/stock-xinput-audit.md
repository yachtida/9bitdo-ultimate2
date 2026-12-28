# Stock XInput audit — Ultimate 2 Wireless v1.10 + 2.4G receiver v1.06

Scope: reverse engineering the supplied exact stock application images, without programming a device. All addresses below are flash addresses. Some controller and receiver routines execute in relocated RAM; distinguish call target relocation from flash address. No guarantee of absence of other bugs. Physical XInput behavior is not yet measured.

## Finding A — likely stock analog macro defect (static instruction evidence)
Controller routine 0x13d50 processes macro records. At 0x13e06–0x13e3e it extracts the macro's requested analog trigger bytes (the 16-bit field at step offset 4), reads the current packed LT/RT word, and checks whether the current LT byte is zero and the requested low byte is nonzero.
The branch at 0x13e26 performs **bitwise AND** between the current packed trigger word and requested LT byte, then stores the result. With current LT zero, this always produces zero, also dropping the high (RT) byte. In contrast the RT path at 0x13e34–0x13e3c combines the requested high byte with the low byte using OR. Example: hardware RT=154, LT=0; macro requests analog LT=128, RT=0. Current word 0x9a00 AND 0x0080 produces 0. The intended result is likely 0x9a80, if the surrounding merge semantics preserve the other physical trigger. This is a strong static logic defect, not a hardware reproduction.
The ordinary button-mask LT/RT macro path is separate, and the official software generally writes that instead of this analog field. Therefore this finding does not imply all trigger macros are broken. It can impact a more complete implementation of analog macro outputs. Do not apply an unchecked instruction patch; first use a controlled test with the exact relevant macro format.

## Finding B — no evidence of the exact Switch ZR repeat defect on XInput
Controller turbo handling covers the LT/RT trigger masks in 0x14d4c–0x14e86, including clearing individual analog bytes and setting them to full scale in the appropriate branches. The receiver XInput converter at 0x69d0 copies the two transmitted trigger bytes directly into report offset 3/4 (0x6b40–0x6b4a), rather than deriving pressure from a separate digital-bit test. This supports the conclusion that the normal XInput turbo path is intended to honor both analog trigger states. It does not prove runtime timing or all combination cases correct.
The [manufacturer firmware history](https://support.8bitdo.com/) records trigger turbo fixes in 1.03 and RT during macro playback in 1.05. v1.10 is a later app image independently verified by SHA-256 from the supplied file; the public history page may lag the updater.

## Finding C — reported shared controller-side stick pauses
The [upstream custom firmware research](https://github.com/ClosetPie107/8bitdo-ultimate2-custom-firmware/blob/main/docs/u2w-controller.md) describes a peer-MCU UART buffer wrap defect that can stall stick samples for about 17 ms. Its authors measured a shorter stock stall during 2.4G DInput movement and tested a workaround. XInput also receives stick samples from that controller-side path, so this is a useful regression test; XInput-specific frequency and effects are not measured here.

## Practical verification
Run the **read-only** Windows XInput checker, `python tools/xinput_check.py`, before flashing and after any candidate is tested.
- LT and RT turbo separately: repeated rises/falls, expected zero when released, no unintended other trigger.
- Ordered hold LT→RT and RT→LT: both states independently observed, both released; explicit test of trigger order. Actual game-frame timing still requires in-game verification.
- Continuous stick rotation: collect unchanged noncenter intervals and actual sample cadence; human movement pauses and Windows sampling are confounders. A reported unchanged interval alone is no proof of a controller bug.
- Existing stock macro button-mask tests vs experimental raw analog field are separate; the tool does not write either kind of macro.

No stock firmware was changed by this audit.
