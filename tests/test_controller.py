import unittest
from unittest.mock import Mock, call, patch

from despeckler import control, spectrum
from despeckler.scan import scan_response
from despeckler.transport import SerialTransport


class SerialTests(unittest.TestCase):
    def test_query_and_sweep_use_the_same_serial_framing(self):
        port = Mock(is_open=True)
        port.read_all.return_value = b"  430.5 Hz\r\n"
        transport = SerialTransport()

        with patch("despeckler.transport.serial.Serial", return_value=port) as factory:
            with patch("despeckler.transport.sleep") as sleep:
                transport.open("COM7", 115200)
                self.assertTrue(transport.connected)
                self.assertEqual(transport.send(control.READ_FREQUENCY), "430.5 Hz")
                transport.send(control.frequency_command(431), read_response=False)
                transport.close()
                self.assertEqual(sleep.call_args_list, [call(0.5), call(0.25)])

        self.assertFalse(transport.connected)
        self.assertEqual(factory.call_args.kwargs["baudrate"], 115200)
        self.assertEqual(port.method_calls, [
            call.reset_input_buffer(), call.write(b"OF?\r\n"), call.flush(),
            call.read_all(), call.reset_input_buffer(), call.write(b"OF431\r\n"),
            call.flush(), call.close(),
        ])

    def test_serial_send_fails_when_disconnected(self):
        with self.assertRaisesRegex(RuntimeError, "Serial connection was lost"):
            SerialTransport().send("OF?")

    def test_frequency_readback_and_amplitude_command(self):
        self.assertEqual(control.parse_frequency("Current frequency: 430.5 HZ"), "430.5")
        self.assertIsNone(control.parse_frequency("NACK"))
        self.assertEqual(control.amplitude_command(255), "OAMP255")


@unittest.skipIf(spectrum.np is None, "Install the audio extra to test spectral calculations")
class AudioTests(unittest.TestCase):
    def test_live_spectrum_reports_expected_peak_and_relative_level(self):
        np = spectrum.np
        sample_rate = 4096
        time = np.arange(sample_rate) / sample_rate
        signal = 0.25 * np.sin(2 * np.pi * 400 * time) + 0.1

        frequencies, levels, eligible = spectrum.live_spectrum(signal, sample_rate)

        peak = np.argmax(levels[eligible])
        self.assertEqual(frequencies[eligible][peak], 400)
        self.assertAlmostEqual(levels[eligible][peak], 20 * np.log10(0.25), places=5)
        self.assertEqual(frequencies[-1], 1000)

    def test_scan_averages_each_point_and_stops_before_next_command(self):
        drive = Mock()
        measure = Mock(side_effect=[
            {"response": 1.0, "snr": 10.0, "noise": 0.1, "samplerate": 48000},
            {"response": 3.0, "snr": 14.0, "noise": 0.3, "samplerate": 48000},
        ])
        cancelled = Mock(side_effect=[False, False, False, False, True])

        points = list(scan_response(400, 402, 1, 0, 2, drive, measure, cancelled))

        drive.assert_called_once_with(400)
        self.assertEqual(measure.call_args_list, [call(400), call(400)])
        self.assertEqual(points, [{
            "frequency": 400.0, "response": 2.0, "snr": 12.0,
            "noise": 0.2, "samplerate": 48000,
        }])


if __name__ == "__main__":
    unittest.main()
