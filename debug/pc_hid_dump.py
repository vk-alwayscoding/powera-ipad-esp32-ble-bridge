import sys
import time

import hid


VID = 0x20D6
PID = 0x401C


def main():
    devices = list(hid.enumerate(VID, PID))
    if not devices:
        print("PowerA HID interfaces not found.")
        return 1

    for index, device_info in enumerate(devices):
        print(
            f"interface {index}: usage_page=0x{device_info.get('usage_page', 0):04X} "
            f"usage=0x{device_info.get('usage', 0):04X} product={device_info.get('product_string')!r}"
        )
        device = hid.device()
        try:
            device.open_path(device_info["path"])
            device.set_nonblocking(False)
            print("  reading for 5 seconds...")

            last = None
            end = time.time() + 5
            while time.time() < end:
                data = device.read(128, timeout_ms=250)
                if data and data != last:
                    last = data
                    print("  " + " ".join(f"{byte:02X}" for byte in data))
                time.sleep(0.005)
        except OSError as exc:
            print(f"  open/read failed: {exc}")
        finally:
            try:
                device.close()
            except OSError:
                pass

    return 0


if __name__ == "__main__":
    sys.exit(main())
