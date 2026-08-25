import sys
import numpy as np
import sounddevice as sd
import pyqtgraph as pg
from PyQt6 import QtWidgets, QtCore


# ============================================================
# SETTINGS
# ============================================================

SAMPLE_RATE = 100000
FFT_SIZE = 4096

MIN_FREQ = 500
MAX_FREQ = 5000

UPDATE_RATE = 30       # spectrum updates per second
SMOOTHING = 0.75       # higher = smoother


# ============================================================
# AUDIO BUFFER
# ============================================================

audio_buffer = np.zeros(FFT_SIZE, dtype=np.float32)

window = np.hanning(FFT_SIZE)

frequencies = np.fft.rfftfreq(
    FFT_SIZE,
    1 / SAMPLE_RATE
)

freq_mask = (
    (frequencies >= MIN_FREQ) &
    (frequencies <= MAX_FREQ)
)

plot_freq = frequencies[freq_mask]

# Previous spectrum for smoothing
previous_spectrum = np.full(
    len(plot_freq),
    -100.0
)


# ============================================================
# AUDIO CALLBACK
# ============================================================

def audio_callback(indata, frames, time, status):

    global audio_buffer

    if status:
        print(status)

    samples = indata[:, 0]

    # Shift old data
    audio_buffer[:-frames] = audio_buffer[frames:]

    # Add new data
    audio_buffer[-frames:] = samples


# ============================================================
# PYQTGRAPH APPLICATION
# ============================================================

app = QtWidgets.QApplication(sys.argv)

pg.setConfigOptions(
    antialias=True
)

window_widget = pg.GraphicsLayoutWidget(
    title="Real-Time Voice Spectrum Analyzer"
)

window_widget.resize(1200, 700)

window_widget.setBackground("#111111")


# ============================================================
# PLOT
# ============================================================

plot = window_widget.addPlot()

plot.setLabel(
    "bottom",
    "Frequency",
    units="Hz"
)

plot.setLabel(
    "left",
    "Amplitude",
    units="dB"
)

plot.setTitle(
    "Real-Time Spectral Analysis",
    color="w",
    size="16pt"
)

plot.setXRange(
    MIN_FREQ,
    MAX_FREQ
)

plot.setYRange(
    -100,
    0
)

plot.showGrid(
    x=True,
    y=True,
    alpha=0.25
)

plot.setLogMode(
    x=False,
    y=False
)


# ============================================================
# SPECTRUM CURVE
# ============================================================

curve = plot.plot(
    plot_freq,
    previous_spectrum,
    pen=pg.mkPen(
        "#00ff66",
        width=2
    )
)


# ============================================================
# PEAK FREQUENCY DISPLAY
# ============================================================

peak_text = pg.TextItem(
    color="white",
    anchor=(0, 1)
)

plot.addItem(peak_text)

peak_text.setPos(
    30,
    -5
)


# ============================================================
# UPDATE FUNCTION
# ============================================================

def update_spectrum():

    global previous_spectrum

    # Copy latest audio
    signal = audio_buffer.copy()

    # Remove DC component
    signal -= np.mean(signal)

    # Apply window
    signal *= window

    # FFT
    fft = np.fft.rfft(signal)

    # Magnitude
    magnitude = np.abs(fft)

    # Convert to dB
    magnitude_db = (
        20 * np.log10(
            magnitude + 1e-12
        )
    )

    # Select frequency range
    spectrum = magnitude_db[freq_mask]

    # Normalize spectrum
    spectrum -= np.max(spectrum)

    # Smooth spectrum
    spectrum = (
        SMOOTHING * previous_spectrum
        + (1 - SMOOTHING) * spectrum
    )

    previous_spectrum = spectrum

    # Update graph
    curve.setData(
        plot_freq,
        spectrum
    )

    # Find dominant frequency
    peak_index = np.argmax(spectrum)

    peak_frequency = plot_freq[peak_index]

    peak_amplitude = spectrum[peak_index]

    peak_text.setText(
        f"Peak: {peak_frequency:.1f} Hz"
        f"    Level: {peak_amplitude:.1f} dB"
    )


# ============================================================
# TIMER
# ============================================================

timer = QtCore.QTimer()

timer.timeout.connect(
    update_spectrum
)

timer.start(
    int(1000 / UPDATE_RATE)
)


# ============================================================
# START MICROPHONE
# ============================================================

stream = sd.InputStream(
    samplerate=SAMPLE_RATE,
    channels=1,
    blocksize=1024,
    dtype="float32",
    callback=audio_callback
)

stream.start()


# ============================================================
# RUN
# ============================================================

window_widget.show()

try:

    sys.exit(
        app.exec()
    )

finally:

    stream.stop()
    stream.close()