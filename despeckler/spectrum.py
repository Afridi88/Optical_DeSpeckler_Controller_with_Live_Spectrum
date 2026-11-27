"""Microphone acquisition and spectral calculations."""

from .config import SPECTRUM_MAX_HZ, SPECTRUM_PEAK_MIN_HZ

try:
    import numpy as np
except ImportError:
    np = None

try:
    import sounddevice as sd
except (ImportError, OSError):
    sd = None

AUDIO_AVAILABLE = np is not None and sd is not None


def live_spectrum(signal, samplerate):
    """Return display frequencies, relative levels in dB, and eligible peak bins."""
    signal = np.asarray(signal, dtype=np.float64)
    signal = signal - np.mean(signal)
    window = np.hanning(len(signal))
    spectrum = np.fft.rfft(signal * window)
    frequencies = np.fft.rfftfreq(len(signal), 1.0 / samplerate)
    magnitude = np.abs(spectrum) / max(np.sum(window) / 2.0, 1e-12)
    magnitude_db = 20.0 * np.log10(np.maximum(magnitude, 1e-10))
    mask = (frequencies >= 0.0) & (frequencies <= SPECTRUM_MAX_HZ)
    plot_frequencies = frequencies[mask]
    return plot_frequencies, magnitude_db[mask], plot_frequencies >= SPECTRUM_PEAK_MIN_HZ


def get_microphone_samplerate(
    device_index
):

    device_info = (
        sd.query_devices(
            device_index,
            "input"
        )
    )

    samplerate = int(
        device_info[
            "default_samplerate"
        ]
    )

    if samplerate < 8000:

        samplerate = 44100

    return samplerate


def measure_synchronous_response(
    target_frequency,
    duration,
    device_index=None
):

    if not AUDIO_AVAILABLE:

        raise RuntimeError(
            "numpy and sounddevice are required."
        )

    if device_index is None:

        raise RuntimeError(
            "Please select a microphone."
        )

    if duration <= 0:

        raise ValueError(
            "Measurement duration must be positive."
        )

    samplerate = (
        get_microphone_samplerate(
            device_index
        )
    )

    samples = max(
        int(
            samplerate * duration
        ),
        1024
    )

    # -----------------------------------------------------
    # RECORD MICROPHONE SIGNAL
    # -----------------------------------------------------

    recording = sd.rec(
        samples,
        samplerate=samplerate,
        channels=1,
        dtype="float32",
        device=device_index,
        blocking=True
    )

    signal = np.asarray(
        recording[:, 0],
        dtype=np.float64
    )

    # -----------------------------------------------------
    # REMOVE DC
    # -----------------------------------------------------

    signal -= np.mean(
        signal
    )

    # -----------------------------------------------------
    # HANN WINDOW
    # -----------------------------------------------------

    window = np.hanning(
        len(signal)
    )

    weighted_signal = (
        signal * window
    )

    # -----------------------------------------------------
    # TIME VECTOR
    # -----------------------------------------------------

    t = (
        np.arange(
            len(signal)
        )
        / samplerate
    )

    # -----------------------------------------------------
    # REFERENCE SIGNALS
    #
    # cos and sin allow us to measure both phase components.
    # -----------------------------------------------------

    omega_t = (
        2.0
        * np.pi
        * target_frequency
        * t
    )

    reference_cos = np.cos(
        omega_t
    )

    reference_sin = np.sin(
        omega_t
    )

    # -----------------------------------------------------
    # CORRELATION
    # -----------------------------------------------------

    normalization = (
        np.sum(window)
    )

    if normalization <= 0:

        normalization = 1.0

    I = (
        2.0
        * np.sum(
            weighted_signal
            * reference_cos
        )
        / normalization
    )

    Q = (
        2.0
        * np.sum(
            weighted_signal
            * reference_sin
        )
        / normalization
    )

    # -----------------------------------------------------
    # SIGNAL AMPLITUDE
    # -----------------------------------------------------

    amplitude = math.sqrt(
        I * I + Q * Q
    )

    # -----------------------------------------------------
    # RECONSTRUCT TARGET-FREQUENCY SIGNAL
    # -----------------------------------------------------

    reconstructed = (
        I * reference_cos
        +
        Q * reference_sin
    )

    # -----------------------------------------------------
    # RESIDUAL / NOISE
    # -----------------------------------------------------

    residual = (
        signal
        - reconstructed
    )

    noise_rms = float(
        np.sqrt(
            np.mean(
                residual ** 2
            )
        )
    )

    # -----------------------------------------------------
    # SIGNAL RMS
    # -----------------------------------------------------

    signal_rms = (
        amplitude
        / math.sqrt(2.0)
    )

    # -----------------------------------------------------
    # SNR
    # -----------------------------------------------------

    if noise_rms > 1e-15:

        snr_db = (
            20.0
            * math.log10(
                max(
                    signal_rms
                    / noise_rms,
                    1e-15
                )
            )
        )

    else:

        snr_db = 100.0

    return {
        "response": float(amplitude),
        "noise": float(noise_rms),
        "snr": float(snr_db),
        "samplerate": samplerate,
        "samples": len(signal)
    }


def measure_fft_response(
    target_frequency,
    duration,
    device_index=None,
    bandwidth=4.0
):

    if not AUDIO_AVAILABLE:

        raise RuntimeError(
            "numpy and sounddevice are required."
        )

    if device_index is None:

        raise RuntimeError(
            "Please select a microphone."
        )

    samplerate = (
        get_microphone_samplerate(
            device_index
        )
    )

    samples = max(
        int(
            samplerate * duration
        ),
        1024
    )

    recording = sd.rec(
        samples,
        samplerate=samplerate,
        channels=1,
        dtype="float32",
        device=device_index,
        blocking=True
    )

    signal = np.asarray(
        recording[:, 0],
        dtype=np.float64
    )

    signal -= np.mean(
        signal
    )

    window = np.hanning(
        len(signal)
    )

    windowed = (
        signal * window
    )

    spectrum = np.fft.rfft(
        windowed
    )

    frequencies = np.fft.rfftfreq(
        len(signal),
        1.0 / samplerate
    )

    magnitude = (
        np.abs(spectrum)
        / max(
            np.sum(window) / 2.0,
            1.0
        )
    )

    # -----------------------------------------------------
    # USE A SMALL BAND AROUND TARGET
    #
    # This is better than using only one FFT bin.
    # -----------------------------------------------------

    lower = (
        target_frequency
        - bandwidth
    )

    upper = (
        target_frequency
        + bandwidth
    )

    mask = (
        (frequencies >= lower)
        &
        (frequencies <= upper)
    )

    if np.any(mask):

        response = float(
            np.max(
                magnitude[mask]
            )
        )

        local_index = np.argmax(
            magnitude[mask]
        )

        local_frequencies = (
            frequencies[mask]
        )

        detected_frequency = float(
            local_frequencies[
                local_index
            ]
        )

    else:

        index = int(
            np.argmin(
                np.abs(
                    frequencies
                    - target_frequency
                )
            )
        )

        response = float(
            magnitude[index]
        )

        detected_frequency = float(
            frequencies[index]
        )

    return {
        "response": response,
        "frequency": detected_frequency,
        "samplerate": samplerate,
        "frequencies": frequencies,
        "magnitude": magnitude
    }
