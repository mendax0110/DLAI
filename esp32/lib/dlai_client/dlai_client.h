#pragma once

#include <Arduino.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include <cstring>
#include <string_view>
#include "config.h"

/// @brief WebSocket client that connects to the DLAI server and sends \namespace dlai
namespace dlai
{
    /// @brief Trigger commands that can be sent to the DLAI server. \enum Command
    enum class Command : uint8_t
    {
        Start,
        Stop,
        Reset
    };

    /**
     * @brief WebSocket client that connects to the DLAI server and sends trigger commands to control the analysis pipeline.
     */
    class Client final
    {
    public:
        Client() = default;

        Client(const Client&) = delete;
        Client& operator=(const Client&) = delete;

        /// @brief Connects to the server. Must be called in `setup()`.
        void begin()
        {
            const auto& rc = dlai::cfg::runtime;
            ws_.begin(rc.server_host, rc.server_port, DLAI_WS_PATH);
            ws_.onEvent([this](WStype_t type, uint8_t* payload, size_t len)
            {
                on_ws_event(type, payload, len);
            });
            ws_.setReconnectInterval(3000);
            ws_.enableHeartbeat(15'000, 3'000, 2);
        }

        /// @brief Drives the WebSocket state machine. Must be called in `loop()`.
        void loop() { ws_.loop(); }

        /// @brief Returns true if connected to the DLAI server.
        [[nodiscard]] bool connected() const { return connected_; }

        /// @brief Returns true if the DLAI pipeline is active (i.e. after sending Start and before Stop).
        [[nodiscard]] bool pipeline_active() const { return pipeline_active_; }

        /// @brief Sends a trigger command that gets broadcast to frontend clients.
        void send_trigger(Command cmd)
        {
            if (!connected_)
            {
                return;
            }
            if (cmd == Command::Start && pipeline_active_)
            {
                return;
            }
            if (cmd == Command::Stop  && !pipeline_active_)
            {
                return;
            }

            const auto cmd_str = command_to_sv(cmd);

            JsonDocument doc;
            doc["action"] = "trigger";
            doc["command"] = cmd_str;

            char buf[128];
            serializeJson(doc, buf);
            ws_.sendTXT(buf);

            Serial.printf("[DLAI] Sent trigger %.*s\n", static_cast<int>(cmd_str.size()), cmd_str.data());

            if (cmd == Command::Start)
            {
                pipeline_active_ = true;
            }
            if (cmd == Command::Stop)
            {
                pipeline_active_ = false;
            }
        }

    private:
        WebSocketsClient ws_;
        bool connected_{false};
        bool pipeline_active_{false};

        /// @brief Converts a Command enum to its corresponding string literal for JSON messages.
        static constexpr std::string_view command_to_sv(Command cmd)
        {
            switch (cmd)
            {
                case Command::Start: return "start";
                case Command::Stop: return "stop";
                case Command::Reset: return "reset";
            }
            return "unknown";
        }

        /// @brief Handles incoming WebSocket events and messages from the DLAI server.
        void on_ws_event(WStype_t type, uint8_t* payload, size_t len)
        {
            switch (type)
            {
                case WStype_CONNECTED:
                {
                    const auto& rc = dlai::cfg::runtime;
                    Serial.printf("[DLAI] Connected to ws://%s:%d%s\n", rc.server_host, rc.server_port, DLAI_WS_PATH);
                    connected_ = true;
                    break;
                }
                case WStype_DISCONNECTED:
                    Serial.println("[DLAI] Disconnected");
                    connected_ = false;
                    pipeline_active_ = false;
                    break;
                case WStype_TEXT:
                    handle_message(reinterpret_cast<const char*>(payload), len);
                    break;
                default:
                    break;
            }
        }

        /// @brief Parses incoming JSON messages from the DLAI server and updates client state accordingly.
        void handle_message(const char* payload, size_t len)
        {
            JsonDocument doc;
            if (deserializeJson(doc, payload, len)) return;

            const std::string_view type = doc["type"] | "";

            if (type == "status")
            {
                const std::string_view data = doc["data"] | "";
                Serial.printf("[DLAI] Status: %.*s\n", static_cast<int>(data.size()), data.data());

                if (data == "stopped")
                {
                    pipeline_active_ = false;
                }
                else if (data == "started")
                {
                    pipeline_active_ = true;
                }
            }
            else if (type == "metrics")
            {
                const int reps = doc["data"]["reps"] | 0;
                Serial.printf("[DLAI] Reps: %d\n", reps);
            }
        }
    };
}  // namespace dlai
