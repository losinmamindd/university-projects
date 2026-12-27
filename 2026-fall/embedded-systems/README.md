# Embedded Systems (BM415)

Coursework and term project for **Embedded Systems** at Bilecik Şeyh Edebali University, Department of Computer Engineering (Fall 2026).

Topics include microcontroller programming, peripherals (GPIO, ADC, PWM, timers, external interrupts) and real-time embedded software design.

## Term Project ✅

**STM32F4 Obstacle-Avoiding Autonomous Robot**

An autonomous robot that detects obstacles with an ultrasonic sensor, scans
left/right with a servo, and decides on its own which way to go.
Core loop: **SENSE → DECIDE → ACT**.

- **Board:** STM32F4 Discovery (STM32F407VG), mikroC PRO for ARM
- **Sensing:** HC-SR04 ultrasonic sensor via **TIM2 input capture**
- **Scanning:** SG92R servo via **TIM3 PWM** (50 Hz)
- **Motion:** 2 DC motors via **L298N H-bridge** + **TIM1 PWM**
- **Control:** state machine (WAIT → FORWARD → SCAN → TURN → REVERSE), status LEDs
- **Input:** start/stop button via **EXTI0** external interrupt
- **Logging:** measurements streamed to PC as CSV over **USART2** (CP2102 USB-TTL)
- **Power:** 2× 18650 Li-ion for the motors, USB power bank for the board (separate supplies, common ground)

➡️ Code, firmware and report: [`project/`](project/)

## Structure

| Folder | Contents |
|---|---|
| `project/` | Term project — source (`robot.c`), firmware (`robot.hex`), report |
| `assignments/` | Weekly assignments and lab work |
| `notes/` | Course notes and summaries |

## Status

✅ Completed — compiled with mikroC PRO for ARM and tested on the STM32F4 board
(the robot drives, detects obstacles, scans and turns).

## Author

**losinmamindd** — Computer Engineering student, Bilecik Şeyh Edebali University
