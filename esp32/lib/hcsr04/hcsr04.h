#pragma once

#include <Arduino.h>
#include <optional>
#include <cstdint>
#include "config.h"

/// @brief Driver for the HC-SR04 ultrasonic distance sensor. \namespace dlai
namespace dlai
{
    /**
     * @brief HC-SR04 ultrasonic distance sensor driver.
     * Returns `std::nullopt` when no echo is received.
     */
    class HCSR04 final
    {
    public:
        /**
         * @brief Construct a new HCSR04 object.
         * @param trig_pin GPIO pin for the trigger signal.
         * @param echo_pin GPIO pin for the echo signal.
         */
        explicit HCSR04(uint8_t trig_pin = cfg::kTrigPin,
                        uint8_t echo_pin = cfg::kEchoPin)
            : trig_pin_{trig_pin}
            , echo_pin_{echo_pin}
        {
        }

        HCSR04(const HCSR04&) = delete;
        HCSR04& operator=(const HCSR04&) = delete;

        /// @brief Initializes the sensor pins. Must be called in `setup()`.
        void begin()
        {
            pinMode(trig_pin_, OUTPUT);
            pinMode(echo_pin_, INPUT);
            digitalWrite(trig_pin_, LOW);
        }

        /// @brief Measures distance in centimeters, or `std::nullopt` on timeout.
        [[nodiscard]] std::optional<float> read_distance_cm()
        {
            digitalWrite(trig_pin_, LOW);
            delayMicroseconds(2);
            digitalWrite(trig_pin_, HIGH);
            delayMicroseconds(10);
            digitalWrite(trig_pin_, LOW);

            const auto duration = pulseIn(echo_pin_, HIGH, 30'000UL);
            if (duration == 0)
            {
                return std::nullopt;
            }

            // v_sound = 343 m/s = 0.0343 cm/us; round-trip / 2
            constexpr float kCmPerUs = 0.0343f / 2.0f;
            last_distance_ = static_cast<float>(duration) * kCmPerUs;
            return last_distance_;
        }

        /// @brief Returns the last measured distance, or 0.0f if no measurement taken yet.
        [[nodiscard]] float last_distance() const { return last_distance_; }

    private:
        uint8_t trig_pin_;
        uint8_t echo_pin_;
        float last_distance_{0.0f};
    };

}  // namespace dlai
