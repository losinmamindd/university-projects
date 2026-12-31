# STM32F4 Obstacle-Avoiding Autonomous Robot

**BM415 Embedded Systems — Term Project**
Bilecik Şeyh Edebali University, Computer Engineering

An autonomous robot that detects obstacles with an ultrasonic sensor, scans
left/right with a servo, and decides on its own which way to go. Written in
bare-metal style on an STM32F4 Discovery board.

> Core loop: **SENSE → DECIDE → ACT**, repeated forever.

---

## How it works

1. **Sense** — HC-SR04 ultrasonic sensor measures the distance ahead
   (via TIM2 *input capture*; distance = echo time µs ÷ 58).
2. **Decide** — if the path is clear, keep going; if an obstacle is within
   `ENGEL_CM` (25 cm), stop and scan: the servo turns the sensor left and
   right, measures both sides, and the robot turns toward the more open side.
   If both sides are blocked, it turns ~180°.
3. **Act** — two DC motors driven through an L298N H-bridge (forward / reverse
   / spin in place), with a state machine (WAIT → FORWARD → SCAN → TURN →
   REVERSE) shown on the on-board LEDs.

A USER button (EXTI0) starts/stops the robot, and all measurements are streamed
to a PC as CSV over UART (USART2 → CP2102 USB-TTL) for logging/analysis.

## Hardware

| Part | Role |
|------|------|
| STM32F4 Discovery (STM32F407VG) | Brain — microcontroller |
| HC-SR04 ultrasonic sensor | Eyes — distance measurement |
| SG92R / SG90 servo | Neck — rotates the sensor to scan |
| L298N dual H-bridge + 2 DC motors | Wheels — motion |
| 2× 18650 Li-ion (≈7.4 V) | Motor power (L298N +12 V) |
| USB power bank | Board power (kept separate from motors) |
| CP2102 USB-TTL | UART link to PC (CSV logging) |

> Motor power (lithium) and board power (power bank) are **separate** so motor
> current spikes don't reset the MCU. Common ground is required.

## Techniques beyond the standard course material

- **TIM2 input capture** for precise echo timing (instead of blocking delays)
- **TIM3 PWM** for servo angle control (1–2 ms pulse = 0–180°, 50 Hz)
- **TIM1 PWM + L298N H-bridge** for motor direction and speed
- **State machine** driving the behavior and status LEDs
- **EXTI0** external interrupt for the start/stop button (with debounce)
- **USART2 CSV logging** to the PC

## Pin map

| Pin | Connection |
|-----|-----------|
| PB0 | HC-SR04 TRIG |
| PA15 | HC-SR04 ECHO (TIM2_CH1, input capture) |
| PE9 / PE11 | L298N ENA / ENB (TIM1 PWM — speed) |
| PE7, PE8 / PE10, PE12 | L298N IN1-IN4 (motor direction) |
| PC6 | Servo signal (TIM3_CH1 PWM) |
| PA2 / PA3 | USART2 TX / RX → CP2102 |
| PA0 | USER button (EXTI0, start/stop) |
| PD12–PD15 | Status LEDs (green/orange/red/blue) |

## Files

| File | What |
|------|------|
| `robot.c` | Full source (mikroC PRO for ARM) |
| `robot.hex` | Compiled firmware |
| `docs/BM415_Robot_Raporu.pdf` | Project report (official BŞEÜ template) |

## Build & run

- Compiler: **mikroC PRO for ARM**, MCU clock **168 MHz**
- Compile `robot.c`, flash `robot.hex` to the STM32F4 Discovery
- Power the board from the power bank, the L298N from the 2× 18650 pack
  (common ground), then press the blue USER button to start

Test modes are included in the source (`MOD_TEST_MOTOR`, `MOD_TEST_MESAFE`,
`MOD_TEST_SERVO`) — uncomment one `#define` to bring the robot up part by part.

## Status

Compiled with mikroC PRO for ARM and tested on the STM32F4 board — the robot
drives, detects obstacles, scans and turns.

## Author

Zehra MENEKŞE — Computer Engineering, Bilecik Şeyh Edebali University
