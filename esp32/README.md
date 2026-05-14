# DLAI ESP32 Trigger

ESP32-WROOM-32 firmware that uses an HC-SR04 ultrasonic sensor to automatically trigger the DLAI analysis pipeline based on proximity, with BLE phone connectivity for manual control and status monitoring.

## How It Works

```
[HC-SR04] --distance--> [ESP32-WROOM-32] --WiFi/WebSocket--> [DLAI Server]
                              |
                              +--BLE--> [Phone App]
```

1. **Ultrasonic sensor** continuously measures distance
2. When a user steps within range (`< 100cm` default), the ESP32 sends a WebSocket `start` command to the DLAI server
3. The analysis pipeline runs (pose estimation, rep counting, form feedback)
4. When the user leaves range (`> 150cm` with 2s cooldown), it sends `stop`
5. Your **phone** connects via BLE to see live distance and send manual start/stop/reset commands

## Hardware Wiring

| HC-SR04 Pin | ESP32 Pin |
|-------------|-----------|
| VCC         | 5V        |
| TRIG        | GPIO 5    |
| ECHO        | GPIO 18   |
| GND         | GND       |

## Prerequisites

- [PlatformIO](https://platformio.org/) (VS Code extension or CLI)
- ESP32-WROOM-32 dev board
- HC-SR04 ultrasonic sensor

## Configuration

Edit [`include/config.h`](include/config.h):

```cpp
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASS "YOUR_WIFI_PASSWORD"
#define DLAI_SERVER_HOST "192.168.1.100"  // IP of machine running DLAI
#define DLAI_SERVER_PORT 8000

#define TRIGGER_DISTANCE_CM 100   // Start when closer than this
#define RELEASE_DISTANCE_CM 150   // Stop when farther than this
```

## Build & Flash

```bash
cd esp32

# Build
pio run
```

### Linux (PIO CLI)

```bash
# List serial devices (find your ESP32 port, e.g. /dev/ttyUSB0)
pio device list

# Upload to ESP32
pio run -t upload --upload-port /dev/ttyUSB0

# Monitor serial output
pio device monitor -p /dev/ttyUSB0 -b 115200
```

### Windows (PIO CLI + existing Python-module commands)

```bash
# Upload to ESP32 (PIO CLI)
pio run -t upload --upload-port COM6

# Upload to ESP32 (existing command)
python -m platformio run --target upload

# Monitor serial output (PIO CLI)
pio device monitor -p COM6 -b 115200

# Monitor serial output (existing command)
python -m platformio device monitor --port COM6 --baud 115200
```

## BLE Interface

The ESP32 advertises as **"DLAI-Trigger"** with:

| Characteristic | UUID | Properties | Description |
|---------------|------|-----------|-------------|
| Distance | `beb5483e-...-26a8` | READ, NOTIFY | Current distance in cm (string) |
| Command  | `beb5483e-...-26a9` | WRITE | Send `start`, `stop`, or `reset` |

You can use any BLE scanner app (e.g., nRF Connect) to interact, or build a custom companion app.

## Project Structure

```
esp32/
├── platformio.ini          # PlatformIO config
├── include/
│   └── config.h            # WiFi, pins, thresholds
├── lib/
│   ├── hcsr04/
│   │   └── hcsr04.h       # Ultrasonic sensor driver
│   └── dlai_client/
│       └── dlai_client.h   # WebSocket client for DLAI server
└── src/
    └── main.cpp            # Main firmware (state machine + BLE)
```
