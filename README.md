**English** | [Español](README.es.md)

# Leds BeamNG

BeamNG.drive RPM on the shift LEDs of Logitech wheels (G923, G29, G920).

Lights up the RPM LEDs on your Logitech wheel while you play BeamNG.drive:

- The LEDs fill up with RPM and **flash right at the rev limiter** of each car.
- **Real automatic redline:** a small mod reads the rev limiter of the car you are driving (modded cars too).
- **Flash on crash**, like an F1 steering wheel.
- Small window with sliders for a manual redline, the % where the first LED turns on, and how hard a hit must be to flash.
- **English and Spanish** (switch it in the window).

Tested with a **G923 (Xbox/PC)** on Windows 11 and BeamNG.drive 0.40. It should work with the G29, G920 and G PRO Racing Wheel, but those are untested.

## Requirements

- Windows, with **Logitech G HUB** running.
- Nothing else if you use **LedsBeamNG.exe** (from [Releases](https://github.com/richyx615/leds-beamng/releases)).
  To run the source instead: **Python 3**, 64-bit ([python.org](https://www.python.org/downloads/)), no extra packages.
- The DLL from the **Logitech Steering Wheel SDK** (free, see below). It is not included here because it belongs to Logitech.

## Setup

1. **Download `LedsBeamNG.zip`** from [Releases](https://github.com/richyx615/leds-beamng/releases) and unzip it
   (or download the source with the green *Code → Download ZIP* button).
2. **Get the Logitech DLL:**
   - Download the SDK: https://www.logitechg.com/sdk/LogitechSteeringWheelSDK_8.75.30.zip
   - From the zip, copy `Lib\GameEnginesWrapper\x64\LogitechSteeringWheelEnginesWrapper.dll`
     into the same folder as `LedsBeamNG.exe` (or `leds_beamng.py`).
3. **Install the BeamNG mod** (sends the real redline and the car's damage). In PowerShell, inside the folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\instalar_mod.ps1
   ```
   Then **restart BeamNG** (reloading the car is not enough the first time).
4. **Enable OutGauge in BeamNG** (fallback if the mod is missing): *Options → Other → OutGauge*, IP `127.0.0.1`, port `4444`.
5. **Important, to keep force feedback:** in BeamNG go to
   *Controls → Vehicle → Steering (axis) → FFB options* and turn on **"Use Logitech features"**.
   Without it, the program takes force feedback away from the game.

## Usage

With G HUB running, double-click **`LedsBeamNG.exe`**. From source:

```powershell
python leds_beamng.py
```

Windows SmartScreen may warn the first time because the .exe is not signed: click *More info → Run anyway*.

A small window shows the RPM and the redline. If it says **"data: mod"**, the mod is working; if it says **"data: outgauge"**, the program detects the redline when you hold the engine on the limiter (or uses the slider). The language you pick in the window is remembered.

| Option | What for |
|---|---|
| `--lang en` / `--lang es` | Language |
| `--no-wheel` | Test the window without a wheel |
| `--port 4444` | OutGauge port |
| `--mod-port 4445` | Mod port |

Window settings are saved in `ajustes.json`.

## Troubleshooting

- **Force feedback is lost:** check step 5. If it is already gone, restart BeamNG.
- **LEDs don't light up:** G HUB must be running and the DLL must be next to the program.
- **Says "data: outgauge" instead of "mod":** restart BeamNG and check that the `g923leds` mod is enabled in the Mod Manager.
- **Can't light single LEDs (for example only the blue ones):** the Logitech SDK can only fill them in order.

## How it works

- `beamng_mod/lua/vehicle/protocols/g923leds.lua`: a BeamNG vehicle protocol that sends over UDP (127.0.0.1:4445, 60 Hz) the RPM, the limiter (`revLimiterRPM`), idle RPM, throttle and damage of the car you are driving.
- `leds_beamng.py`: receives that data (or OutGauge) and calls `LogiPlayLeds` from the Logitech SDK.

## License

MIT. This project is not affiliated with Logitech or BeamNG GmbH.
