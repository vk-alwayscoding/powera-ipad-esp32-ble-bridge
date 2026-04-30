# PowerA to iPad ESP32 BLE Controller Bridge

This project bridges a PowerA Bluetooth controller to iPad games through an ESP32.

Flow:

```text
PowerA Controller -> Windows PC -> USB Serial -> ESP32 -> BLE Xbox-style HID -> iPad
```

The ESP32 does not act as a USB/Bluetooth host for the PowerA controller. The Windows PC reads the controller, converts its state into fixed 11-byte serial packets, and the ESP32 retransmits that state as an Xbox-style BLE HID gamepad.

## Current Status

- ESP32 BLE Xbox-style HID works with iPad and Dead Cells.
- Serial packet input into ESP32 works.
- PowerA controller input is read on Windows through HID.
- Controller button mapping is calibrated into JSON.
- The live sender uses that JSON mapping to transmit controller state to the ESP32.

## Hardware

- Normal ESP32 board
- Windows PC
- PowerA controller connected to Windows over Bluetooth
- ESP32 connected to Windows over USB serial
- iPad paired to ESP32 over BLE

## Arduino Dependencies

Install these in Arduino IDE:

- ESP32-BLE-CompositeHID by Mystfit
- NimBLE-Arduino
- Callback by Tom Stewart
- ESP32 board package

Use the sketch:

```text
XboxXInputControllerModIPAD/XboxXInputControllerModIPAD.ino
```

The sketch uses the Mystfit Xbox One S controller configuration. Do not switch it back to generic BLE gamepad for iPad testing.

## ESP32 Serial Packet

The ESP32 expects fixed 11-byte packets at `921600` baud:

```text
Byte 0:  Header = 0xAA
Byte 1:  Buttons low
Byte 2:  Buttons high
Byte 3:  LX
Byte 4:  LY
Byte 5:  RX
Byte 6:  RY
Byte 7:  LT
Byte 8:  RT
Byte 9:  DPad
Byte 10: Checksum
```

Checksum is XOR of bytes `0..9`.

Axis values are unsigned bytes:

```text
0   = minimum
128 = center
255 = maximum
```

If no valid packet is received for 100 ms, the ESP32 sends one neutral report to prevent stuck input.

## Windows Python Setup

Install Python packages:

```powershell
python -m pip install pyserial hidapi
```

`pygame` is not required.

## Calibrate Controller Mapping

Close anything using `COM8` first.

Run:

```powershell
python -u .\pc_powera_calibrate.py
```

If the controller has no Share/Capture button:

```powershell
python -u .\pc_powera_calibrate.py --skip-share
```

This creates:

```text
pc_powera_mapping.json
```

The sender uses this file for button and DPad mapping.

## Run Bridge

Flash the ESP32 sketch first, pair the ESP32 to the iPad, then run:

```powershell
python -u .\pc_powera_hid_sender.py --port COM8
```

Debug mode:

```powershell
python -u .\pc_powera_hid_sender.py --port COM8 --debug
```

If input feels delayed, try a lower sender rate:

```powershell
python -u .\pc_powera_hid_sender.py --port COM8 --rate 30
```

Only one program can use `COM8` at a time. Close Arduino Serial Monitor before running the sender.

## Important Notes

- The iPad compatibility depends on the Mystfit Xbox-style CompositeHID setup.
- If the iPad stops recognizing the controller correctly, forget the Bluetooth device on the iPad and pair again.
- The Arduino Serial Monitor sends text, not raw binary packets. Use the Python sender or PowerShell/.NET serial writes for real packet testing.
- `pc_powera_mapping.json` is device-specific. Re-run calibration if the controller report layout changes.

## Main Files

- `XboxXInputControllerModIPAD/XboxXInputControllerModIPAD.ino` - ESP32 BLE Xbox HID serial bridge
- `pc_powera_calibrate.py` - interactive PowerA HID mapping tool
- `pc_powera_hid_sender.py` - live PowerA HID to ESP32 serial sender
- `pc_powera_mapping.json` - calibrated controller mapping

## Debug Tools

The `debug/` folder contains helper scripts used while discovering the controller report layout. They are not required for normal use.

- `debug/pc_hid_probe.py` - lists HID devices visible to Python `hidapi`
- `debug/pc_hid_dump.py` - dumps raw HID reports from the PowerA controller
- `debug/pc_hid_capture.py` - captures raw changes for a named control
- `debug/pc_powera_button_capture.py` - captures byte/bit changes for one button
- `debug/pc_xinput_probe.py` - checks whether Windows exposes the controller through XInput
- `debug/pc_powera_sender.ps1` - older PowerShell sender experiment

Typical debug commands:

```powershell
python -u .\debug\pc_hid_probe.py
python -u .\debug\pc_hid_dump.py
python -u .\debug\pc_powera_button_capture.py X 8
```

If the normal calibration works, you do not need the debug scripts.
