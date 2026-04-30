import hid


def main():
    for device in hid.enumerate():
        vendor_id = device.get("vendor_id", 0)
        product_id = device.get("product_id", 0)
        product = device.get("product_string")
        manufacturer = device.get("manufacturer_string")
        usage_page = device.get("usage_page")
        usage = device.get("usage")
        path = device.get("path")
        print(
            f"vid=0x{vendor_id:04X} pid=0x{product_id:04X} "
            f"usage_page=0x{usage_page:04X} usage=0x{usage:04X} "
            f"manufacturer={manufacturer!r} product={product!r} path={path!r}"
        )


if __name__ == "__main__":
    main()
