# Embedded Systems (BM415)

Coursework and term project for **Embedded Systems** at Bilecik Şeyh Edebali University, Department of Computer Engineering (Fall 2026).

Topics include microcontroller programming, peripherals (GPIO, ADC, PWM, timers, external interrupts) and real-time embedded software design.

## Term Project 🚧 *in progress*

**Real-Time Indoor Air Quality Monitoring & Alarm System — STM32F4 Discovery**

An embedded system that continuously measures indoor air quality, displays the current level, and triggers a visual and audible alarm when a configurable threshold is exceeded.

- **Board:** STM32F4 Discovery (STM32F407)
- **Sensing:** MQ-135 gas sensor read through the **ADC**
- **Outputs:** status LEDs and a buzzer alarm driven by **PWM**
- **Input:** user button via **external interrupt (EXTI)** to silence the alarm / change mode
- **Core logic:** timer-driven periodic sampling, moving-average filtering, threshold with hysteresis, and a small state machine
- **Concepts practised:** GPIO · ADC · PWM · Timers · EXTI · state machines

## Structure

| Folder | Contents |
|---|---|
| `project/` | Term project source code |
| `assignments/` | Weekly assignments and lab work |
| `notes/` | Course notes and summaries |

## Status

🚧 In progress — developed and documented throughout the semester.

## Author

**Zehra Menekşe** — Computer Engineering student, Bilecik Şeyh Edebali University
