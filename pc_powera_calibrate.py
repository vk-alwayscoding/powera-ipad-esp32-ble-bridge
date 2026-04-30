import argparse
import json
import sys
import time
from pathlib import Path

import hid


POWER_A_VID = 0x20D6
POWER_A_PID = 0x401C

PACKET_BUTTON_BITS = {
    "a": 0,
    "b": 1,
    "x": 2,
    "y": 3,
    "lb": 4,
    "rb": 5,
    "select": 6,
    "start": 7,
    "ls": 8,
    "rs": 9,
    "share": 10,
}

BUTTON_LABELS = {
    "a": "A",
    "b": "B",
    "x": "X",
    "y": "Y",
    "lb": "LB",
    "rb": "RB",
    "select": "View / Back / Select",
    "start": "Menu / Start",
    "ls": "Left stick click",
    "rs": "Right stick click",
    "share": "Share / Capture",
}

DPAD_LABELS = {
    "up": "DPad Up",
    "right": "DPad Right",
    "down": "DPad Down",
    "left": "DPad Left",
}

DEFAULT_MAPPING = {
    "version": 1,
    "device": {
        "vendor_id": POWER_A_VID,
        "product_id": POWER_A_PID,
        "name": "PowerA OPS v1 Fortnite / LBJ1579A",
    },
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
    "buttons": {},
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


def drain(device, seconds=0.2):
    end = time.time() + seconds
    last = None
    while time.time() < end:
        data = device.read(128)
        if data:
            last = data
        time.sleep(0.002)
    return last


def wait_for_report(device, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        data = device.read(128)
        if data:
            return data
        time.sleep(0.002)
    return None


def collect_reports(device, seconds=3.0):
    end = time.time() + seconds
    last = None
    while time.time() < end:
        data = device.read(128)
        if data:
            last = data
        time.sleep(0.002)
    return last


def diff_reports(base, pressed):
    diffs = []
    for offset, (before, after) in enumerate(zip(base, pressed)):
        if before != after:
            diffs.append(
                {
                    "offset": offset,
                    "released": before,
                    "pressed": after,
                    "xor": before ^ after,
                }
            )
    return diffs


def is_single_bit(value):
    return value != 0 and (value & (value - 1)) == 0


def choose_control_mapping(diffs):
    candidates = [d for d in diffs if d["offset"] >= 9]
    single_bit = [d for d in candidates if is_single_bit(d["xor"])]
    if single_bit:
        chosen = single_bit[0]
        return {
            "kind": "bit",
            "offset": chosen["offset"],
            "mask": chosen["xor"],
            "active_high": bool(chosen["pressed"] & chosen["xor"]),
        }

    if candidates:
        chosen = candidates[0]
        return {
            "kind": "value",
            "offset": chosen["offset"],
            "released": chosen["released"],
            "pressed": chosen["pressed"],
        }

    return None


def capture_control(device, baseline, label):
    print()
    print(f"{label}: release everything, then press Enter.")
    input()
    drain(device)
    print(f"  Press and hold only {label} now.")
    pressed = wait_for_report(device)
    if not pressed:
        print(f"  No report captured for {label}; skipping.")
        return None, baseline

    diffs = diff_reports(baseline, pressed)
    mapping = choose_control_mapping(diffs)
    if not mapping:
        print(f"  Could not identify a button-like change for {label}; skipping.")
        return None, baseline

    diff_text = ", ".join(
        f"{d['offset']}:0x{d['released']:02X}->0x{d['pressed']:02X} xor=0x{d['xor']:02X}"
        for d in diffs
    )
    print(f"  captured {mapping}")
    print(f"  diffs: {diff_text}")

    print(f"  Release {label} now.")
    released = wait_for_report(device, timeout=2.0)
    return mapping, released or baseline


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(Path(__file__).with_name("pc_powera_mapping.json")))
    parser.add_argument("--skip-share", action="store_true")
    args = parser.parse_args()

    path = find_powera_path()
    if not path:
        print("PowerA Bluetooth HID interface not found.")
        return 1

    device = hid.device()
    device.open_path(path)
    device.set_nonblocking(True)

    print("PowerA calibration")
    print("Close the live sender first. Keep the controller connected and awake.")
    print("Release all controls, then press Enter.")
    input()
    drain(device)
    print("Move the left stick slightly, let it return to center, and wait.")
    baseline = collect_reports(device)
    if not baseline:
        print("No neutral report captured. Move a stick slightly and rerun calibration.")
        device.close()
        return 1

    mapping = json.loads(json.dumps(DEFAULT_MAPPING))
    controls = list(PACKET_BUTTON_BITS)
    if args.skip_share:
        controls.remove("share")

    for name in controls:
        spec, baseline = capture_control(device, baseline, BUTTON_LABELS[name])
        if spec:
            spec["packet_bit"] = PACKET_BUTTON_BITS[name]
            mapping["buttons"][name] = spec

    for name, label in DPAD_LABELS.items():
        spec, baseline = capture_control(device, baseline, label)
        if spec:
            mapping["dpad"][name] = spec

    device.close()

    output = Path(args.output)
    output.write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
    print()
    print(f"Saved mapping to {output}")
    print("Use it with:")
    print(f"  python -u pc_powera_hid_sender.py --port COM8 --mapping {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
