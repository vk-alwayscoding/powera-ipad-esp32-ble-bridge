import sys
import time

import hid


POWER_A_VID = 0x20D6
POWER_A_PID = 0x401C


def find_powera_path():
    for info in hid.enumerate(POWER_A_VID, POWER_A_PID):
        if info.get("usage_page") == 0x0001 and info.get("usage") == 0x0005:
            return info["path"]
    return None


def byte_diffs(a, b):
    diffs = []
    for i, (old, new) in enumerate(zip(a, b)):
        if old != new:
            diffs.append(f"{i}:0x{old:02X}->0x{new:02X} xor=0x{old ^ new:02X}")
    return diffs


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "button"
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0

    path = find_powera_path()
    if not path:
        print("PowerA HID interface not found.")
        return 1

    device = hid.device()
    device.open_path(path)
    device.set_nonblocking(False)

    print(f"Leave controller neutral for 1 second, then tap/hold only {label} for {seconds:.0f}s.")
    baseline = None
    deadline = time.time() + 1.0
    while time.time() < deadline:
        data = device.read(128, timeout_ms=250)
        if data:
            baseline = data

    if baseline is None:
        print("No baseline report captured. Move a stick slightly, rerun, then keep it neutral.")
        device.close()
        return 1

    print("baseline:", " ".join(f"{b:02X}" for b in baseline))
    seen = set()
    end = time.time() + seconds
    while time.time() < end:
        data = device.read(128, timeout_ms=250)
        if not data:
            continue
        key = bytes(data)
        if key in seen:
            continue
        seen.add(key)
        diffs = byte_diffs(baseline, data)
        if diffs:
            print("diff:", ", ".join(diffs))
            print("raw: ", " ".join(f"{b:02X}" for b in data))

    device.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
