import ctypes


class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [
        ("wButtons", ctypes.c_ushort),
        ("bLeftTrigger", ctypes.c_ubyte),
        ("bRightTrigger", ctypes.c_ubyte),
        ("sThumbLX", ctypes.c_short),
        ("sThumbLY", ctypes.c_short),
        ("sThumbRX", ctypes.c_short),
        ("sThumbRY", ctypes.c_short),
    ]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [
        ("dwPacketNumber", ctypes.c_uint),
        ("Gamepad", XINPUT_GAMEPAD),
    ]


def main():
    xinput = ctypes.windll.xinput1_4
    for index in range(4):
        state = XINPUT_STATE()
        result = xinput.XInputGetState(index, ctypes.byref(state))
        if result == 0:
            gp = state.Gamepad
            print(
                f"controller {index}: buttons=0x{gp.wButtons:04X} "
                f"lt={gp.bLeftTrigger} rt={gp.bRightTrigger} "
                f"lx={gp.sThumbLX} ly={gp.sThumbLY} rx={gp.sThumbRX} ry={gp.sThumbRY}"
            )
        else:
            print(f"controller {index}: not connected, result={result}")


if __name__ == "__main__":
    main()
