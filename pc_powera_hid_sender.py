import argparse
import json
import struct
import sys
import time
from pathlib import Path

import hid
import serial


POWER_A_VID = 0x20D6
POWER_A_PID = 0x401C
PACKET_HEADER = 0xAA

DEFAULT_MAPPING = {
    "axes": {
        "lx": {"offset": 1, "format": "u16le", "invert": False},
        "ly": {"offset": 3, "format": "u16le", "invert": False},
        "rx": {"offset": 5, "format": "u16le", "invert": False},
        "ry": {"offset": 7, "format": "u16le", "invert": False},
    },
    "triggers": {
        "lt": {"offset": 9, "format": "u8"},
        "rt": {"offset": 10, "format": "u8"},
    },
    "buttons": {
        "a": {"kind": "bit", "offset": 14, "mask": 0x01, "active_high": True, "packet_bit": 0},
        "b": {"kind": "bit", "offset": 14, "mask": 0x02, "active_high": True, "packet_bit": 1},
    },
    "dpad": {},
    "options": {
        "rate_hz": 60,
        "deadzone": 6,
    },
}


def find_powera_path():
    for info in hid.enumerate(POWER_A_VID, POWER_A_PID):
        if info.get("usage_page") == 0x0001 and info.get("usage") == 0x0005:
            return info["path"]
    return None


def u16le(report, offset):
    if len(report) < offset + 2:
        return 0x8000
    return struct.unpack_from("<H", bytes(report), offset)[0]


def load_mapping(path):
    mapping_path = Path(path)
    if mapping_path.exists():
        with mapping_path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    print(f"Mapping file not found: {mapping_path}. Falling back to minimal A/B mapping.")
    return DEFAULT_MAPPING


def read_u8(report, offset, default=0):
    if len(report) <= offset:
        return default
    return report[offset]


def read_mapped_value(report, spec, default=0):
    fmt = spec.get("format", "u8")
    offset = spec.get("offset", 0)
    if fmt == "u16le":
        return u16le(report, offset)
    return read_u8(report, offset, default)


def u16_to_byte(value, invert=False, deadzone=6):
    value = 65535 - value if invert else value
    byte_value = max(0, min(255, round(value * 255 / 65535)))
    if abs(byte_value - 128) <= deadzone:
        return 128
    return byte_value


def make_packet(buttons, lx, ly, rx, ry, lt, rt, dpad):
    packet = bytearray(
        [
            PACKET_HEADER,
            buttons & 0xFF,
            (buttons >> 8) & 0xFF,
            lx,
            ly,
            rx,
            ry,
            lt,
            rt,
            dpad,
            0,
        ]
    )
    checksum = 0
    for value in packet[:10]:
        checksum ^= value
    packet[10] = checksum
    return packet


def control_active(report, spec):
    offset = spec.get("offset")
    if offset is None or len(report) <= offset:
        return False

    kind = spec.get("kind", "bit")
    value = report[offset]

    if kind == "bit":
        active = bool(value & spec.get("mask", 0))
        return active if spec.get("active_high", True) else not active

    if kind == "value":
        return value == spec.get("pressed")

    return False


def get_button_mask(report, mapping):
    mask = 0
    for spec in mapping.get("buttons", {}).values():
        packet_bit = spec.get("packet_bit")
        if packet_bit is not None and control_active(report, spec):
            mask |= 1 << packet_bit
    return mask


def get_dpad(report, mapping):
    dpad = mapping.get("dpad", {})
    up = control_active(report, dpad.get("up", {}))
    right = control_active(report, dpad.get("right", {}))
    down = control_active(report, dpad.get("down", {}))
    left = control_active(report, dpad.get("left", {}))

    if up and right:
        return 2
    if right and down:
        return 4
    if down and left:
        return 6
    if left and up:
        return 8
    if up:
        return 1
    if right:
        return 3
    if down:
        return 5
    if left:
        return 7
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="COM8")
    parser.add_argument("--baud", type=int, default=921600)
    parser.add_argument("--mapping", default=str(Path(__file__).with_name("pc_powera_mapping.json")))
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--rate", type=float)
    args = parser.parse_args()

    mapping = load_mapping(args.mapping)
    options = mapping.get("options", {})
    rate = args.rate or float(options.get("rate_hz", 60))
    deadzone = int(options.get("deadzone", 6))

    path = find_powera_path()
    if not path:
        print("PowerA Bluetooth HID interface not found.")
        return 1

    pad = hid.device()
    pad.open_path(path)
    pad.set_nonblocking(True)

    ser = serial.Serial(args.port, args.baud, timeout=0, write_timeout=0)
    print(
        f"PowerA HID sender running: {args.port} @ {args.baud}, {rate:g} Hz, "
        f"mapping={args.mapping}. Press Ctrl+C to stop."
    )

    last_debug = None
    last_report = None
    next_send = time.perf_counter()
    interval = 1.0 / rate
    try:
        while True:
            while True:
                report = pad.read(128)
                if not report:
                    break
                last_report = report

            now = time.perf_counter()
            if now < next_send:
                time.sleep(min(0.001, next_send - now))
                continue

            next_send = now + interval

            if last_report:
                axes = mapping.get("axes", {})
                triggers = mapping.get("triggers", {})
                lx = u16_to_byte(
                    read_mapped_value(last_report, axes.get("lx", DEFAULT_MAPPING["axes"]["lx"]), 0x8000),
                    invert=axes.get("lx", {}).get("invert", False),
                    deadzone=deadzone,
                )
                ly = u16_to_byte(
                    read_mapped_value(last_report, axes.get("ly", DEFAULT_MAPPING["axes"]["ly"]), 0x8000),
                    invert=axes.get("ly", {}).get("invert", False),
                    deadzone=deadzone,
                )
                rx = u16_to_byte(
                    read_mapped_value(last_report, axes.get("rx", DEFAULT_MAPPING["axes"]["rx"]), 0x8000),
                    invert=axes.get("rx", {}).get("invert", False),
                    deadzone=deadzone,
                )
                ry = u16_to_byte(
                    read_mapped_value(last_report, axes.get("ry", DEFAULT_MAPPING["axes"]["ry"]), 0x8000),
                    invert=axes.get("ry", {}).get("invert", False),
                    deadzone=deadzone,
                )
                lt = read_mapped_value(last_report, triggers.get("lt", DEFAULT_MAPPING["triggers"]["lt"]))
                rt = read_mapped_value(last_report, triggers.get("rt", DEFAULT_MAPPING["triggers"]["rt"]))
                buttons = get_button_mask(last_report, mapping)
                dpad = get_dpad(last_report, mapping)
            else:
                lx = ly = rx = ry = 128
                lt = rt = buttons = dpad = 0

            packet = make_packet(buttons, lx, ly, rx, ry, lt, rt, dpad)
            ser.write(packet)

            if args.debug:
                raw = tuple(last_report[9:17]) if last_report else ()
                debug = (buttons, lx, ly, rx, ry, lt, rt, dpad, raw)
                if debug != last_debug:
                    last_debug = debug
                    print(
                        f"buttons=0x{buttons:04X} dpad={dpad} "
                        f"lx={lx:3} ly={ly:3} rx={rx:3} ry={ry:3} lt={lt:3} rt={rt:3} "
                        f"raw9_16={' '.join(f'{b:02X}' for b in raw)}"
                    )
    except KeyboardInterrupt:
        pass
    finally:
        try:
            ser.write(make_packet(0, 128, 128, 128, 128, 0, 0, 0))
        finally:
            ser.close()
            pad.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
