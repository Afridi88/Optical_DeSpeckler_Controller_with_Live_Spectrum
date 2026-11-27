# Optical De-Speckler Controller

A Windows desktop application for controlling an optical de-speckler over USB/UART and measuring its mechanical response using a microphone. The main application uses Tkinter. A separate PyQt6 spectrum viewer can be used independently of the controller.

## Windows setup

Install Python 3.10 or newer with Tcl/Tk. Connect the de-speckler by USB and check **Device Manager → Ports (COM & LPT)** for the COM port. If the CP210x USB-to-UART bridge has no assigned COM port, install the Silicon Labs CP210x Virtual COM Port driver or the driver supplied with your device. Connect a microphone and allow Windows desktop apps to access it for acoustic measurements.

From PowerShell in the repository directory, run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[audio]"
.\.venv\Scripts\python.exe Optical_DeSpeckler_Controller_with_Live_Spectrum.py
```

The installed GUI launcher is also available at `.venv\Scripts\despeckler-controller.exe`. For serial control only, install with `-e .`; the audio extra enables the microphone test, live spectrum, and resonance sweep.

## Operation and calibration

1. Refresh the COM-port list, choose the device port, and click **CONNECT**. The application defaults to **115200 baud, 8 data bits, no parity, 1 stop bit, and no flow control**. On connection it sends the OZ-mode command and queries the current frequency.
2. Use **SET** and **READ** in the quick controls. The frequency field accepts integer values from 100 to 1000 Hz. Amplitude accepts raw firmware values from 0 to 255.
3. Select a microphone, run **TEST MIC** or **START LIVE SPECTRUM**, and confirm that the input responds to the driven frequency. Keep microphone placement and gain fixed during the scan. The live display plots 0–1000 Hz with relative dB levels. Its peak search starts at 20 Hz.
4. Enter the scan start and stop frequencies, step, settling time, recording time, and number of averages. Click **START RESONANCE SCAN**. The sweep changes the device frequency and measures the acoustic response at each commanded frequency using synchronous detection. It reports the strongest measured response as a resonance candidate. An interrupted scan may report a candidate from the points already collected.
5. The application puts the candidate in the frequency field. Click **SET** to apply it, then **READ** to confirm it. Use **SAVE LOG** to export the timestamped communication console as a UTF-8 text file.

| Operation | Firmware command |
| --- | --- |
| Enable OZ mode | `OZ-shs1` |
| Read frequency | `OF?` |
| Set frequency, example 430 Hz | `OF430` |
| Read amplitude | `OAMP?` |
| Set amplitude, example 100 | `OAMP100` |

The serial transport sends ASCII commands terminated by CRLF. The console displays replies and reports a rejected command as **NACK**. If the port is busy, close Tera Term or other serial software and reconnect. If the microphone list is empty, check Windows permissions and refresh the list. If the input fails to open, close other applications using the microphone and try another input device.

## Standalone spectrum viewer

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[standalone]"
.\.venv\Scripts\python.exe RealtTimeSpectralAnalysis_0-20kHz.py
```

This viewer uses the default microphone and requests 100 kHz sampling. The input device must support that rate. The configured plot covers 500–5000 Hz.

## Maintainer guide

| File | Responsibility |
| --- | --- |
| `Optical_DeSpeckler_Controller_with_Live_Spectrum.py` | Original controller entry point |
| `despeckler/gui.py` | Tkinter widgets, plots, worker scheduling, and user feedback |
| `despeckler/transport.py` | Serial connection, command framing, reply timing, and synchronized port access |
| `despeckler/control.py` | Command construction and frequency reply parsing |
| `despeckler/spectrum.py` | Microphone recording, spectrum calculations, and response measurement |
| `despeckler/scan.py` | Sweep sequencing, averaging, and cancellation checks |
| `despeckler/config.py` | Communication defaults, control ranges, and spectrum settings |
| `despeckler/session_log.py` | Console entry formatting and export |
| `tests/test_controller.py` | Hardware-free regression tests |

Run the tests from the repository directory after installing the audio extra:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use a mocked serial port, synthetic audio, and simulated sweep measurements. For a hardware check, connect on Windows, verify OZ mode and frequency readback, set and read both controls, test the microphone and live spectrum, run and stop a short sweep, confirm the candidate, and export a log.
