# ASIS 1 — Adaptive Smart Intelligence System & Automotive ECU Platform

<div align="center">

**Production-Grade Voice-First AI Co-Pilot, Connected Vehicle Automation & Electronic Engine Management Architecture**

[![Backend](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.11%2B-009688?style=for-the-badge)](./backend)
[![Frontend](https://img.shields.io/badge/Head%20Unit%20UI-Flutter%20%7C%20Riverpod-02569B?style=for-the-badge)](./asis_app)
[![LLM Engine](https://img.shields.io/badge/AI%20Engine-Gemini%20LLM%20%2B%20Voice--Core-4285F4?style=for-the-badge)](./backend/app/services/gemini_provider.py)
[![Hardware](https://img.shields.io/badge/Automotive-64--Pin%20ECU%20%7C%20CAN%20Bus-D32F2F?style=for-the-badge)](./ECU1.pdf)
[![Security](https://img.shields.io/badge/Open%20Source-Zero%20Hardcoded%20Secrets-2E7D32?style=for-the-badge)](./.env.example)

</div>

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [System Architecture](#2-system-architecture)
3. [Automotive ECU Hardware & Wiring Diagram](#3-automotive-ecu-hardware--wiring-diagram)
4. [64-Pin Engine ECU (ECM) Pinout Specification](#4-64-pin-engine-ecu-ecm-pinout-specification)
5. [Sensor, Actuator, Relay & CAN Bus Connector Definitions](#5-sensor-actuator-relay--can-bus-connector-definitions)
6. [Signal Waveform Diagnostics Reference](#6-signal-waveform-diagnostics-reference)
7. [Electronic Engine Management Engineering Reference (`ECU1.pdf`)](#7-electronic-engine-management-engineering-reference-ecu1pdf)
8. [ASIS 1 Software Stack & API Endpoints](#8-asis-1-software-stack--api-endpoints)
9. [Installation, Configuration & Running](#9-installation-configuration--running)
10. [Security & Open-Source Hygiene](#10-security--open-source-hygiene)

---

## 1. Executive Summary

**ASIS 1 (Adaptive Smart Intelligence System)** bridges **in-vehicle voice intelligence** with **automotive Engine Control Unit (ECU) hardware telemetry and head-unit automation**.

It combines:
- **Deterministic + LLM Hybrid AI Orchestration**: Google Gemini LLM (`gemini-3.5-flash-lite` with multi-model failover) paired with a deterministic `<1ms` local **Voice-Core Engine** for offline/safety-critical driving commands.
- **Priority-Driven Autonomous Task Queue**: Interrupt-capable execution scheduling (`P1 CRITICAL` emergency & incoming calls, `P2 HIGH` volume & urgent messages, `P3 NORMAL` media & navigation, `P4 LOW` background sync).
- **MCP (Model Context Protocol) & System Bridges**: Spotify playback, hands-free telephony, WhatsApp/SMS/Email readouts, Windows desktop automation, and bilingual **Indic-TTS** (`hi-IN-SwaraNeural` / `en-IN-NeerjaNeural`) with a dedicated **Voice Tuning Studio**.
- **Automotive ECU & CAN Bus Architecture**: Complete hardware specification for a **64-pin Engine Control Module (ECM)** with CAN-H/CAN-L to UART/USB head-unit bridging, ISO 9141 K-Line diagnostics, closed-loop Lambda ($\lambda$) fuel control, and Electronic Spark Advance (ESA).

---

## 2. System Architecture

```mermaid
flowchart TB
    subgraph VehicleHardware["Automotive ECU & Vehicle Bus Layer"]
        Sensors["Engine Sensors\n(TPS, MAP, ECT, IAT, CKP, CMP, O2S1/2, KS)"] --> ECU["64-Pin Engine ECU (ECM)\nConnector A (1-32) | Connector B (33-64)"]
        ECU --> Actuators["Engine Actuators\n(INJ1-4, IGN1-4, FP Relay, VVT, EGR, EVAP, FAN)"]
        ECU <-->|"CAN-H / CAN-L"| USB_CAN["USB-to-CAN Interface\n(Laptop Flashing & Debug)"]
        ECU <-->|"CAN-H (Yellow) / CAN-L (Green)"| CANDecoder["CANBUS Decoder\n(CAN to UART/USB)"]
    end

    subgraph HeadUnit["ASIS 1 Client & Android Car Stereo"]
        CANDecoder -->|"UART / USB Telemetry"| FlutterApp["ASIS 1 Flutter App\n(Android Head Unit / Web / Desktop)"]
        FlutterApp <-->|"Voice & Text + Pitch/Rate Studio"| FastAPI["ASIS 1 Core Backend\n(FastAPI + SQLite/MySQL Async)"]
    end

    subgraph Intelligence["AI, Scheduling & MCP Execution Layer"]
        FastAPI --> Gemini["Gemini LLM Provider\n(Failover Chain + JSON Planner)"]
        FastAPI --> VoiceCore["Voice-Core Deterministic Engine\n(P1 Safety / Offline Resilience)"]
        Gemini --> TaskQueue["Priority Task Queue (P1-P4)\nPREEMPT_CURRENT | ENQUEUE_PRIORITY"]
        TaskQueue --> MCP["MCP & Native Bridges\n(Spotify, Telephony, WhatsApp/SMS/Email, Desktop, Indic-TTS)"]
    end
```

---

## 3. Automotive ECU Hardware & Wiring Diagram

The hardware topology below defines the end-to-end physical interconnection between the **64-pin Engine ECU (ECM)**, **12V power & main relay distribution**, **engine sensors**, **fuel injectors & ignition coils**, **USB-to-CAN flashing interface**, and the **CANBUS Decoder -> Android Car Stereo (Head Unit)** running ASIS 1.

![Automotive ECU Wiring and Signal Diagram](./Automotive%20ECU%20Wiring%20and%20Signal%20Diagram.png)

> **Hardware Reference Document:** Full theoretical circuit derivations, control flowcharts, ADC Lambda conditioning hardware schematics, and OBD fault algorithms are documented in [`ECU1.pdf`](./ECU1.pdf).

---

## 4. 64-Pin Engine ECU (ECM) Pinout Specification

The Engine ECU uses a dual-bay 64-pin sealed automotive header split into **Connector A (Pins 1–32)** for power, communication buses, and analog/inductive sensor inputs, and **Connector B (Pins 33–64)** for high-current solenoid/coil drivers, relays, exhaust feedback, and vehicle status I/O.

### 4.1 ECU Connector A — Power, Bus & Sensor Inputs (Pins 1–32)

| Pin No. | Signal Name | Category | Electrical Role & Functional Description |
| :---: | :--- | :--- | :--- |
| **1** | `+B (Battery)` | Power | Main 12V power supply fed via Main Fuse (10A) and Main Relay |
| **2** | `IG (Ignition)` | Power | Switched Ignition 12V input (`ON` / `CRANK` key state sense) |
| **3** | `E1` | Ground | Clean analog Sensor Ground reference return (`TPS`, `MAP`, `ECT`, `IAT`) |
| **4** | `E2` | Ground | High-current Power Ground connected to chassis ground |
| **5** | `VCC` | Power Out | Regulated +5V DC precision sensor excitation rail |
| **6** | `CAN-H` | Comm Bus | High-speed Controller Area Network High line (Yellow wire to CANBUS Decoder & USB-CAN) |
| **7** | `CAN-L` | Comm Bus | High-speed Controller Area Network Low line (Green wire to CANBUS Decoder & USB-CAN) |
| **8** | `K-Line` | Diagnostic | Bidirectional serial diagnostic interface (ISO 9141 OBD protocol) |
| **9** | `TPS Signal` | Analog In | Throttle Position Sensor wiper voltage (`~0.325V` idle to `4.8V` full load) |
| **10** | `MAP Signal` | Analog In | Manifold Absolute Pressure sensor voltage (piezoresistive Wheatstone bridge) |
| **11** | `ECT Signal` | Analog In | Engine Coolant Temperature NTC thermistor voltage |
| **12** | `IAT Signal` | Analog In | Intake Air Temperature NTC thermistor voltage (air density compensation) |
| **13** | `CKP+` | Pulse In | Crankshaft Position Sensor positive signal (speed & TDC/BTDC missing-tooth sync) |
| **14** | `CKP-` | Pulse In | Crankshaft Position Sensor negative/reference return |
| **15** | `CMP+` | Pulse In | Camshaft Position Sensor positive signal (cylinder phase / sequential sync) |
| **16** | `CMP-` | Pulse In | Camshaft Position Sensor negative/reference return |
| **17–32** | `Unlisted (Header)` | Connector Cavity | Lower-row cavities visible on Connector A housing (Pins 1–16 itemized in Connector A table) |

---

### 4.2 ECU Connector B — Drivers, Relays, Feedback & Vehicle I/O (Pins 33–64)

| Pin No. | Signal Name | Category | Electrical Role & Functional Description |
| :---: | :--- | :--- | :--- |
| **33** | `INJ1` | Driver Out | Cylinder 1 Fuel Injector low-side solenoid control (switched ground pulse) |
| **34** | `INJ2` | Driver Out | Cylinder 2 Fuel Injector low-side solenoid control |
| **35** | `INJ3` | Driver Out | Cylinder 3 Fuel Injector low-side solenoid control |
| **36** | `INJ4` | Driver Out | Cylinder 4 Fuel Injector low-side solenoid control |
| **37** | `IGN1` | Ignition Out | Cylinder 1 Ignition Coil dwell & spark trigger control |
| **38** | `IGN2` | Ignition Out | Cylinder 2 Ignition Coil dwell & spark trigger control |
| **39** | `IGN3` | Ignition Out | Cylinder 3 Ignition Coil dwell & spark trigger control |
| **40** | `IGN4` | Ignition Out | Cylinder 4 Ignition Coil dwell & spark trigger control |
| **41** | `FP` | Relay Out | Fuel Pump Relay control (drives Relay Pin 85; Purple wire) |
| **42** | `A/C` | Actuator Out | A/C Compressor clutch engagement / cutout control |
| **43** | `VVT` | PWM Out | Variable Valve Timing oil control solenoid |
| **44** | `EGR` | PWM Out | Exhaust Gas Recirculation valve solenoid (NOx reduction control) |
| **45** | `EVAP` | PWM Out | Evaporative Emission canister purge solenoid |
| **46** | `FAN` | Relay Out | Radiator cooling fan relay actuation based on `ECT` threshold |
| **47** | `MIL` | Indicator Out | Malfunction Indicator Lamp ("Check Engine" / OBD blink code output) |
| **48** | `B+KAM` | Power | Unswitched 12V Keep-Alive Memory feed (retains learned fuel trims & DTCs) |
| **49** | `RLY` | Relay Out | Main Relay coil hold/control line |
| **50** | `ST` | Starter I/O | Starter Relay cranking signal (interlocked with `P/N` safety switch) |
| **51** | `O2S1` | Feedback In | Front (pre-catalyst) Oxygen / Lambda sensor input (closed-loop AFR trim) |
| **52** | `O2S2` | Feedback In | Rear (post-catalyst) Oxygen sensor input (catalytic converter health check) |
| **53** | `KS` | Analog In | Piezoelectric Knock Sensor input (`15 kHz` response, detonation retard control) |
| **54** | `VSS` | Pulse In | Vehicle Speed Sensor pulse train input |
| **55** | `ALT` | Monitor In | Alternator Field/Load status signal (`FR` terminal monitoring) |
| **56** | `P/N` | Switch In | Automatic transmission Park/Neutral safety interlock switch |
| **57** | `BRK` | Switch In | Brake pedal switch input (deceleration/cruise/safety logic) |
| **58** | `Tacho` | Pulse Out | Engine RPM tachometer pulse output to instrument cluster |
| **59** | `LIN` | Comm Bus | Local Interconnect Network single-wire bus (optional Smart Alternator/body I/O) |
| **60** | `SG` | Ground | Shield Ground drain for `CKP`, `CMP`, and `KS` twisted-shielded harnesses |
| **61–64** | `NC` | Unconnected | Not Connected / Unused cavities (varies by vehicle platform) |

---

## 5. Sensor, Actuator, Relay & CAN Bus Connector Definitions

Every field harness connector shown in the wiring schematic follows strict pin numbering and wire-color coding to avoid ground loops and inductive switching interference:

### 5.1 Three-Pin & Two-Pin Engine Sensors

| Component | Pins | Pin 1 | Pin 2 | Pin 3 | Electrical Type |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **TPS (Throttle Position)** | 3-Pin | `5V` (Yellow) -> `VCC` | `Signal` (Green) -> Pin 9 | `GND` (Black) -> `E1` | Linear Potentiometer |
| **MAP (Manifold Pressure)** | 3-Pin | `5V` (Red) -> `VCC` | `Signal` (Blue) -> Pin 10 | `GND` (Black) -> `E1` | Piezoresistive Bridge |
| **ECT (Coolant Temp)** | 2-Pin | `Signal` (Orange) -> Pin 11 | `GND` (Black) -> `E1` | — | NTC Thermistor |
| **IAT (Intake Air Temp)** | 2-Pin | `Signal` (Blue) -> Pin 12 | `GND` (Black) -> `E1` | — | NTC Thermistor |
| **CKP (Crankshaft Pos.)** | 2-Pin | `Signal +` (Green) -> Pin 13 | `Signal -` (White) -> Pin 14 | — | Inductive / Hall VR |
| **CMP (Camshaft Pos.)** | 2-Pin | `Signal +` (Yellow) -> Pin 15 | `Signal -` (Purple) -> Pin 16 | — | Hall / Magnetic Phase |

### 5.2 Actuators, Coils & Fuel Pump Relay Connectors

| Component | Pin 1 / Terminal 85 | Pin 2 / Terminal 86 | Terminal 30 | Terminal 87 | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Injectors (`INJ1`–`INJ4`)** | `+12V` (Red) — Switched Main Relay | `ECU Control` (Pins 33–36) | — | — | `16 Ω` coil; `1.5–10 ms` typical pulse |
| **Ignition Coils (`IGN1`–`IGN4`)** | `+12V` (Red) — Switched Ignition | `ECU Control` (Pins 37–40) | — | — | Darlington / IGBT primary driver |
| **Fuel Pump Relay (4-Pin)** | **Pin 85:** `ECU Control` (Purple -> Pin 41) | **Pin 86:** `+12V` (Red) | **Pin 30:** `+12V` (Red Battery) | **Pin 87:** `Fuel Pump` (Switched Out) | ~`10.5A` pump load @ `3 bar` rail pressure |

### 5.3 Vehicle Bus, Flashing & Android Head Unit Bridge

| Interface Module | Pin / Wire Mapping | Function |
| :--- | :--- | :--- |
| **Power & Main Relay Distribution** | Car Battery (`12V`) -> `Main Fuse (10A)` -> `Main Relay` -> `ECU +12V (B+)` & `Ignition 12V (IG)` + `Chassis Ground` | Overcurrent protection & ECU wake-up sequencing |
| **USB-to-CAN Interface** | `CAN-H` (Pin 6), `CAN-L` (Pin 7) -> USB Bridge -> Laptop | Live ECU map programming, calibration, flashing & telemetry debug |
| **CANBUS Decoder -> Android Stereo** | `CAN-H` (Yellow), `CAN-L` (Green), `+12V` (Red), `GND` (Black) -> UART/USB | Translates differential CAN frames into serial packets for Android Head Unit / ASIS 1 |

---

## 6. Signal Waveform Diagnostics Reference

Use an oscilloscope or high-speed logic analyzer across the pins above to verify healthy ECU signal integrity against the diagram waveforms:

| Signal Channel | Voltage / Amplitude Range | Timebase | Expected Waveform Signature |
| :--- | :--- | :---: | :--- |
| **CAN Bus (`CAN-H`)** | `2.5V` recessive -> `3.5V` dominant | `2 µs/div` | Clean differential digital pulses rising from `2.5V` bus bias |
| **CAN Bus (`CAN-L`)** | `2.5V` recessive -> `1.5V` dominant | `2 µs/div` | Mirrored inverted differential digital pulses below `2.5V` bias |
| **Injector Signal (`INJ1–4`)** | `12V` idle -> `0V` pull-down (with flyback spike) | `10 ms/div` | Clean saturated pull-down square pulses (`1.5–10 ms` duty cycle) |
| **Ignition Signal (`IGT`)** | `0V` -> `12V` pulse trigger | `10 ms/div` | Periodic dwell/trigger pulses synchronized to `CKP`/`CMP` TDC windows |
| **TPS Signal** | `0.5V` (closed) -> `4.5V` (WOT) | `100 ms/div` | Smooth linear ramp without noise dropouts or flat spots |
| **MAP Signal** | `0.5V` (high vacuum) -> `4.5V` (atmospheric/boost) | `100 ms/div` | Dynamic pressure curve responding cleanly to throttle snaps |
| **ECT Signal (NTC)** | `4.5V` (cold) -> `0.5V` (hot) | `100 ms/div` | Smooth negative-slope exponential curve as coolant warms up |
| **O2 Sensor (`O2S1` Front)** | `0V` (lean) <-> `1V` (rich) | `200 ms/div` | Continuous closed-loop oscillation across stoichiometric `475 mV` threshold |

---

## 7. Electronic Engine Management Engineering Reference (`ECU1.pdf`)

The attached design document [`ECU1.pdf`](./ECU1.pdf) (*Design of Electronic Control Unit (ECU) for Automobiles — Electronic Engine Management System*, EE 696, IIT Bombay) establishes the complete hardware/firmware engineering specification behind the Engine Management ECU:

### 7.1 Core Subsystems & Mathematical Models

1. **Electronic Charging, Alternator & Starting System**:
   - **Alternator Rectification**: 3-phase Star/Delta stator output (`f = p·n / 60`) rectified via a 3-phase full-wave diode bridge (`14.2 ± 0.2V` regulated for 12V 6-cell lead-acid batteries; boost thermal cutoff `<43°C`; `20V` Zener field clamping).
   - **Starting Torque & Interlock**: Minimum cranking speed `~100 RPM` drawing `150A–500A` cranking current (`T_stall = B·i·l·r·Z`). PCM/ECU enables the starter relay ground path only when Ignition is in `START` and either Automatic Transmission is in `Park/Neutral` or Clutch Pedal Switch is depressed.

2. **Electronic Ignition & Electronics Spark Advance (ESA)**:
   - **Pulse Generation & Shaping**: Inductive reluctance wheel (`34 teeth` spaced `10°` apart, `2 missing teeth` at `180°` before TDC/BTDC) conditioned by an ECU Schmitt trigger (`T1`/`T2` transistor stage) into clean square waves.
   - **Closed-Loop Constant Energy Dwell**: Primary coil current limiting via precision sense resistor + timer-enforced *Stationary Engine Primary Cut-Off* to prevent coil overheating when ignition is ON with engine stopped.
   - **3D Timing Maps & Knock Control**: `16 × 16` Speed × Load (MAP) ROM advance lookup + `8 × 8` Speed × Coolant Temperature correction. Piezoelectric knock sensor (`15 kHz` bandwidth, `25 kHz` resonant frequency, `20 mV/g` sensitivity) triggers immediate timing retard on the 4th ignition pulse upon detonation detection, ramping back up in `1°` steps.

3. **Electronic Fuel Injection & Closed-Loop Lambda ($\lambda$) ADC Module**:
   - **Speed-Density Injection Equation**:
     $$A_v = \left(\frac{\text{RPM}}{60} \cdot \frac{D}{2} \cdot V_e\right) - \text{EGR}_v, \qquad A_m = d_a \cdot A_v, \qquad T_{\text{inj}} = \frac{A_m / \text{AFR}}{R_f}$$
   - **Lambda ($\lambda$) Window Comparator Hardware (`LM324` ADC Module)**: Conditions narrowband EGO voltage (`14.7:1` stoichiometric = `475 mV`) through a `1 Hz` low-pass RC filter (`R8 = 1kΩ`, `R7 = 68kΩ`, `C2 = 0.1µF`) into dual op-amp comparators (`0.45V` and `0.50V` thresholds, $\pm 25\text{ mV}$ neutral band):
     - **Rich (`> 0.50V`)**: `MSB = 0V`, `LSB = 0V` -> Binary `00` (ECU decrements injector pulse width)
     - **Lambda Window (`0.45V–0.50V`)**: `MSB = 5V`, `LSB = 0V` -> Binary `10` (Catalytic converter peak efficiency zone: $\lambda \in [0.97, 1.03]$)
     - **Lean (`< 0.45V`)**: `MSB = 5V`, `LSB = 5V` -> Binary `11` (ECU increments injector pulse width)
   - **Fuel Protection & Transients**: Overrun fuel cut-off above `6900 RPM` on closed throttle; battery-voltage dead-time compensation; `16 Ω` injector solenoid current-rise modeling.

### 7.2 25-Pin Reference I/O ECU Assignment (`ECU1.pdf` Fig. 29 / Sec. 5.1)

| Pin(s) | Direction | Connected Subsystem | Function |
| :---: | :---: | :--- | :--- |
| **1** | Output | Fuel Injectors | Fires solenoid fuel injectors at calculated pulse width |
| **2, 3, 14, 15** | Output | Idle Air Stepper Motor | 4-phase stepper pulses for adaptive idle air bypass regulation |
| **4** | Output | Main Relay | Energizes main ECU & sensor power rail upon ignition sense |
| **9** | Output | Throttle Potentiometer | Regulated reference supply voltage to TPS |
| **10** | Input | Temperature Sensor | Engine coolant / inlet thermistor voltage sense |
| **12** | Output | Sensor Rail | Activates external analog sensor power network |
| **13** | Output | Ignition Coil Driver | Triggers primary coil collapse for HT spark generation |
| **16** | Output | Fuel Pump Relay | Primes fuel rail at key-on; stays active during cranking/running |
| **18** | Input | Ignition Switch | Detects Ignition `ON` state to initiate ECU boot sequence |
| **21** | Input | Air Flow Meter | Reads flap / hot-wire MAF voltage |
| **22** | Input | Throttle Potentiometer | Reads TPS wiper angle voltage |
| **23** | Input | Main Relay Feedback | Hardware acknowledgement confirming main relay closed |

### 7.3 On-Board Diagnostics (OBD) Fault Protocol

- **Fault Readout**: Short diagnostic wire to earth for **`2.5s – 10s`** to blink out 2-digit Diagnostic Trouble Codes (DTCs) via `MIL` lamp.
- **Fault Memory Erase**: Short diagnostic wire to earth for **`> 10s`** (or disconnect battery), or auto-clear after **`50` consecutive fault-free engine starts**.
- **Watchdog Emergency Mode**: Hardware watchdog substitutes safe pre-programmed lookup values if a critical sensor drops out.

---

## 8. ASIS 1 Software Stack & API Endpoints

### 8.1 Directory Structure

```text
Car Automation/
├── Automotive ECU Wiring and Signal Diagram.png   # 64-Pin ECM Wiring & Waveform Reference
├── ECU1.pdf                                       # Engine Management ECU Hardware Design Spec
├── .env.example                                   # Zero-secret environment variable template
├── .gitignore                                     # Excludes .env, *.db, build artifacts & weights
├── start_all.py / start_dev_environment.ps1       # Unified Backend + Flutter launcher
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── main.py                                # FastAPI ASGI entrypoint & lifespan hooks
│       ├── core/                                  # Pydantic config, async SQLAlchemy DB, logger
│       ├── api/v1/                                # assistant, system, tasks, workflows, health
│       ├── models/ & schemas/                     # ORM models & strict Pydantic contracts
│       └── services/
│           ├── gemini_provider.py                 # Gemini LLM + multi-model failover
│           ├── voice_core_engine.py               # Deterministic <1ms fast-path router
│           ├── task_queue_service.py              # P1-P4 priority preemptive queue
│           ├── desktop_service.py                 # Windows app, browser & media automation
│           ├── spotify_mcp_service.py             # Spotify MCP Server & Web API bridge
│           ├── phone_mcp_service.py               # Calls, WhatsApp, SMS & Email MCP
│           ├── indic_tts_service.py               # Hindi/English neural TTS + lockable pitch/rate
│           └── tool_registry.py                   # Allowlisted tool definitions & permissions
└── asis_app/                                      # Flutter client (Android / Web / Windows)
    └── lib/features/
        ├── assistant/                             # Voice/Text chat UI & controller
        └── settings/                              # Config & Voice Tuning Studio (/voice-tuning)
```

### 8.2 Key REST Endpoints (`/api/v1`)

| Method | Endpoint | Purpose |
| :---: | :--- | :--- |
| `GET` | `/api/v1/health` | Liveness and subsystem readiness check |
| `POST` | `/api/v1/assistant/command` | Main NLP/Voice command router (Gemini LLM + Voice-Core + Task Queue) |
| `POST` | `/api/v1/assistant/tts` | Synthesize Hindi/Hinglish/Indian-English MP3 audio with live pitch/rate |
| `GET` / `POST` | `/api/v1/assistant/tts/tuning` | Read or lock global voice pitch, rate, and neural speaker profile |
| `GET` / `POST` | `/api/v1/system/config` | View masked runtime config or update Gemini/Spotify settings live |
| `GET` | `/api/v1/system/services` | Live health of Gemini, Spotify MCP, Telephony, WhatsApp/SMS/Email & DB |
| `GET` | `/api/v1/system/analytics` | Context-aware telemetry (Car Bluetooth Telemetry vs. Phone ADB Report) |
| `POST` | `/api/v1/system/bluetooth/toggle-car-link` | Switch vehicle Bluetooth Car Mode telemetry on/off |
| `POST` | `/api/v1/tasks/{task_id}/checkpoint` | Report verified step checkpoint for multi-step execution plans |

---

## 9. Installation, Configuration & Running

### Prerequisites
- **Python 3.11+** (`pip`)
- **Flutter SDK 3.x+** (for Web / Windows / Android Head Unit client)
- Optional: **Google AI Studio API Key** ([Get Key](https://aistudio.google.com/)) & **Spotify Developer Credentials**

### Step 1: Clone & Configure Environment Variables

Never hardcode API keys in source files. Copy `.env.example` to `.env` and populate your local credentials:

```bash
cp .env.example .env
```

Edit `.env` locally:
```env
AI_PROVIDER="gemini"
GEMINI_API_KEY="your_google_ai_studio_key_here"
GEMINI_MODEL="gemini-3.5-flash-lite"

# Optional Spotify MCP Integration
SPOTIFY_CLIENT_ID="your_spotify_client_id"
SPOTIFY_CLIENT_SECRET="your_spotify_client_secret"
SPOTIFY_REFRESH_TOKEN="your_spotify_refresh_token"
```

### Step 2: Install Dependencies

```bash
# Backend dependencies
pip install -r backend/requirements.txt

# Frontend dependencies
cd asis_app
flutter pub get
cd ..
```

### Step 3: Launch the Platform

**Option A — One-Command Unified Launcher (Windows / Cross-Platform):**
```powershell
python start_all.py
```

**Option B — Manual Dual-Terminal Launch:**

```powershell
# Terminal 1: Backend API (Port 8000)
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Flutter Head-Unit UI (Port 3000)
cd asis_app
flutter run -d chrome --web-port 3000
```

- **Swagger API Docs:** `http://127.0.0.1:8000/docs`
- **ASIS 1 UI:** `http://localhost:3000`
- **Voice Tuning Studio:** Navigate to `/voice-tuning` in the UI to scroll live pitch/rate sliders and lock voice acoustics.

### Step 4: Verification & Testing

```powershell
# Backend automated test suite
python -m pytest backend/tests

# Flutter static analyzer
flutter analyze asis_app
```

---

## 10. Security & Open-Source Hygiene

Before pushing to GitHub or a public fork:
- All API keys (`GEMINI_API_KEY`, `SPOTIFY_*`) have been stripped from source code (`backend/app/core/config.py`) and local `.env` templates.
- `.gitignore` strictly excludes `.env`, SQLite runtime databases (`*.db`), cached bytecode, build directories, and generated audio files (`*.mp3`).
- Configuration endpoints (`GET /api/v1/system/config`) return **masked key previews only** and never expose raw tokens over HTTP responses.
- Always rotate any previously shared development keys in your [Google AI Studio](https://aistudio.google.com/) dashboard before publishing a public repository....
