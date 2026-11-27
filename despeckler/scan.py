"""Resonance sweep sequencing, independent of the GUI and physical devices."""

from time import sleep

from .spectrum import np


def scan_response(start, stop, step, settle_time, averages, set_frequency, measure, cancelled):
    """Yield one averaged response per frequency until the sweep is cancelled."""
    frequencies = np.arange(start, stop + step * 0.5, step)

    for frequency in frequencies:
        if cancelled():
            break

        frequency_hz = int(round(float(frequency)))
        set_frequency(frequency_hz)

        if settle_time > 0:
            sleep(settle_time)
        if cancelled():
            break

        measurements = []
        for _ in range(averages):
            if cancelled():
                break
            measurements.append(measure(frequency_hz))

        if not measurements:
            break

        yield {
            "frequency": float(frequency_hz),
            "response": float(np.mean([point["response"] for point in measurements])),
            "snr": float(np.mean([point["snr"] for point in measurements])),
            "noise": float(np.mean([point["noise"] for point in measurements])),
            "samplerate": measurements[-1]["samplerate"],
        }
