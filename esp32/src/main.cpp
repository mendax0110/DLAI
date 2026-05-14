#include <Arduino.h>
#include <WiFi.h>
#include <Preferences.h>
#include <NimBLEDevice.h>
#include <optional>
#include <string>
#include "config.h"
#include "hcsr04.h"
#include "dlai_client.h"

static dlai::HCSR04  sensor;
static dlai::Client  client;
static NimBLECharacteristic* dist_char = nullptr;
static NimBLECharacteristic* cmd_char = nullptr;
static bool ble_connected = false;

/// @brief Represents the current trigger state machine state. \enum TriggerState
enum class TriggerState : uint8_t
{
    Idle,
    Active,
    Cooldown
};

static TriggerState trigger_state = TriggerState::Idle;
static uint32_t last_sensor_read = 0;
static uint32_t last_sensor_log = 0;
static uint32_t cooldown_start = 0;
static int debounce_in = 0;
static int debounce_out = 0;

/// @brief Returns a string label for the given trigger state, used in logging.
static constexpr const char* state_label(TriggerState s)
{
    switch (s)
    {
        case TriggerState::Idle: return "IDLE";
        case TriggerState::Active: return "ACTIVE";
        case TriggerState::Cooldown: return "COOLDOWN";
    }
    return "UNKNOWN";
}

/**
 * @brief Callback class for BLE server connection events. Updates global `ble_connected` state and restarts advertising on disconnect.
 */
class ServerCallbacks final : public NimBLEServerCallbacks
{
    /// @brief Called when a BLE central device connects. Sets `ble_connected` to true and logs the event.
    void onConnect(NimBLEServer*) override
    {
        ble_connected = true;
        Serial.println("[BLE] Phone connected");
    }

    /// @brief Called when a BLE central device disconnects. Sets `ble_connected` to false, logs the event, and restarts advertising.
    void onDisconnect(NimBLEServer*) override
    {
        ble_connected = false;
        Serial.println("[BLE] Phone disconnected");
        NimBLEDevice::startAdvertising();
    }
};

/**
 * @brief Callback class for BLE characteristic write events. Forwards commands to the DLAI server.
 */
class CommandCallbacks final : public NimBLECharacteristicCallbacks
{
    /// @brief Called when a BLE central device writes to the command characteristic. Parses the command and sends the corresponding trigger to the DLAI server.
    void onWrite(NimBLECharacteristic* ch) override
    {
        const std::string val = ch->getValue();
        Serial.printf("[BLE] Command received: %s\n", val.c_str());

        if (val == "start")
        {
            client.send_trigger(dlai::Command::Start);
            trigger_state = TriggerState::Active;
        }
        else if (val == "stop")
        {
            client.send_trigger(dlai::Command::Stop);
            trigger_state = TriggerState::Idle;
        }
        else if (val == "reset")
        {
            client.send_trigger(dlai::Command::Reset);
        }
    }
};

/// @brief Initializes the WiFi connection using NVS credentials. Retries for up to 20 seconds before giving up.
static void setup_wifi()
{
    const auto& rc = dlai::cfg::runtime;
    Serial.printf("[WiFi] Connecting to %s", rc.wifi_ssid);
    WiFi.mode(WIFI_STA);
    WiFi.begin(rc.wifi_ssid, rc.wifi_pass);

    for (int attempts = 0; WiFi.status() != WL_CONNECTED && attempts < 40; ++attempts)
    {
        delay(500);
        Serial.print(".");
    }

    if (WiFi.status() == WL_CONNECTED)
    {
        Serial.printf("\n[WiFi] Connected! IP: %s\n", WiFi.localIP().toString().c_str());
    }
    else
    {
        Serial.println("\n[WiFi] Connection failed!");
    }
}

/// @brief Initializes the BLE server, services, and characteristics. Sets up callbacks for connection and command events.
static void setup_ble()
{
    NimBLEDevice::init(BLE_DEVICE_NAME);
    NimBLEDevice::setPower(ESP_PWR_LVL_P9);

    static ServerCallbacks  server_cbs;
    static CommandCallbacks cmd_cbs;

    auto* server  = NimBLEDevice::createServer();
    server->setCallbacks(&server_cbs);

    auto* service = server->createService(BLE_SERVICE_UUID);

    dist_char = service->createCharacteristic(BLE_CHAR_DISTANCE_UUID, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY);

    cmd_char = service->createCharacteristic(BLE_CHAR_COMMAND_UUID, NIMBLE_PROPERTY::WRITE);
    cmd_char->setCallbacks(&cmd_cbs);

    service->start();

    auto* advertising = NimBLEDevice::getAdvertising();
    advertising->addServiceUUID(BLE_SERVICE_UUID);
    advertising->setScanResponse(true);
    advertising->start();

    Serial.println("[BLE] Advertising as " BLE_DEVICE_NAME);
}

/// @brief Main setup function. Initializes serial communication, sensor, WiFi, BLE, and logs configuration.
void setup()
{
    Serial.begin(115200);
    delay(1000);
    Serial.println("\n=== DLAI ESP32 Trigger ===");

    dlai::cfg::runtime = dlai::cfg::load_from_nvs();
    Serial.printf("[NVS] SSID: %s | Server: %s:%d\n",
                  dlai::cfg::runtime.wifi_ssid,
                  dlai::cfg::runtime.server_host,
                  dlai::cfg::runtime.server_port);

    sensor.begin();
    setup_wifi();
    setup_ble();
    client.begin();

    Serial.printf("[Config] Trigger: <%.0fcm | Release: >%.0fcm\n", dlai::cfg::kTriggerDistanceCm, dlai::cfg::kReleaseDistanceCm);
    Serial.println("[Ready] Monitoring distance...");
}

/// @brief Main loop function. Reads distance from the sensor at regular intervals, updates BLE characteristic, and manages trigger state machine with debouncing and cooldown logic.
void loop()
{
    client.loop();

    const auto now = static_cast<uint32_t>(millis());
    if (now - last_sensor_read < dlai::cfg::kSensorReadIntervalMs)
    {
        return;
    }

    last_sensor_read = now;
    const auto distance = sensor.read_distance_cm();

    if (now - last_sensor_log >= dlai::cfg::kSensorLogIntervalMs)
    {
        if (distance)
        {
            Serial.printf("[Sensor] %.1f cm | State: %s\n", *distance, state_label(trigger_state));
        }
        else
        {
            Serial.printf("[Sensor] No echo | State: %s\n", state_label(trigger_state));
        }
        last_sensor_log = now;
    }

    if (ble_connected && dist_char)
    {
        char buf[16];
        snprintf(buf, sizeof(buf), "%.1f", distance.value_or(-1.0f));
        dist_char->setValue(reinterpret_cast<uint8_t*>(buf), static_cast<size_t>(strlen(buf)));
        dist_char->notify();
    }

    if (!distance)
    {
        if (trigger_state == TriggerState::Active)
        {
            ++debounce_out;
            debounce_in = 0;
            if (debounce_out >= dlai::cfg::kDebounceCount)
            {
                Serial.println("[Trigger] No echo — Entering cooldown");
                cooldown_start = now;
                trigger_state = TriggerState::Cooldown;
                debounce_out = 0;
            }
        }
        else if (trigger_state == TriggerState::Cooldown)
        {
            if (now - cooldown_start > dlai::cfg::kCooldownMs)
            {
                Serial.println("[Trigger] Cooldown expired — Stopping pipeline");
                client.send_trigger(dlai::Command::Stop);
                trigger_state = TriggerState::Idle;
            }
        }
        return;
    }

    const float d = *distance;

    switch (trigger_state)
    {
        case TriggerState::Idle:
            if (d > 0.0f && d < dlai::cfg::kTriggerDistanceCm)
            {
                ++debounce_in;
                debounce_out = 0;
                if (debounce_in >= dlai::cfg::kDebounceCount)
                {
                    Serial.printf("[Trigger] Object at %.1fcm — Starting pipeline\n", d);
                    client.send_trigger(dlai::Command::Start);
                    trigger_state = TriggerState::Active;
                    debounce_in = 0;
                }
            }
            else
            {
                debounce_in = 0;
            }
            break;
        case TriggerState::Active:
            if (d > dlai::cfg::kReleaseDistanceCm)
            {
                ++debounce_out;
                debounce_in = 0;
                if (debounce_out >= dlai::cfg::kDebounceCount)
                {
                    Serial.printf("[Trigger] Object at %.1fcm — Entering cooldown\n", d);
                    cooldown_start = now;
                    trigger_state = TriggerState::Cooldown;
                    debounce_out = 0;
                }
            }
            else
            {
                debounce_out = 0;
            }
            break;
        case TriggerState::Cooldown:
            if (d > 0.0f && d < dlai::cfg::kTriggerDistanceCm)
            {
                Serial.println("[Trigger] User returned — staying active");
                trigger_state = TriggerState::Active;
            }
            else if (now - cooldown_start > dlai::cfg::kCooldownMs)
            {
                Serial.println("[Trigger] Cooldown expired — Stopping pipeline");
                client.send_trigger(dlai::Command::Stop);
                trigger_state = TriggerState::Idle;
            }
            break;
    }
}
