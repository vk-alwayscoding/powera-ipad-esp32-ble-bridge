import sys
import time

import hid


VID = 0x20D6
PID = 0x401C


def find_device():
    for info in hid.enumerate(VID, PID):
        if info.get("usage_page") == 0x0001 and info.get("usage") == 0x0005:
            return info
    return None


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "control"
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 8
    info = find_device()
    if not info:
        print("PowerA HID gamepad interface not found.")
        return 1

    device = hid.device()
    device.open_path(info["path"])
    device.set_nonblocking(False)

    print(f"Capture {label}: press/release only {label} for {seconds:.0f}s")
    first = None
    last = None
    changes = []
    end = time.time() + seconds
    while time.time() < end:
        data = device.read(128, timeout_ms=250)
        if not data:
            continue
        if first is None:
            first = data
        if data != last:
            changes.append(data)
            last = data

    device.close()

    if not changes:
        print("No reports captured.")
        return 1

    print("first:", " ".join(f"{b:02X}" for b in first))
    for data in changes[-12:]:
        diffs = []
        for i, (a, b) in enumerate(zip(first, data)):
            if a != b:
                diffs.append(f"{i}:{a:02X}->{b:02X}")
        print("diff", ", ".join(diffs) if diffs else "neutral", "|", " ".join(f"{b:02X}" for b in data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
