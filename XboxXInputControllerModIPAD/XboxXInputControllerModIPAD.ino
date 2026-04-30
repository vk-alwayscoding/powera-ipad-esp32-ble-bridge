#include <BleConnectionStatus.h>

#include <BleCompositeHID.h>
#include <XboxGamepadDevice.h>

const int ledPin = 5;

const uint8_t PACKET_HEADER = 0xAA;
const uint8_t PACKET_SIZE = 11;
const unsigned long SERIAL_TIMEOUT_MS = 100;

struct ControllerPacket {
    uint16_t buttons;
    uint8_t lx;
    uint8_t ly;
    uint8_t rx;
    uint8_t ry;
    uint8_t lt;
    uint8_t rt;
    uint8_t dpad;
};

XboxGamepadDevice *gamepad;
BleCompositeHID compositeHID("ESP32 SeriesX Controller", "Mystfit", 100);

unsigned long lastValidPacketMs = 0;
bool neutralReportSent = false;

void OnVibrateEvent(XboxGamepadOutputReportData data)
{
    if(data.weakMotorMagnitude > 0 || data.strongMotorMagnitude > 0){
        digitalWrite(ledPin, LOW);
    } else {
        digitalWrite(ledPin, HIGH);
    }
    Serial.println("Vibration event. Weak motor: " + String(data.weakMotorMagnitude) + " Strong motor: " + String(data.strongMotorMagnitude));
}

bool validatePacket(const uint8_t packet[PACKET_SIZE])
{
    if (packet[0] != PACKET_HEADER) {
        return false;
    }

    uint8_t checksum = 0;
    for (uint8_t i = 0; i < PACKET_SIZE - 1; i++) {
        checksum ^= packet[i];
    }

    if (checksum != packet[PACKET_SIZE - 1]) {
        return false;
    }

    return packet[9] <= 8;
}

bool readControllerPacket(ControllerPacket* packet)
{
    uint8_t raw[PACKET_SIZE];

    while (Serial.available() > 0) {
        if (Serial.peek() == PACKET_HEADER) {
            break;
        }
        Serial.read();
    }

    if (Serial.available() < PACKET_SIZE) {
        return false;
    }

    Serial.readBytes(raw, PACKET_SIZE);
    if (!validatePacket(raw)) {
        return false;
    }

    packet->buttons = (uint16_t)raw[1] | ((uint16_t)raw[2] << 8);
    packet->lx = raw[3];
    packet->ly = raw[4];
    packet->rx = raw[5];
    packet->ry = raw[6];
    packet->lt = raw[7];
    packet->rt = raw[8];
    packet->dpad = raw[9];

    return true;
}

int16_t mapAxis(uint8_t value)
{
    if (value == 128) {
        return 0;
    }

    if (value < 128) {
        return (int16_t)((int32_t)XBOX_STICK_MIN + ((int32_t)value * ((int32_t)-1 - (int32_t)XBOX_STICK_MIN) / 127));
    }

    return (int16_t)((int32_t)(value - 128) * (int32_t)XBOX_STICK_MAX / 127);
}

uint16_t mapTrigger(uint8_t value)
{
    uint32_t mapped = (uint32_t)value * ((uint32_t)XBOX_TRIGGER_MAX - (uint32_t)XBOX_TRIGGER_MIN) / 255 + XBOX_TRIGGER_MIN;
    return (uint16_t)mapped;
}

void setButton(uint16_t packetButtons, uint16_t packetBit, uint16_t xboxButton)
{
    if (packetButtons & packetBit) {
        gamepad->press(xboxButton);
    } else {
        gamepad->release(xboxButton);
    }
}

void applyButtons(uint16_t buttonMask)
{
    setButton(buttonMask, 1 << 0, XBOX_BUTTON_A);
    setButton(buttonMask, 1 << 1, XBOX_BUTTON_B);
    setButton(buttonMask, 1 << 2, XBOX_BUTTON_X);
    setButton(buttonMask, 1 << 3, XBOX_BUTTON_Y);
    setButton(buttonMask, 1 << 4, XBOX_BUTTON_LB);
    setButton(buttonMask, 1 << 5, XBOX_BUTTON_RB);
    setButton(buttonMask, 1 << 6, XBOX_BUTTON_SELECT);
    setButton(buttonMask, 1 << 7, XBOX_BUTTON_START);
    setButton(buttonMask, 1 << 8, XBOX_BUTTON_LS);
    setButton(buttonMask, 1 << 9, XBOX_BUTTON_RS);

    if (buttonMask & (1 << 10)) {
        gamepad->pressShare();
    } else {
        gamepad->releaseShare();
    }
}

void applyDPad(uint8_t dpadValue)
{
    switch (dpadValue) {
        case 1:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags::NORTH);
            break;
        case 2:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags((uint8_t)XboxDpadFlags::NORTH | (uint8_t)XboxDpadFlags::EAST));
            break;
        case 3:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags::EAST);
            break;
        case 4:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags((uint8_t)XboxDpadFlags::EAST | (uint8_t)XboxDpadFlags::SOUTH));
            break;
        case 5:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags::SOUTH);
            break;
        case 6:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags((uint8_t)XboxDpadFlags::SOUTH | (uint8_t)XboxDpadFlags::WEST));
            break;
        case 7:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags::WEST);
            break;
        case 8:
            gamepad->pressDPadDirectionFlag(XboxDpadFlags((uint8_t)XboxDpadFlags::WEST | (uint8_t)XboxDpadFlags::NORTH));
            break;
        default:
            gamepad->releaseDPad();
            break;
    }
}

void applyPacketToGamepad(const ControllerPacket* packet)
{
    applyButtons(packet->buttons);
    gamepad->setLeftThumb(mapAxis(packet->lx), mapAxis(packet->ly));
    gamepad->setRightThumb(mapAxis(packet->rx), mapAxis(packet->ry));
    gamepad->setTriggers(mapTrigger(packet->lt), mapTrigger(packet->rt));
    applyDPad(packet->dpad);
}

void sendNeutralReport()
{
    gamepad->resetInputs();
    gamepad->setLeftThumb(1, 1);
    gamepad->setRightThumb(1, 1);
    gamepad->setLeftThumb(0, 0);
    gamepad->setRightThumb(0, 0);
    gamepad->setTriggers(0, 0);
    gamepad->releaseDPad();
    gamepad->releaseShare();
    gamepad->sendGamepadReport();
}

void setup()
{
    Serial.begin(921600);
    pinMode(ledPin, OUTPUT);

    // Uncomment one of the following two config types depending on which controller version you want to use
    // The XBox series X controller only works on linux kernels >= 6.5
    
    XboxOneSControllerDeviceConfiguration* config = new XboxOneSControllerDeviceConfiguration();
    // XboxSeriesXControllerDeviceConfiguration* config = new XboxSeriesXControllerDeviceConfiguration();
    config->setAutoReport(false);

    // The composite HID device pretends to be a valid Xbox controller via vendor and product IDs (VID/PID).
    // Platforms like windows/linux need this in order to pick an XInput driver over the generic BLE GATT HID driver. 
    BLEHostConfiguration hostConfig = config->getIdealHostConfiguration();
    Serial.println("Using VID source: " + String(hostConfig.getVidSource(), HEX));
    Serial.println("Using VID: " + String(hostConfig.getVid(), HEX));
    Serial.println("Using PID: " + String(hostConfig.getPid(), HEX));
    Serial.println("Using GUID version: " + String(hostConfig.getGuidVersion(), HEX));
    Serial.println("Using serial number: " + String(hostConfig.getSerialNumber()));
    
    // Set up gamepad
    gamepad = new XboxGamepadDevice(config);

    // Set up vibration event handler
    FunctionSlot<XboxGamepadOutputReportData> vibrationSlot(OnVibrateEvent);
    gamepad->onVibrate.attach(vibrationSlot);

    // Add all child devices to the top-level composite HID device to manage them
    compositeHID.addDevice(gamepad);

    // Start the composite HID device to broadcast HID reports
    Serial.println("Starting composite HID device...");
    compositeHID.begin(hostConfig);
}

void loop()
{
    if (!compositeHID.isConnected()) {
        neutralReportSent = false;
        return;
    }

    ControllerPacket packet;
    ControllerPacket latestPacket;
    bool hasPacket = false;

    while (readControllerPacket(&packet)) {
        latestPacket = packet;
        hasPacket = true;
    }

    if (hasPacket) {
        lastValidPacketMs = millis();
        neutralReportSent = false;
        applyPacketToGamepad(&latestPacket);
        gamepad->sendGamepadReport();
        return;
    }

    if (!neutralReportSent && millis() - lastValidPacketMs > SERIAL_TIMEOUT_MS) {
        sendNeutralReport();
        neutralReportSent = true;
    }
}
