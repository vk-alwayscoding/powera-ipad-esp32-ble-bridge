param(
    [string]$PortName = "COM8",
    [int]$BaudRate = 921600
)

Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Gaming.Input.Gamepad, Windows.Gaming.Input, ContentType = WindowsRuntime] | Out-Null

function New-ControllerPacket {
    param(
        [UInt16]$Buttons,
        [byte]$LX,
        [byte]$LY,
        [byte]$RX,
        [byte]$RY,
        [byte]$LT,
        [byte]$RT,
        [byte]$DPad
    )

    $packet = [byte[]](0xAA, ($Buttons -band 0xFF), (($Buttons -shr 8) -band 0xFF), $LX, $LY, $RX, $RY, $LT, $RT, $DPad, 0)
    $checksum = [byte]0
    for ($i = 0; $i -lt 10; $i++) {
        $checksum = $checksum -bxor $packet[$i]
    }
    $packet[10] = $checksum
    return $packet
}

function Convert-Axis {
    param([double]$Value)

    $clamped = [Math]::Max(-1.0, [Math]::Min(1.0, $Value))
    return [byte][Math]::Round(($clamped + 1.0) * 127.5)
}

function Convert-Trigger {
    param([double]$Value)

    $clamped = [Math]::Max(0.0, [Math]::Min(1.0, $Value))
    return [byte][Math]::Round($clamped * 255.0)
}

function Get-DPad {
    param($Buttons)

    $up = ($Buttons -band [Windows.Gaming.Input.GamepadButtons]::DPadUp) -ne 0
    $down = ($Buttons -band [Windows.Gaming.Input.GamepadButtons]::DPadDown) -ne 0
    $left = ($Buttons -band [Windows.Gaming.Input.GamepadButtons]::DPadLeft) -ne 0
    $right = ($Buttons -band [Windows.Gaming.Input.GamepadButtons]::DPadRight) -ne 0

    if ($up -and $right) { return [byte]2 }
    if ($right -and $down) { return [byte]4 }
    if ($down -and $left) { return [byte]6 }
    if ($left -and $up) { return [byte]8 }
    if ($up) { return [byte]1 }
    if ($right) { return [byte]3 }
    if ($down) { return [byte]5 }
    if ($left) { return [byte]7 }
    return [byte]0
}

function Get-ButtonMask {
    param($Buttons)

    [UInt16]$mask = 0
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::A) -ne 0) { $mask = $mask -bor (1 -shl 0) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::B) -ne 0) { $mask = $mask -bor (1 -shl 1) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::X) -ne 0) { $mask = $mask -bor (1 -shl 2) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::Y) -ne 0) { $mask = $mask -bor (1 -shl 3) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::LeftShoulder) -ne 0) { $mask = $mask -bor (1 -shl 4) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::RightShoulder) -ne 0) { $mask = $mask -bor (1 -shl 5) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::View) -ne 0) { $mask = $mask -bor (1 -shl 6) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::Menu) -ne 0) { $mask = $mask -bor (1 -shl 7) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::LeftThumbstick) -ne 0) { $mask = $mask -bor (1 -shl 8) }
    if (($Buttons -band [Windows.Gaming.Input.GamepadButtons]::RightThumbstick) -ne 0) { $mask = $mask -bor (1 -shl 9) }
    return $mask
}

$port = New-Object System.IO.Ports.SerialPort $PortName, $BaudRate, "None", 8, "One"
$port.Open()

Write-Host "PowerA sender running on $PortName at $BaudRate baud. Press Ctrl+C to stop."

try {
    while ($true) {
        $pads = [Windows.Gaming.Input.Gamepad]::Gamepads
        if ($pads.Count -eq 0) {
            $neutral = New-ControllerPacket 0 128 128 128 128 0 0 0
            $port.Write($neutral, 0, 11)
            Start-Sleep -Milliseconds 100
            continue
        }

        $reading = $pads[0].GetCurrentReading()
        $buttons = Get-ButtonMask $reading.Buttons
        $dpad = Get-DPad $reading.Buttons

        $lx = Convert-Axis $reading.LeftThumbstickX
        $ly = Convert-Axis $reading.LeftThumbstickY
        $rx = Convert-Axis $reading.RightThumbstickX
        $ry = Convert-Axis $reading.RightThumbstickY
        $lt = Convert-Trigger $reading.LeftTrigger
        $rt = Convert-Trigger $reading.RightTrigger

        $packet = New-ControllerPacket $buttons $lx $ly $rx $ry $lt $rt $dpad
        $port.Write($packet, 0, 11)
        Start-Sleep -Milliseconds 10
    }
}
finally {
    if ($port.IsOpen) {
        $neutral = New-ControllerPacket 0 128 128 128 128 0 0 0
        $port.Write($neutral, 0, 11)
        $port.Close()
    }
}
