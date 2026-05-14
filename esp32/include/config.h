#pragma once

#include <Arduino.h>
#include <Preferences.h>
#include <cstdint>
#include <cstring>

#ifndef WIFI_SSID
#define WIFI_SSID "your-ssid"
#endif

#ifndef WIFI_PASS
#define WIFI_PASS "your-password"
#endif

#ifndef DLAI_SERVER_HOST
#define DLAI_SERVER_HOST "192.168.1.100"
#endif

#ifndef DLAI_SERVER_PORT
#define DLAI_SERVER_PORT 8000
#endif

#define DLAI_WS_PATH "/ws"

// BLE identifiers
#define BLE_DEVICE_NAME "DLAI-Trigger"
#define BLE_SERVICE_UUID "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
#define BLE_CHAR_DISTANCE_UUID "beb5483e-36e1-4688-b7f5-ea07361b26a8"
#define BLE_CHAR_COMMAND_UUID "beb5483e-36e1-4688-b7f5-ea07361b26a9"

namespace dlai::cfg
{
    // HC-SR04 ultrasonic sensor pins
    inline constexpr uint8_t kTrigPin = 5;
    inline constexpr uint8_t kEchoPin = 18;

    // Trigger thresholds (centimeters)
    inline constexpr float kTriggerDistanceCm = 100.0f;
    inline constexpr float kReleaseDistanceCm = 150.0f;

    // Timing
    inline constexpr uint32_t kSensorReadIntervalMs = 100;
    inline constexpr uint32_t kSensorLogIntervalMs = 2000;
    inline constexpr uint32_t kCooldownMs = 2000;
    inline constexpr int kDebounceCount = 3;

    /// @brief Runtime configuration loaded from NVS, with compile-time fallbacks. \struct RuntimeConfig
    struct RuntimeConfig
    {
        char wifi_ssid[64];
        char wifi_pass[64];
        char server_host[64];
        uint16_t server_port;
    };

    /// @brief Loads configuration from NVS ("dlai" namespace). Falls back to compile-time defaults.
    inline RuntimeConfig load_from_nvs()
    {
        RuntimeConfig rc{};
        Preferences prefs;
        prefs.begin("dlai", true);  // read-only

        String ssid = prefs.getString("wifi_ssid", WIFI_SSID);
        String pass = prefs.getString("wifi_pass", WIFI_PASS);
        String host = prefs.getString("srv_host",  DLAI_SERVER_HOST);
        rc.server_port = prefs.getUShort("srv_port", DLAI_SERVER_PORT);

        prefs.end();

        strncpy(rc.wifi_ssid, ssid.c_str(), sizeof(rc.wifi_ssid) - 1);
        strncpy(rc.wifi_pass, pass.c_str(), sizeof(rc.wifi_pass) - 1);
        strncpy(rc.server_host, host.c_str(), sizeof(rc.server_host) - 1);

        return rc;
    }

    /// @brief Global runtime config instance, populated in setup().
    inline RuntimeConfig runtime{};
}  // namespace dlai::cfg
