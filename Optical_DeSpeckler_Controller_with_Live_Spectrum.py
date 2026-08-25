import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import serial
import serial.tools.list_ports
import time
import re
import threading
import math


# =============================================================
# OPTIONAL MICROPHONE PACKAGES
#
# Install:
#
# python -m pip install numpy sounddevice
# =============================================================

try:
    import numpy as np
    import sounddevice as sd

    AUDIO_AVAILABLE = True

except ImportError:

    np = None
    sd = None

    AUDIO_AVAILABLE = False


# =============================================================
# MAIN GUI CLASS
# =============================================================

class DespecklerGUI:

    def __init__(self, root):

        # =====================================================
        # MAIN WINDOW
        # =====================================================

        self.root = root

        self.root.title(
            "Optical De-Speckler Controller"
        )

        self.root.geometry(
            "1450x900"
        )

        self.root.minsize(
            1200,
            750
        )

        # =====================================================
        # SERIAL
        # =====================================================

        self.ser = None

        self.serial_lock = threading.Lock()

        # =====================================================
        # STATE VARIABLES
        # =====================================================

        self.mic_running = False

        self.scan_running = False

        self.scan_results = []

        self.command_history = []

        self.mic_devices = []

        # =====================================================
        # LIVE AUDIO SPECTRUM ANALYZER
        # =====================================================

        self.spectrum_running = False
        self.spectrum_stream = None
        self.spectrum_buffer_size = 4096
        self.spectrum_buffer = (
            np.zeros(
                self.spectrum_buffer_size,
                dtype=np.float32
            )
            if AUDIO_AVAILABLE
            else None
        )
        self.spectrum_lock = threading.Lock()
        self.spectrum_peak_frequency = 0.0
        self.spectrum_peak_level = -100.0
        self.spectrum_samplerate = 48000
        self.spectrum_update_job = None

        # =====================================================
        # COLORS
        # =====================================================

        self.bg_color = "#E9EEF3"

        self.panel_color = "#FFFFFF"

        self.header_color = "#17365D"

        self.blue = "#1976D2"

        self.dark_blue = "#0D47A1"

        self.green = "#2E7D32"

        self.red = "#C62828"

        self.orange = "#EF6C00"

        self.yellow = "#F9A825"

        self.gray = "#607D8B"

        self.text_color = "#263238"

        self.plot_blue = "#1565C0"

        self.plot_red = "#C62828"

        self.plot_green = "#2E7D32"

        self.root.configure(
            bg=self.bg_color
        )

        # =====================================================
        # BUILD GUI
        # =====================================================

        self.setup_style()

        self.build_header()

        self.build_connection_panel()

        self.build_status_panel()

        self.build_main_area()

        self.build_bottom_bar()

        # =====================================================
        # INITIALIZATION
        # =====================================================

        self.refresh_ports()

        self.set_connected_state(
            False
        )

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.on_close
        )


    # =========================================================
    # STYLE
    # =========================================================

    def setup_style(self):

        style = ttk.Style()

        try:
            style.theme_use(
                "clam"
            )
        except Exception:
            pass

        style.configure(
            "TFrame",
            background=self.bg_color
        )

        style.configure(
            "TLabelframe",
            background=self.panel_color
        )

        style.configure(
            "TLabelframe.Label",
            background=self.panel_color,
            foreground=self.header_color,
            font=("Segoe UI", 10, "bold")
        )

        style.configure(
            "TLabel",
            background=self.panel_color,
            foreground=self.text_color,
            font=("Segoe UI", 10)
        )

        style.configure(
            "TButton",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 6)
        )

        style.configure(
            "Primary.TButton",
            background=self.blue,
            foreground="white"
        )

        style.map(
            "Primary.TButton",
            background=[
                ("active", self.dark_blue)
            ]
        )

        style.configure(
            "Success.TButton",
            background=self.green,
            foreground="white"
        )

        style.map(
            "Success.TButton",
            background=[
                ("active", "#1B5E20")
            ]
        )

        style.configure(
            "Danger.TButton",
            background=self.red,
            foreground="white"
        )

        style.map(
            "Danger.TButton",
            background=[
                ("active", "#8E0000")
            ]
        )

        style.configure(
            "Treeview",
            rowheight=25,
            font=("Segoe UI", 9)
        )

        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold")
        )


    # =========================================================
    # HEADER
    # =========================================================

    def build_header(self):

        header = tk.Frame(
            self.root,
            bg=self.header_color,
            height=88
        )

        header.pack(
            fill="x"
        )

        header.pack_propagate(
            False
        )

        left = tk.Frame(
            header,
            bg=self.header_color
        )

        left.pack(
            side="left",
            padx=20,
            pady=8
        )

        tk.Label(
            left,
            text="OPTICAL DE-SPECKLER CONTROLLER",
            bg=self.header_color,
            fg="white",
            font=("Segoe UI", 18, "bold")
        ).pack(
            anchor="w"
        )

        # tk.Label(
        #     left,
        #     text="STM32G4 Serial Control + Acoustic Resonance Analysis",
        #     bg=self.header_color,
        #     fg="#DDEEFF",
        #     font=("Segoe UI", 9)
        # ).pack(
        #     anchor="w"
        # )

        tk.Label(
            left,
            text="Developed by Naveed",
            bg=self.header_color,
            fg="#FFF176",
            font=("Segoe UI", 9, "bold")
        ).pack(
            anchor="w"
        )

        self.connection_indicator = tk.Label(
            header,
            text="● DISCONNECTED",
            bg=self.header_color,
            fg="#FFCDD2",
            font=("Segoe UI", 11, "bold")
        )

        self.connection_indicator.pack(
            side="right",
            padx=25
        )


    # =========================================================
    # COMMUNICATION PANEL
    # =========================================================

    def build_connection_panel(self):

        frame = ttk.LabelFrame(
            self.root,
            text="Communication"
        )

        frame.pack(
            fill="x",
            padx=15,
            pady=8
        )

        ttk.Label(
            frame,
            text="COM Port:"
        ).grid(
            row=0,
            column=0,
            padx=8,
            pady=8
        )

        self.port_combo = ttk.Combobox(
            frame,
            width=16,
            state="readonly"
        )

        self.port_combo.grid(
            row=0,
            column=1,
            padx=5
        )

        ttk.Button(
            frame,
            text="Refresh",
            command=self.refresh_ports
        ).grid(
            row=0,
            column=2,
            padx=5
        )

        ttk.Label(
            frame,
            text="Baud Rate:"
        ).grid(
            row=0,
            column=3,
            padx=(20, 5)
        )

        self.baud_combo = ttk.Combobox(
            frame,
            width=12,
            state="readonly",
            values=[
                "9600",
                "19200",
                "38400",
                "57600",
                "115200",
                "230400"
            ]
        )

        self.baud_combo.set(
            "115200"
        )

        self.baud_combo.grid(
            row=0,
            column=4,
            padx=5
        )

        self.connect_button = ttk.Button(
            frame,
            text="CONNECT",
            style="Primary.TButton",
            command=self.connect
        )

        self.connect_button.grid(
            row=0,
            column=5,
            padx=15
        )

        self.device_label = ttk.Label(
            frame,
            text="Device: ---"
        )

        self.device_label.grid(
            row=0,
            column=6,
            padx=15
        )


    # =========================================================
    # STATUS PANEL
    # =========================================================

    def build_status_panel(self):

        frame = ttk.LabelFrame(
            self.root,
            text="Device Status"
        )

        frame.pack(
            fill="x",
            padx=15,
            pady=5
        )

        self.status_connection = ttk.Label(
            frame,
            text="USB / UART: Disconnected"
        )

        self.status_connection.grid(
            row=0,
            column=0,
            padx=15,
            pady=7,
            sticky="w"
        )

        self.status_oz = ttk.Label(
            frame,
            text="OZ Mode: ---"
        )

        self.status_oz.grid(
            row=0,
            column=1,
            padx=15,
            pady=7,
            sticky="w"
        )

        self.status_frequency = ttk.Label(
            frame,
            text="Frequency: --- Hz",
            font=("Segoe UI", 10, "bold")
        )

        self.status_frequency.grid(
            row=0,
            column=2,
            padx=15,
            pady=7,
            sticky="w"
        )

        self.status_amplitude = ttk.Label(
            frame,
            text="Amplitude: ---"
        )

        self.status_amplitude.grid(
            row=0,
            column=3,
            padx=15,
            pady=7,
            sticky="w"
        )

        self.status_message = ttk.Label(
            frame,
            text="Ready"
        )

        self.status_message.grid(
            row=0,
            column=4,
            padx=15,
            pady=7,
            sticky="e"
        )


    # =========================================================
    # MAIN AREA
    # =========================================================

    def build_main_area(self):

        main = tk.Frame(
            self.root,
            bg=self.bg_color
        )

        main.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=5
        )

        # -----------------------------------------------------
        # COMMAND LIBRARY
        # -----------------------------------------------------

        library_frame = ttk.LabelFrame(
            main,
            text="Command Library"
        )

        library_frame.pack(
            side="left",
            fill="both",
            padx=(0, 5)
        )

        self.command_tree = ttk.Treeview(
            library_frame,
            columns=(
                "command",
                "description"
            ),
            show="headings",
            height=18
        )

        self.command_tree.heading(
            "command",
            text="Command"
        )

        self.command_tree.heading(
            "description",
            text="Function"
        )

        self.command_tree.column(
            "command",
            width=110,
            anchor="center"
        )

        self.command_tree.column(
            "description",
            width=220
        )

        self.command_tree.pack(
            fill="both",
            expand=True,
            padx=5,
            pady=5
        )

        self.populate_command_library()

        self.command_tree.bind(
            "<Double-1>",
            self.library_command_selected
        )

        ttk.Label(
            library_frame,
            text="Double-click a command to load it.",
            font=("Segoe UI", 8)
        ).pack(
            pady=5
        )

        # -----------------------------------------------------
        # RIGHT SIDE
        # -----------------------------------------------------

        right = tk.Frame(
            main,
            bg=self.bg_color
        )

        right.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(5, 0)
        )

        self.build_quick_controls(
            right
        )

        self.build_microphone_panel(
            right
        )

        self.build_command_console(
            right
        )


    # =========================================================
    # COMMAND LIBRARY
    # =========================================================

    def populate_command_library(self):

        commands = {

            "General": [

                ("?", "List available commands"),

                ("ER?", "Query echo status"),

                ("E<n>", "Set echo"),

                ("DEV?", "Read device information"),

                ("VER?", "Read firmware version"),

                ("RST", "Reset device")
            ],

            "OZ Control": [

                ("O?", "List OZ commands"),

                ("OZ?", "Query OZ mode"),

                ("OZ-shs1", "Enable OZ mode"),

                ("OF?", "Read frequency"),

                ("OF<n>", "Set frequency"),

                ("OAMP?", "Read amplitude"),

                ("OAMP<n>", "Set amplitude")
            ]
        }

        for category, items in commands.items():

            parent = self.command_tree.insert(
                "",
                "end",
                values=(
                    category,
                    ""
                ),
                tags=(
                    "category",
                )
            )

            for command, description in items:

                self.command_tree.insert(
                    parent,
                    "end",
                    values=(
                        command,
                        description
                    )
                )

        self.command_tree.tag_configure(
            "category",
            font=(
                "Segoe UI",
                9,
                "bold"
            )
        )


    # =========================================================
    # QUICK CONTROLS
    # =========================================================

    def build_quick_controls(self, parent):

        frame = ttk.LabelFrame(
            parent,
            text="Quick Controls"
        )

        frame.pack(
            fill="x",
            pady=(0, 6)
        )

        # -----------------------------------------------------
        # FREQUENCY
        # -----------------------------------------------------

        ttk.Label(
            frame,
            text="Frequency:"
        ).grid(
            row=0,
            column=0,
            padx=8,
            pady=8
        )

        self.frequency_entry = ttk.Entry(
            frame,
            width=12
        )

        self.frequency_entry.insert(
            0,
            "500"
        )

        self.frequency_entry.grid(
            row=0,
            column=1
        )

        ttk.Label(
            frame,
            text="Hz"
        ).grid(
            row=0,
            column=2
        )

        self.frequency_set_button = ttk.Button(
            frame,
            text="SET",
            style="Success.TButton",
            command=self.set_frequency
        )

        self.frequency_set_button.grid(
            row=0,
            column=3,
            padx=5
        )

        self.frequency_read_button = ttk.Button(
            frame,
            text="READ",
            command=self.read_frequency
        )

        self.frequency_read_button.grid(
            row=0,
            column=4,
            padx=5
        )

        # -----------------------------------------------------
        # AMPLITUDE
        # -----------------------------------------------------

        ttk.Label(
            frame,
            text="Amplitude:"
        ).grid(
            row=1,
            column=0,
            padx=8,
            pady=8
        )

        self.amplitude_entry = ttk.Entry(
            frame,
            width=12
        )

        self.amplitude_entry.insert(
            0,
            "128"
        )

        self.amplitude_entry.grid(
            row=1,
            column=1
        )

        ttk.Label(
            frame,
            text="0–255"
        ).grid(
            row=1,
            column=2
        )

        self.amplitude_set_button = ttk.Button(
            frame,
            text="SET",
            command=self.set_amplitude
        )

        self.amplitude_set_button.grid(
            row=1,
            column=3,
            padx=5
        )

        self.amplitude_read_button = ttk.Button(
            frame,
            text="READ",
            command=self.read_amplitude
        )

        self.amplitude_read_button.grid(
            row=1,
            column=4,
            padx=5
        )


    # =========================================================
    # MICROPHONE / RESONANCE PANEL
    # =========================================================

    def build_microphone_panel(self, parent):

        frame = ttk.LabelFrame(
            parent,
            text="Microphone Resonance Analysis"
        )

        frame.pack(
            fill="both",
            expand=True,
            pady=(0, 6)
        )

        # =====================================================
        # MICROPHONE CONTROLS
        # =====================================================

        controls = ttk.Frame(
            frame
        )

        controls.pack(
            fill="x",
            padx=6,
            pady=5
        )

        ttk.Label(
            controls,
            text="Microphone:"
        ).grid(
            row=0,
            column=0,
            padx=4,
            pady=4,
            sticky="w"
        )

        self.mic_combo = ttk.Combobox(
            controls,
            width=32,
            state="readonly"
        )

        self.mic_combo.grid(
            row=0,
            column=1,
            padx=4,
            pady=4
        )

        ttk.Button(
            controls,
            text="Refresh",
            command=self.refresh_microphones
        ).grid(
            row=0,
            column=2,
            padx=4
        )

        self.mic_test_button = ttk.Button(
            controls,
            text="TEST MIC",
            style="Primary.TButton",
            command=self.test_microphone
        )

        self.mic_test_button.grid(
            row=0,
            column=3,
            padx=4
        )

        self.mic_level_label = ttk.Label(
            controls,
            text="Response: ---"
        )

        self.mic_level_label.grid(
            row=0,
            column=4,
            padx=10
        )

        # =====================================================
        # SCAN SETTINGS
        # =====================================================

        ttk.Label(
            controls,
            text="Start:"
        ).grid(
            row=1,
            column=0,
            padx=4,
            pady=4
        )

        self.scan_start_entry = ttk.Entry(
            controls,
            width=8
        )

        self.scan_start_entry.insert(
            0,
            "450"
        )

        self.scan_start_entry.grid(
            row=1,
            column=1,
            sticky="w",
            padx=4
        )

        ttk.Label(
            controls,
            text="Stop:"
        ).grid(
            row=1,
            column=2,
            padx=4
        )

        self.scan_stop_entry = ttk.Entry(
            controls,
            width=8
        )

        self.scan_stop_entry.insert(
            0,
            "550"
        )

        self.scan_stop_entry.grid(
            row=1,
            column=3,
            sticky="w",
            padx=4
        )

        ttk.Label(
            controls,
            text="Step:"
        ).grid(
            row=1,
            column=4,
            padx=4
        )

        self.scan_step_entry = ttk.Entry(
            controls,
            width=6
        )

        self.scan_step_entry.insert(
            0,
            "2"
        )

        self.scan_step_entry.grid(
            row=1,
            column=5,
            sticky="w",
            padx=4
        )

        # =====================================================
        # SETTLING TIME
        # =====================================================

        ttk.Label(
            controls,
            text="Settle:"
        ).grid(
            row=2,
            column=0,
            padx=4,
            pady=4
        )

        self.settle_entry = ttk.Entry(
            controls,
            width=8
        )

        self.settle_entry.insert(
            0,
            "0.30"
        )

        self.settle_entry.grid(
            row=2,
            column=1,
            sticky="w",
            padx=4
        )

        ttk.Label(
            controls,
            text="s"
        ).grid(
            row=2,
            column=2,
            sticky="w"
        )

        # =====================================================
        # MEASUREMENT TIME
        # =====================================================

        ttk.Label(
            controls,
            text="Measure:"
        ).grid(
            row=2,
            column=3,
            padx=4
        )

        self.measure_entry = ttk.Entry(
            controls,
            width=8
        )

        self.measure_entry.insert(
            0,
            "0.30"
        )

        self.measure_entry.grid(
            row=2,
            column=4,
            sticky="w",
            padx=4
        )

        ttk.Label(
            controls,
            text="s"
        ).grid(
            row=2,
            column=5,
            sticky="w"
        )

        # =====================================================
        # REPEAT MEASUREMENTS
        # =====================================================

        ttk.Label(
            controls,
            text="Average:"
        ).grid(
            row=2,
            column=6,
            padx=4
        )

        self.average_entry = ttk.Entry(
            controls,
            width=6
        )

        self.average_entry.insert(
            0,
            "1"
        )

        self.average_entry.grid(
            row=2,
            column=7,
            padx=4
        )

        ttk.Label(
            controls,
            text="times"
        ).grid(
            row=2,
            column=8
        )

        # =====================================================
        # SCAN BUTTONS
        # =====================================================

        ttk.Button(
            controls,
            text="START RESONANCE SCAN",
            style="Success.TButton",
            command=self.start_resonance_scan
        ).grid(
            row=1,
            column=6,
            columnspan=2,
            padx=8
        )

        self.stop_scan_button = ttk.Button(
            controls,
            text="STOP",
            style="Danger.TButton",
            command=self.stop_resonance_scan
        )

        self.stop_scan_button.grid(
            row=1,
            column=8,
            padx=4
        )

        # =====================================================
        # DETECTION METHOD
        # =====================================================

        ttk.Label(
            controls,
            text="Detection:"
        ).grid(
            row=3,
            column=0,
            padx=4,
            pady=4
        )

        self.detection_combo = ttk.Combobox(
            controls,
            width=20,
            state="readonly",
            values=[
                "Synchronous",
                "FFT Diagnostic"
            ]
        )

        self.detection_combo.set(
            "Synchronous"
        )

        self.detection_combo.grid(
            row=3,
            column=1,
            columnspan=2,
            padx=4,
            sticky="w"
        )

        # =====================================================
        # PLOT
        # =====================================================

        # =====================================================
        # SIDE-BY-SIDE PLOTS
        # =====================================================

        plot_container = tk.Frame(
            frame,
            bg=self.panel_color
        )

        plot_container.pack(
            fill="both",
            expand=True,
            padx=6,
            pady=(2, 6)
        )

        # -----------------------------------------------------
        # LEFT: FREQUENCY SCAN
        # -----------------------------------------------------

        scan_plot_frame = tk.Frame(
            plot_container,
            bg=self.panel_color
        )

        scan_plot_frame.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 3)
        )

        tk.Label(
            scan_plot_frame,
            text="Frequency Scan",
            bg=self.panel_color,
            fg=self.header_color,
            font=("Segoe UI", 9, "bold")
        ).pack(
            fill="x"
        )

        self.resonance_canvas = tk.Canvas(
            scan_plot_frame,
            bg="white",
            height=230,
            highlightthickness=1,
            highlightbackground="#B0BEC5"
        )

        self.resonance_canvas.pack(
            fill="both",
            expand=True
        )

        self.resonance_canvas.bind(
            "<Configure>",
            lambda event:
            self.draw_resonance_plot()
        )

        # -----------------------------------------------------
        # RIGHT: REAL-TIME VOICE SPECTRUM
        # -----------------------------------------------------

        spectrum_plot_frame = tk.Frame(
            plot_container,
            bg=self.panel_color
        )

        spectrum_plot_frame.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(3, 0)
        )

        spectrum_header = tk.Frame(
            spectrum_plot_frame,
            bg=self.panel_color
        )

        spectrum_header.pack(
            fill="x"
        )

        tk.Label(
            spectrum_header,
            text="Real-Time Voice Spectrum",
            bg=self.panel_color,
            fg=self.header_color,
            font=("Segoe UI", 9, "bold")
        ).pack(
            side="left"
        )

        self.spectrum_status_label = tk.Label(
            spectrum_header,
            text="● OFF",
            bg=self.panel_color,
            fg=self.gray,
            font=("Segoe UI", 8, "bold")
        )

        self.spectrum_status_label.pack(
            side="right",
            padx=4
        )

        self.spectrum_canvas = tk.Canvas(
            spectrum_plot_frame,
            bg="white",
            height=230,
            highlightthickness=1,
            highlightbackground="#B0BEC5"
        )

        self.spectrum_canvas.pack(
            fill="both",
            expand=True
        )

        self.spectrum_canvas.bind(
            "<Configure>",
            lambda event:
            self.draw_spectrum_plot()
        )

        spectrum_controls = ttk.Frame(
            spectrum_plot_frame
        )

        spectrum_controls.pack(
            fill="x",
            pady=(3, 0)
        )

        self.spectrum_button = ttk.Button(
            spectrum_controls,
            text="START LIVE SPECTRUM",
            style="Primary.TButton",
            command=self.toggle_live_spectrum
        )

        self.spectrum_button.pack(
            side="left",
            padx=4
        )

        self.spectrum_frequency_label = ttk.Label(
            spectrum_controls,
            text="Peak: --- Hz"
        )

        self.spectrum_frequency_label.pack(
            side="left",
            padx=8
        )

        ttk.Label(
            spectrum_controls,
            text="Linear 0–10 kHz"
        ).pack(
            side="right",
            padx=4
        )

        self.draw_spectrum_plot()

        # =====================================================
        # RESULTS
        # =====================================================

        result_frame = ttk.Frame(
            frame
        )

        result_frame.pack(
            fill="x",
            padx=8,
            pady=3
        )

        self.resonance_frequency_label = ttk.Label(
            result_frame,
            text="Resonance: --- Hz",
            font=(
                "Segoe UI",
                11,
                "bold"
            )
        )

        self.resonance_frequency_label.pack(
            side="left",
            padx=10
        )

        self.resonance_snr_label = ttk.Label(
            result_frame,
            text="SNR: --- dB"
        )

        self.resonance_snr_label.pack(
            side="left",
            padx=10
        )

        self.resonance_response_label = ttk.Label(
            result_frame,
            text="Response: ---"
        )

        self.resonance_response_label.pack(
            side="left",
            padx=10
        )

        # =====================================================
        # STATUS
        # =====================================================

        self.resonance_status = ttk.Label(
            frame,
            text=(
                "Select a microphone and start a resonance scan."
            ),
            font=(
                "Segoe UI",
                9
            )
        )

        self.resonance_status.pack(
            fill="x",
            padx=8,
            pady=(0, 5)
        )

        self.refresh_microphones()



    # =========================================================
    # REAL-TIME VOICE SPECTRUM ANALYZER
    # =========================================================

    def toggle_live_spectrum(self):

        if self.spectrum_running:
            self.stop_live_spectrum()
        else:
            self.start_live_spectrum()

    def start_live_spectrum(self):

        if not AUDIO_AVAILABLE:

            messagebox.showerror(
                "Microphone unavailable",
                "Install:\n\n"
                "python -m pip install numpy sounddevice"
            )

            return

        if self.scan_running:

            messagebox.showwarning(
                "Resonance scan running",
                "Stop the resonance scan before "
                "starting the live spectrum."
            )

            return

        device_index = (
            self.get_selected_microphone()
        )

        if device_index is None:

            messagebox.showwarning(
                "No microphone",
                "Select a microphone first."
            )

            return

        try:

            samplerate = (
                self.get_microphone_samplerate(
                    device_index
                )
            )

            self.spectrum_samplerate = samplerate

            with self.spectrum_lock:

                self.spectrum_buffer[:] = 0.0

            self.spectrum_peak_frequency = 0.0
            self.spectrum_peak_level = -100.0

            self.spectrum_running = True

            self.spectrum_stream = sd.InputStream(
                samplerate=samplerate,
                channels=1,
                blocksize=1024,
                dtype="float32",
                device=device_index,
                callback=self._spectrum_audio_callback
            )

            self.spectrum_stream.start()

            self.spectrum_button.config(
                text="STOP LIVE SPECTRUM",
                style="Danger.TButton"
            )

            self.spectrum_status_label.config(
                text="● LIVE",
                fg=self.green
            )

            self.resonance_status.config(
                text=(
                    "Live spectrum running — "
                    "speak into the selected microphone."
                )
            )

            self._schedule_spectrum_update()

        except Exception as e:

            self.spectrum_running = False
            self.spectrum_stream = None

            self.spectrum_button.config(
                text="START LIVE SPECTRUM",
                style="Primary.TButton"
            )

            self.spectrum_status_label.config(
                text="● OFF",
                fg=self.gray
            )

            messagebox.showerror(
                "Live spectrum error",
                str(e)
            )

    def stop_live_spectrum(self):

        self.spectrum_running = False

        if self.spectrum_update_job is not None:

            try:
                self.root.after_cancel(
                    self.spectrum_update_job
                )
            except Exception:
                pass

            self.spectrum_update_job = None

        if self.spectrum_stream is not None:

            try:
                self.spectrum_stream.stop()
            except Exception:
                pass

            try:
                self.spectrum_stream.close()
            except Exception:
                pass

            self.spectrum_stream = None

        self.spectrum_button.config(
            text="START LIVE SPECTRUM",
            style="Primary.TButton"
        )

        self.spectrum_status_label.config(
            text="● OFF",
            fg=self.gray
        )

    def _spectrum_audio_callback(
        self,
        indata,
        frames,
        time_info,
        status
    ):

        samples = np.asarray(
            indata[:, 0],
            dtype=np.float32
        )

        with self.spectrum_lock:

            n = len(samples)

            if n >= self.spectrum_buffer_size:

                self.spectrum_buffer[:] = (
                    samples[-self.spectrum_buffer_size:]
                )

            else:

                self.spectrum_buffer[:-n] = (
                    self.spectrum_buffer[n:]
                )

                self.spectrum_buffer[-n:] = samples

    def _schedule_spectrum_update(self):

        if not self.spectrum_running:
            return

        self.update_live_spectrum()

        self.spectrum_update_job = self.root.after(
            33,
            self._schedule_spectrum_update
        )

    def update_live_spectrum(self):

        if not self.spectrum_running:
            return

        with self.spectrum_lock:
            signal = self.spectrum_buffer.copy()

        signal = signal.astype(
            np.float64,
            copy=False
        )

        signal -= np.mean(signal)

        window = np.hanning(
            len(signal)
        )

        spectrum = np.fft.rfft(
            signal * window
        )

        frequencies = np.fft.rfftfreq(
            len(signal),
            1.0 / self.spectrum_samplerate
        )

        magnitude = (
            np.abs(spectrum)
            / max(
                np.sum(window) / 2.0,
                1e-12
            )
        )

        magnitude_db = (
            20.0
            * np.log10(
                np.maximum(
                    magnitude,
                    1e-10
                )
            )
        )

        mask = (
            (frequencies >= 0.0)
            &
            (frequencies <= 1000.0)
        )

        plot_frequencies = frequencies[mask]
        plot_magnitude = magnitude_db[mask]

        peak_mask = (
            plot_frequencies >= 20.0
        )

        if np.any(peak_mask):

            peak_freqs = (
                plot_frequencies[peak_mask]
            )

            peak_levels = (
                plot_magnitude[peak_mask]
            )

            peak_index = int(
                np.argmax(peak_levels)
            )

            self.spectrum_peak_frequency = float(
                peak_freqs[peak_index]
            )

            self.spectrum_peak_level = float(
                peak_levels[peak_index]
            )

            self.spectrum_frequency_label.config(
                text=(
                    f"Peak: "
                    f"{self.spectrum_peak_frequency:.1f} Hz"
                )
            )

        self._spectrum_plot_frequencies = (
            plot_frequencies
        )

        self._spectrum_plot_magnitude = (
            plot_magnitude
        )

        self.draw_spectrum_plot()

    def draw_spectrum_plot(self):

        canvas = self.spectrum_canvas

        canvas.delete("all")

        width = max(
            canvas.winfo_width(),
            400
        )

        height = max(
            canvas.winfo_height(),
            180
        )

        left = 55
        right = 15
        top = 18
        bottom = 38

        plot_w = max(
            width - left - right,
            10
        )

        plot_h = max(
            height - top - bottom,
            10
        )

        # -----------------------------------------------------
        # LINEAR FREQUENCY GRID: 0–10 kHz
        # -----------------------------------------------------

        for frequency in range(
            0,
            10001,
            1000
        ):

            x = (
                left
                + frequency / 1000.0
                * plot_w
            )

            canvas.create_line(
                x,
                top,
                x,
                height - bottom,
                fill="#ECEFF1"
            )

            label = (
                f"{frequency / 1000:g}k"
                if frequency >= 1000
                else "0"
            )

            canvas.create_text(
                x,
                height - bottom + 14,
                text=label,
                fill="#607D8B",
                font=("Segoe UI", 7)
            )

        # -----------------------------------------------------
        # Y AXIS: -100 TO 0 dBFS
        # -----------------------------------------------------

        for db in range(
            -100,
            1,
            20
        ):

            y = (
                height
                - bottom
                - (
                    (db + 100.0) / 100.0
                )
                * plot_h
            )

            canvas.create_line(
                left,
                y,
                width - right,
                y,
                fill="#E0E0E0"
            )

            canvas.create_text(
                left - 7,
                y,
                text=str(db),
                anchor="e",
                fill="#607D8B",
                font=("Segoe UI", 7)
            )

        # Main axes.
        canvas.create_line(
            left,
            top,
            left,
            height - bottom,
            fill="#455A64"
        )

        canvas.create_line(
            left,
            height - bottom,
            width - right,
            height - bottom,
            fill="#455A64"
        )

        canvas.create_text(
            8,
            top,
            text="dBFS",
            anchor="w",
            fill="#263238",
            font=("Segoe UI", 8)
        )

        canvas.create_text(
            width - right,
            height - 10,
            text="Frequency (Hz)",
            anchor="e",
            fill="#607D8B",
            font=("Segoe UI", 8)
        )

        frequencies = getattr(
            self,
            "_spectrum_plot_frequencies",
            None
        )

        magnitude = getattr(
            self,
            "_spectrum_plot_magnitude",
            None
        )

        if frequencies is None or magnitude is None:

            canvas.create_text(
                width / 2,
                height / 2,
                text=(
                    "Press START LIVE SPECTRUM "
                    "and speak into the microphone"
                ),
                fill="#78909C",
                font=("Segoe UI", 9)
            )

            return

        # -----------------------------------------------------
        # SPECTRUM CURVE
        # -----------------------------------------------------

        points = []

        for frequency, db in zip(
            frequencies,
            magnitude
        ):

            db = max(
                -100.0,
                min(
                    0.0,
                    float(db)
                )
            )

            px = (
                left
                + float(frequency)
                / 1000.0
                * plot_w
            )

            py = (
                height
                - bottom
                - (
                    (db + 100.0) / 100.0
                )
                * plot_h
            )

            points.extend(
                [px, py]
            )

        if len(points) >= 4:

            canvas.create_line(
                *points,
                fill=self.plot_blue,
                width=2
            )

        # -----------------------------------------------------
        # DOMINANT FREQUENCY MARKER
        # -----------------------------------------------------

        peak_frequency = (
            self.spectrum_peak_frequency
        )

        peak_level = (
            self.spectrum_peak_level
        )

        if peak_frequency > 0:

            peak_db = max(
                -100.0,
                min(
                    0.0,
                    peak_level
                )
            )

            px = (
                left
                + peak_frequency
                / 1000.0
                * plot_w
            )

            py = (
                height
                - bottom
                - (
                    (peak_db + 100.0) / 100.0
                )
                * plot_h
            )

            canvas.create_oval(
                px - 4,
                py - 4,
                px + 4,
                py + 4,
                fill=self.yellow,
                outline=self.plot_red,
                width=2
            )

            canvas.create_text(
                px,
                max(
                    top + 10,
                    py - 13
                ),
                text=(
                    f"{peak_frequency:.1f} Hz"
                ),
                fill=self.plot_red,
                font=(
                    "Segoe UI",
                    8,
                    "bold"
                )
            )

    # =========================================================
    # MICROPHONE LIST
    # =========================================================

    def refresh_microphones(self):

        if not AUDIO_AVAILABLE:

            self.mic_combo["values"] = [
                "Audio packages not installed"
            ]

            self.mic_combo.current(
                0
            )

            self.mic_level_label.config(
                text="Install numpy + sounddevice"
            )

            self.resonance_status.config(
                text=(
                    "Install with: "
                    "python -m pip install numpy sounddevice"
                )
            )

            return

        try:

            devices = sd.query_devices()

            self.mic_devices = []

            names = []

            for index, device in enumerate(devices):

                if device["max_input_channels"] > 0:

                    name = (
                        f"{index}: {device['name']}"
                    )

                    names.append(
                        name
                    )

                    self.mic_devices.append(
                        index
                    )

            self.mic_combo["values"] = names

            if names:

                try:

                    default_input = (
                        sd.default.device[0]
                    )

                    if default_input in self.mic_devices:

                        self.mic_combo.current(
                            self.mic_devices.index(
                                default_input
                            )
                        )

                    else:

                        self.mic_combo.current(
                            0
                        )

                except Exception:

                    self.mic_combo.current(
                        0
                    )

                self.resonance_status.config(
                    text=(
                        "Microphone ready. Keep its position fixed "
                        "during the resonance scan."
                    )
                )

            else:

                self.mic_combo["values"] = [
                    "No input microphone found"
                ]

                self.mic_combo.current(
                    0
                )

                self.resonance_status.config(
                    text=(
                        "No microphone input device detected."
                    )
                )

        except Exception as e:

            self.log(
                f"Microphone detection error: {e}"
            )

            self.resonance_status.config(
                text=f"Microphone error: {e}"
            )


    # =========================================================
    # SELECTED MICROPHONE
    # =========================================================

    def get_selected_microphone(self):

        if not AUDIO_AVAILABLE:

            return None

        selection = (
            self.mic_combo.get()
        )

        match = re.match(
            r"(\d+):",
            selection
        )

        if not match:

            return None

        return int(
            match.group(1)
        )


    # =========================================================
    # GET MICROPHONE SAMPLE RATE
    # =========================================================

    def get_microphone_samplerate(
        self,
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


    # =========================================================
    # SYNCHRONOUS DETECTION
    #
    # This is now the PRIMARY resonance detector.
    #
    # It measures how strongly the microphone signal contains
    # the exact frequency being tested.
    # =========================================================

    def measure_synchronous_response(
        self,
        target_frequency,
        duration,
        device_index=None
    ):

        if not AUDIO_AVAILABLE:

            raise RuntimeError(
                "numpy and sounddevice are required."
            )

        if device_index is None:

            device_index = (
                self.get_selected_microphone()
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
            self.get_microphone_samplerate(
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


    # =========================================================
    # FFT DIAGNOSTIC
    #
    # This is NOT the primary resonance detector.
    #
    # It is useful for seeing the complete spectrum.
    # =========================================================

    def measure_fft_response(
        self,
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

            device_index = (
                self.get_selected_microphone()
            )

        if device_index is None:

            raise RuntimeError(
                "Please select a microphone."
            )

        samplerate = (
            self.get_microphone_samplerate(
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


    # =========================================================
    # SINGLE MICROPHONE TEST
    # =========================================================

    def test_microphone(self):

        if self.mic_running or self.scan_running:

            return

        if not AUDIO_AVAILABLE:

            messagebox.showerror(
                "Microphone unavailable",
                "Install:\n\n"
                "python -m pip install numpy sounddevice"
            )

            return

        try:

            frequency = float(
                self.frequency_entry
                .get()
                .strip()
            )

        except ValueError:

            messagebox.showerror(
                "Invalid frequency",
                "Enter a valid frequency."
            )

            return

        device_index = (
            self.get_selected_microphone()
        )

        if device_index is None:

            messagebox.showwarning(
                "No microphone",
                "Select a microphone first."
            )

            return

        try:

            duration = float(
                self.measure_entry
                .get()
                .strip()
            )

            if duration <= 0:

                raise ValueError

        except ValueError:

            duration = 0.30

        self.mic_running = True

        self.mic_test_button.config(
            state="disabled"
        )

        self.resonance_status.config(
            text=(
                f"Listening at "
                f"{frequency:.1f} Hz..."
            )
        )

        threading.Thread(
            target=self._microphone_test_worker,
            args=(
                frequency,
                duration,
                device_index
            ),
            daemon=True
        ).start()


    # =========================================================
    # MICROPHONE TEST WORKER
    # =========================================================

    def _microphone_test_worker(
        self,
        frequency,
        duration,
        device_index
    ):

        try:

            result = (
                self.measure_synchronous_response(
                    frequency,
                    duration,
                    device_index
                )
            )

            self.root.after(
                0,
                self._microphone_test_finished,
                frequency,
                result
            )

        except Exception as e:

            self.root.after(
                0,
                self._microphone_test_failed,
                str(e)
            )


    # =========================================================
    # MICROPHONE TEST FINISHED
    # =========================================================

    def _microphone_test_finished(
        self,
        frequency,
        result
    ):

        self.mic_running = False

        self.mic_test_button.config(
            state="normal"
        )

        response = result[
            "response"
        ]

        snr = result[
            "snr"
        ]

        self.mic_level_label.config(
            text=(
                f"Response: "
                f"{response:.5f}"
            )
        )

        self.resonance_response_label.config(
            text=(
                f"Response: "
                f"{response:.5f}"
            )
        )

        self.resonance_snr_label.config(
            text=(
                f"SNR: "
                f"{snr:.1f} dB"
            )
        )

        self.resonance_status.config(
            text=(
                f"{frequency:.1f} Hz | "
                f"Response = {response:.5f} | "
                f"Noise = {result['noise']:.5f} | "
                f"SNR = {snr:.1f} dB"
            )
        )

        self.log(
            f"SYNC TEST: "
            f"{frequency:.1f} Hz | "
            f"Response={response:.6f} | "
            f"SNR={snr:.1f} dB"
        )


    # =========================================================
    # MICROPHONE TEST FAILED
    # =========================================================

    def _microphone_test_failed(
        self,
        error
    ):

        self.mic_running = False

        self.mic_test_button.config(
            state="normal"
        )

        self.resonance_status.config(
            text=(
                f"Microphone error: "
                f"{error}"
            )
        )

        self.log(
            f"Microphone error: {error}"
        )


    # =========================================================
    # START RESONANCE SCAN
    # =========================================================

    def start_resonance_scan(self):

        if self.scan_running:

            return

        if self.mic_running:

            return

        if not AUDIO_AVAILABLE:

            messagebox.showerror(
                "Microphone unavailable",
                "Install:\n\n"
                "python -m pip install numpy sounddevice"
            )

            return

        if (
            self.ser is None
            or not self.ser.is_open
        ):

            messagebox.showwarning(
                "Not connected",
                "Connect to the de-speckler first."
            )

            return

        device_index = (
            self.get_selected_microphone()
        )

        if device_index is None:

            messagebox.showwarning(
                "No microphone",
                "Select a microphone first."
            )

            return

        try:

            start = float(
                self.scan_start_entry
                .get()
            )

            stop = float(
                self.scan_stop_entry
                .get()
            )

            step = float(
                self.scan_step_entry
                .get()
            )

            settle_time = float(
                self.settle_entry
                .get()
            )

            measure_time = float(
                self.measure_entry
                .get()
            )

            averages = int(
                self.average_entry
                .get()
            )

            if (
                step <= 0
                or stop <= start
                or settle_time < 0
                or measure_time <= 0
                or averages < 1
            ):

                raise ValueError

        except ValueError:

            messagebox.showerror(
                "Invalid scan settings",
                "Check start, stop, step, "
                "settling time, measurement time "
                "and averaging."
            )

            return

        # -----------------------------------------------------
        # Recommended initial range
        # -----------------------------------------------------

        if (
            start < 100
            or stop > 1000
        ):

            messagebox.showerror(
                "Invalid scan range",
                "Use a frequency range from "
                "100 to 1000 Hz."
            )

            return

        # -----------------------------------------------------
        # Start scan
        # -----------------------------------------------------

        self._spectrum_restart_after_scan = (
            self.spectrum_running
        )

        if self.spectrum_running:
            self.stop_live_spectrum()

        self.scan_running = True

        self.scan_results = []

        self.resonance_canvas.delete(
            "all"
        )

        self.resonance_frequency_label.config(
            text="Resonance: --- Hz"
        )

        self.resonance_response_label.config(
            text="Response: ---"
        )

        self.resonance_snr_label.config(
            text="SNR: --- dB"
        )

        self.resonance_status.config(
            text=(
                f"Scanning "
                f"{start:g}–{stop:g} Hz..."
            )
        )

        self.bottom_status.config(
            text="Resonance scan running..."
        )

        self.log(
            "========================================"
        )

        self.log(
            "STARTING RESONANCE SCAN"
        )

        self.log(
            f"Range: {start:g}–{stop:g} Hz"
        )

        self.log(
            f"Step: {step:g} Hz"
        )

        self.log(
            f"Settling: {settle_time:.3f} s"
        )

        self.log(
            f"Measurement: {measure_time:.3f} s"
        )

        self.log(
            f"Averages: {averages}"
        )

        threading.Thread(
            target=self._resonance_scan_worker,
            args=(
                start,
                stop,
                step,
                settle_time,
                measure_time,
                averages,
                device_index
            ),
            daemon=True
        ).start()


    # =========================================================
    # STOP RESONANCE SCAN
    # =========================================================

    def stop_resonance_scan(self):

        if not self.scan_running:

            return

        self.scan_running = False

        self.resonance_status.config(
            text="Scan stopped by user."
        )

        self.bottom_status.config(
            text="Resonance scan stopped"
        )

        self.log(
            "Resonance scan stopped."
        )

        if getattr(
            self,
            "_spectrum_restart_after_scan",
            False
        ):
            self._spectrum_restart_after_scan = False
            self.root.after(
                250,
                self.start_live_spectrum
            )


    # =========================================================
    # RESONANCE SCAN WORKER
    # =========================================================

    def _resonance_scan_worker(
        self,
        start,
        stop,
        step,
        settle_time,
        measure_time,
        averages,
        device_index
    ):

        frequencies = np.arange(
            start,
            stop + step * 0.5,
            step
        )

        results = []

        try:

            for frequency in frequencies:

                if not self.scan_running:

                    break

                frequency_int = int(
                    round(
                        float(frequency)
                    )
                )

                # -------------------------------------------------
                # SEND FREQUENCY TO STM32
                # -------------------------------------------------

                with self.serial_lock:

                    if (
                        self.ser is None
                        or not self.ser.is_open
                    ):

                        raise RuntimeError(
                            "Serial connection was lost."
                        )

                    self.ser.reset_input_buffer()

                    command = (
                        f"OF{frequency_int}\r\n"
                    )

                    self.ser.write(
                        command.encode(
                            "ascii"
                        )
                    )

                    self.ser.flush()

                # -------------------------------------------------
                # SETTLING TIME
                # -------------------------------------------------

                if settle_time > 0:

                    time.sleep(
                        settle_time
                    )

                if not self.scan_running:

                    break

                # -------------------------------------------------
                # MEASURE RESPONSE
                # -------------------------------------------------

                response_values = []

                snr_values = []

                noise_values = []

                samplerate = None

                for _ in range(
                    averages
                ):

                    if not self.scan_running:

                        break

                    result = (
                        self.measure_synchronous_response(
                            frequency_int,
                            measure_time,
                            device_index
                        )
                    )

                    response_values.append(
                        result["response"]
                    )

                    snr_values.append(
                        result["snr"]
                    )

                    noise_values.append(
                        result["noise"]
                    )

                    samplerate = (
                        result["samplerate"]
                    )

                if not response_values:

                    break

                # -------------------------------------------------
                # AVERAGE
                # -------------------------------------------------

                response = float(
                    np.mean(
                        response_values
                    )
                )

                snr = float(
                    np.mean(
                        snr_values
                    )
                )

                noise = float(
                    np.mean(
                        noise_values
                    )
                )

                results.append(
                    {
                        "frequency":
                            float(frequency_int),

                        "response":
                            response,

                        "snr":
                            snr,

                        "noise":
                            noise,

                        "samplerate":
                            samplerate
                    }
                )

                self.root.after(
                    0,
                    self._update_scan_progress,
                    frequency_int,
                    response,
                    snr,
                    results.copy()
                )

            self.root.after(
                0,
                self._resonance_scan_finished,
                results
            )

        except Exception as e:

            self.root.after(
                0,
                self._resonance_scan_failed,
                str(e)
            )


    # =========================================================
    # UPDATE SCAN PROGRESS
    # =========================================================

    def _update_scan_progress(
        self,
        frequency,
        response,
        snr,
        results
    ):

        if not self.scan_running:

            return

        self.scan_results = results

        self.mic_level_label.config(
            text=(
                f"Response: "
                f"{response:.5f}"
            )
        )

        self.resonance_response_label.config(
            text=(
                f"Response: "
                f"{response:.5f}"
            )
        )

        self.resonance_snr_label.config(
            text=(
                f"SNR: "
                f"{snr:.1f} dB"
            )
        )

        self.resonance_status.config(
            text=(
                f"Scanning: "
                f"{frequency:.0f} Hz | "
                f"Response = "
                f"{response:.5f} | "
                f"SNR = "
                f"{snr:.1f} dB"
            )
        )

        self.draw_resonance_plot()


    # =========================================================
    # SCAN FINISHED
    # =========================================================

    def _resonance_scan_finished(
        self,
        results
    ):

        self.scan_running = False

        self.scan_results = results

        if not results:

            self.resonance_status.config(
                text="No scan data collected."
            )

            self.bottom_status.config(
                text="No scan data"
            )

            return

        # -----------------------------------------------------
        # FIND MAXIMUM RESPONSE
        # -----------------------------------------------------

        peak = max(
            results,
            key=lambda item:
            item["response"]
        )

        peak_frequency = (
            peak["frequency"]
        )

        peak_response = (
            peak["response"]
        )

        peak_snr = (
            peak["snr"]
        )

        # -----------------------------------------------------
        # UPDATE GUI
        # -----------------------------------------------------

        self.resonance_frequency_label.config(
            text=(
                f"Resonance: "
                f"{peak_frequency:.0f} Hz"
            )
        )

        self.resonance_response_label.config(
            text=(
                f"Response: "
                f"{peak_response:.5f}"
            )
        )

        self.resonance_snr_label.config(
            text=(
                f"SNR: "
                f"{peak_snr:.1f} dB"
            )
        )

        self.resonance_status.config(
            text=(
                f"SCAN COMPLETE — "
                f"strongest response = "
                f"{peak_frequency:.0f} Hz | "
                f"Response = "
                f"{peak_response:.5f} | "
                f"SNR = "
                f"{peak_snr:.1f} dB"
            )
        )

        self.bottom_status.config(
            text=(
                f"Resonance candidate: "
                f"{peak_frequency:.0f} Hz"
            )
        )

        self.log(
            "========================================"
        )

        self.log(
            "RESONANCE SCAN COMPLETE"
        )

        self.log(
            f"Resonance candidate: "
            f"{peak_frequency:.0f} Hz"
        )

        self.log(
            f"Peak response: "
            f"{peak_response:.6f}"
        )

        self.log(
            f"SNR: "
            f"{peak_snr:.2f} dB"
        )

        self.log(
            "========================================"
        )

        self.draw_resonance_plot()

        if getattr(
            self,
            "_spectrum_restart_after_scan",
            False
        ):
            self._spectrum_restart_after_scan = False
            self.root.after(
                250,
                self.start_live_spectrum
            )

        # -----------------------------------------------------
        # PUT RESONANCE INTO FREQUENCY BOX
        # -----------------------------------------------------

        self.frequency_entry.delete(
            0,
            tk.END
        )

        self.frequency_entry.insert(
            0,
            str(
                int(
                    round(
                        peak_frequency
                    )
                )
            )


        )


    # =========================================================
    # SCAN FAILED
    # =========================================================

    def _resonance_scan_failed(
        self,
        error
    ):

        self.scan_running = False

        self.resonance_status.config(
            text=f"Scan error: {error}"
        )

        self.bottom_status.config(
            text="Resonance scan error"
        )

        self.log(
            f"Resonance scan error: {error}"
        )

        if getattr(
            self,
            "_spectrum_restart_after_scan",
            False
        ):
            self._spectrum_restart_after_scan = False
            self.root.after(
                250,
                self.start_live_spectrum
            )


    # =========================================================
    # DRAW RESONANCE PLOT
    # =========================================================

    def draw_resonance_plot(self):

        canvas = (
            self.resonance_canvas
        )

        canvas.delete(
            "all"
        )

        width = max(
            canvas.winfo_width(),
            400
        )

        height = max(
            canvas.winfo_height(),
            180
        )

        left = 60

        right = 25

        top = 20

        bottom = 40

        plot_w = max(
            width - left - right,
            10
        )

        plot_h = max(
            height - top - bottom,
            10
        )

        # -----------------------------------------------------
        # AXES
        # -----------------------------------------------------

        canvas.create_line(
            left,
            top,
            left,
            height - bottom,
            fill="#455A64"
        )

        canvas.create_line(
            left,
            height - bottom,
            width - right,
            height - bottom,
            fill="#455A64"
        )

        canvas.create_text(
            10,
            top,
            text="Response",
            anchor="w",
            fill="#263238",
            font=(
                "Segoe UI",
                8
            )
        )

        if not self.scan_results:

            canvas.create_text(
                width / 2,
                height / 2,
                text=(
                    "Resonance scan data "
                    "will appear here"
                ),
                fill="#78909C",
                font=(
                    "Segoe UI",
                    10
                )
            )

            return

        xs = [
            item["frequency"]
            for item in self.scan_results
        ]

        ys = [
            item["response"]
            for item in self.scan_results
        ]

        xmin = min(xs)

        xmax = max(xs)

        if xmax == xmin:

            xmax = xmin + 1

        ymax = max(ys)

        if ymax <= 0:

            ymax = 1.0

        # -----------------------------------------------------
        # GRID
        # -----------------------------------------------------

        for i in range(5):

            y = (
                height
                - bottom
                - i
                * plot_h
                / 4
            )

            canvas.create_line(
                left,
                y,
                width - right,
                y,
                fill="#E0E0E0"
            )

            canvas.create_text(
                left - 7,
                y,
                text=(
                    f"{ymax * i / 4:.2g}"
                ),
                anchor="e",
                fill="#607D8B",
                font=(
                    "Segoe UI",
                    7
                )
            )

        # -----------------------------------------------------
        # CURVE
        # -----------------------------------------------------

        points = []

        for x, y in zip(xs, ys):

            px = (
                left
                +
                (
                    x - xmin
                )
                /
                (
                    xmax - xmin
                )
                *
                plot_w
            )

            py = (
                height
                -
                bottom
                -
                (
                    y / ymax
                )
                *
                plot_h
            )

            points.extend(
                [
                    px,
                    py
                ]
            )

        if len(points) >= 4:

            canvas.create_line(
                *points,
                fill=self.plot_blue,
                width=2,
                smooth=False
            )

        # -----------------------------------------------------
        # DATA POINTS
        # -----------------------------------------------------

        for x, y in zip(
            xs,
            ys
        ):

            px = (
                left
                +
                (
                    x - xmin
                )
                /
                (
                    xmax - xmin
                )
                *
                plot_w
            )

            py = (
                height
                -
                bottom
                -
                (
                    y / ymax
                )
                *
                plot_h
            )

            canvas.create_oval(
                px - 2,
                py - 2,
                px + 2,
                py + 2,
                fill=self.plot_blue,
                outline=""
            )

        # -----------------------------------------------------
        # PEAK
        # -----------------------------------------------------

        peak = max(
            self.scan_results,
            key=lambda item:
            item["response"]
        )

        peak_x = peak[
            "frequency"
        ]

        peak_y = peak[
            "response"
        ]

        px = (
            left
            +
            (
                peak_x - xmin
            )
            /
            (
                xmax - xmin
            )
            *
            plot_w
        )

        py = (
            height
            -
            bottom
            -
            (
                peak_y / ymax
            )
            *
            plot_h
        )

        canvas.create_oval(
            px - 6,
            py - 6,
            px + 6,
            py + 6,
            fill=self.yellow,
            outline=self.plot_red,
            width=2
        )

        canvas.create_text(
            px,
            py - 15,
            text=(
                f"{peak_x:.0f} Hz"
            ),
            fill=self.plot_red,
            font=(
                "Segoe UI",
                9,
                "bold"
            )
        )

        # -----------------------------------------------------
        # X AXIS LABELS
        # -----------------------------------------------------

        canvas.create_text(
            left,
            height - 15,
            text=f"{xmin:.0f} Hz",
            anchor="w",
            fill="#607D8B",
            font=(
                "Segoe UI",
                8
            )
        )

        canvas.create_text(
            width - right,
            height - 15,
            text=f"{xmax:.0f} Hz",
            anchor="e",
            fill="#607D8B",
            font=(
                "Segoe UI",
                8
            )
        )


    # =========================================================
    # COMMAND CONSOLE
    # =========================================================

    def build_command_console(
        self,
        parent
    ):

        frame = ttk.LabelFrame(
            parent,
            text="Command Console"
        )

        frame.pack(
            fill="both",
            expand=True
        )

        # -----------------------------------------------------
        # COMMAND ENTRY
        # -----------------------------------------------------

        entry_frame = ttk.Frame(
            frame
        )

        entry_frame.pack(
            fill="x",
            padx=5,
            pady=5
        )

        ttk.Label(
            entry_frame,
            text="Command:"
        ).pack(
            side="left",
            padx=5
        )

        self.command_entry = ttk.Entry(
            entry_frame
        )

        self.command_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=5
        )

        self.command_entry.bind(
            "<Return>",
            lambda event:
            self.send_manual_command()
        )

        self.send_button = ttk.Button(
            entry_frame,
            text="SEND",
            style="Primary.TButton",
            command=self.send_manual_command
        )

        self.send_button.pack(
            side="left",
            padx=5
        )

        # -----------------------------------------------------
        # HISTORY
        # -----------------------------------------------------

        history_frame = ttk.Frame(
            frame
        )

        history_frame.pack(
            fill="x",
            padx=5
        )

        ttk.Label(
            history_frame,
            text="History:"
        ).pack(
            side="left",
            padx=5
        )

        self.history_combo = ttk.Combobox(
            history_frame
        )

        self.history_combo.pack(
            side="left",
            fill="x",
            expand=True,
            padx=5
        )

        self.history_combo.bind(
            "<<ComboboxSelected>>",
            self.load_history
        )

        # -----------------------------------------------------
        # CONSOLE
        # -----------------------------------------------------

        console_frame = tk.Frame(
            frame,
            bg="#17202A"
        )

        console_frame.pack(
            fill="both",
            expand=True,
            padx=5,
            pady=5
        )

        self.console = tk.Text(
            console_frame,
            bg="#17202A",
            fg="#E8F5E9",
            insertbackground="white",
            font=(
                "Consolas",
                9
            ),
            relief="flat",
            wrap="word"
        )

        self.console.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            console_frame,
            orient="vertical",
            command=self.console.yview
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.console.configure(
            yscrollcommand=scrollbar.set
        )

        # -----------------------------------------------------
        # LOG BUTTONS
        # -----------------------------------------------------

        button_frame = ttk.Frame(
            frame
        )

        button_frame.pack(
            fill="x",
            padx=5,
            pady=5
        )

        ttk.Button(
            button_frame,
            text="CLEAR",
            command=self.clear_log
        ).pack(
            side="left"
        )

        ttk.Button(
            button_frame,
            text="SAVE LOG",
            command=self.save_log
        ).pack(
            side="left",
            padx=5
        )

        ttk.Button(
            button_frame,
            text="DEVICE INFO",
            command=self.device_info
        ).pack(
            side="right"
        )


    # =========================================================
    # BOTTOM BAR
    # =========================================================

    def build_bottom_bar(
        self
    ):

        frame = tk.Frame(
            self.root,
            bg=self.header_color,
            height=30
        )

        frame.pack(
            fill="x"
        )

        frame.pack_propagate(
            False
        )

        self.bottom_status = tk.Label(
            frame,
            text="Ready",
            bg=self.header_color,
            fg="white",
            font=(
                "Segoe UI",
                9
            )
        )

        self.bottom_status.pack(
            side="left",
            padx=15
        )

        self.clock_label = tk.Label(
            frame,
            text="",
            bg=self.header_color,
            fg="#DDEEFF",
            font=(
                "Segoe UI",
                9
            )
        )

        self.clock_label.pack(
            side="right",
            padx=15
        )

        self.update_clock()


    # =========================================================
    # CLOCK
    # =========================================================

    def update_clock(self):

        self.clock_label.config(
            text=time.strftime(
                "%H:%M:%S"
            )
        )

        self.root.after(
            1000,
            self.update_clock
        )


    # =========================================================
    # LOG
    # =========================================================

    def log(
        self,
        message
    ):

        timestamp = time.strftime(
            "%H:%M:%S"
        )

        if hasattr(
            self,
            "console"
        ):

            self.console.insert(
                tk.END,
                f"[{timestamp}] "
                f"{message}\n"
            )

            self.console.see(
                tk.END
            )


    # =========================================================
    # REFRESH COM PORTS
    # =========================================================

    def refresh_ports(
        self
    ):

        ports = list(
            serial.tools.list_ports.comports()
        )

        port_names = []

        for port in ports:

            port_names.append(
                port.device
            )

            self.log(
                f"Detected "
                f"{port.device} - "
                f"{port.description}"
            )

        self.port_combo["values"] = (
            port_names
        )

        if not port_names:

            self.log(
                "No COM ports detected."
            )

            return

        # -----------------------------------------------------
        # PREFER SILICON LABS CP210x
        # -----------------------------------------------------

        for port in ports:

            description = (
                port.description.lower()
            )

            if (
                "cp210" in description
                or
                "silicon labs"
                in description
            ):

                self.port_combo.set(
                    port.device
                )

                self.log(
                    f"CP210x device selected: "
                    f"{port.device}"
                )

                return

        self.port_combo.current(
            0
        )


    # =========================================================
    # CONNECT
    # =========================================================

    def connect(
        self
    ):

        if (
            self.ser is not None
            and
            self.ser.is_open
        ):

            self.disconnect()

            return

        port = (
            self.port_combo.get()
        )

        if not port:

            messagebox.showwarning(
                "No COM Port",
                "Please select a COM port."
            )

            return

        try:

            baud = int(
                self.baud_combo.get()
            )

            self.ser = serial.Serial(
                port=port,
                baudrate=baud,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=2,
                rtscts=False,
                dsrdtr=False
            )

            time.sleep(
                0.5
            )

            self.log(
                f"Connected to "
                f"{port} @ {baud} baud."
            )

            self.connection_indicator.config(
                text="● CONNECTED",
                fg="#A5D6A7"
            )

            self.status_connection.config(
                text="USB / UART: CONNECTED"
            )

            self.connect_button.config(
                text="DISCONNECT",
                style="Danger.TButton"
            )

            self.device_label.config(
                text=f"Device: {port}"
            )

            self.set_connected_state(
                True
            )

            self.status_message.config(
                text="Initializing..."
            )

            # -------------------------------------------------
            # ENABLE OZ MODE
            # -------------------------------------------------

            self.enable_oz_mode()

            # -------------------------------------------------
            # READ FREQUENCY
            # -------------------------------------------------

            self.read_frequency()

            self.status_message.config(
                text="Ready"
            )

        except Exception as e:

            self.ser = None

            messagebox.showerror(
                "Connection Error",
                str(e)
            )


    # =========================================================
    # DISCONNECT
    # =========================================================

    def disconnect(
        self
    ):

        self.scan_running = False

        try:

            if (
                self.ser is not None
                and
                self.ser.is_open
            ):

                self.ser.close()

        except Exception:
            pass

        self.ser = None

        self.connection_indicator.config(
            text="● DISCONNECTED",
            fg="#FFCDD2"
        )

        self.status_connection.config(
            text="USB / UART: Disconnected"
        )

        self.status_oz.config(
            text="OZ Mode: ---"
        )

        self.status_frequency.config(
            text="Frequency: --- Hz"
        )

        self.status_amplitude.config(
            text="Amplitude: ---"
        )

        self.device_label.config(
            text="Device: ---"
        )

        self.connect_button.config(
            text="CONNECT",
            style="Primary.TButton"
        )

        self.set_connected_state(
            False
        )

        self.log(
            "Disconnected."
        )


    # =========================================================
    # ENABLE/DISABLE CONTROLS
    # =========================================================

    def set_connected_state(
        self,
        connected
    ):

        state = (
            "normal"
            if connected
            else
            "disabled"
        )

        widgets = [

            self.frequency_entry,

            self.frequency_set_button,

            self.frequency_read_button,

            self.amplitude_entry,

            self.amplitude_set_button,

            self.amplitude_read_button,

            self.command_entry,

            self.send_button

        ]

        for widget in widgets:

            widget.config(
                state=state
            )


    # =========================================================
    # SERIAL COMMAND
    # =========================================================

    def send_command(
        self,
        command
    ):

        if (
            self.ser is None
            or
            not self.ser.is_open
        ):

            self.log(
                "ERROR: Device is not connected."
            )

            return None

        command = (
            command.strip()
        )

        if not command:

            return None

        try:

            with self.serial_lock:

                self.ser.reset_input_buffer()

                # -------------------------------------------------
                # IMPORTANT:
                #
                # Your de-speckler was confirmed to work with
                #
                # command + CR + LF
                #
                # -------------------------------------------------

                message = (
                    command
                    +
                    "\r\n"
                )

                self.log(
                    f"> {command}"
                )

                self.ser.write(
                    message.encode(
                        "ascii"
                    )
                )

                self.ser.flush()

                time.sleep(
                    0.25
                )

                response = (
                    self.ser.read_all()
                )

            if response:

                text = (
                    response
                    .decode(
                        "ascii",
                        errors="replace"
                    )
                    .strip()
                )

                self.log(
                    f"< {text}"
                )

                if (
                    "NACK"
                    in
                    text.upper()
                ):

                    self.status_message.config(
                        text=(
                            "NACK - "
                            "command rejected"
                        )
                    )

                    self.bottom_status.config(
                        text="NACK received"
                    )

                else:

                    self.status_message.config(
                        text="Command successful"
                    )

                    self.bottom_status.config(
                        text="Command completed"
                    )

                return text

            self.log(
                "< No response"
            )

            self.status_message.config(
                text="No response"
            )

            return ""

        except Exception as e:

            self.log(
                f"Communication error: {e}"
            )

            self.status_message.config(
                text="Communication error"
            )

            return None


    # =========================================================
    # MANUAL COMMAND
    # =========================================================

    def send_manual_command(
        self
    ):

        command = (
            self.command_entry
            .get()
            .strip()
        )

        if not command:

            return

        self.send_command(
            command
        )

        if command in self.command_history:

            self.command_history.remove(
                command
            )

        self.command_history.insert(
            0,
            command
        )

        self.command_history = (
            self.command_history[:50]
        )

        self.history_combo[
            "values"
        ] = (
            self.command_history
        )

        self.command_entry.delete(
            0,
            tk.END
        )


    # =========================================================
    # COMMAND LIBRARY
    # =========================================================

    def library_command_selected(
        self,
        event=None
    ):

        selected = (
            self.command_tree.selection()
        )

        if not selected:

            return

        item = (
            self.command_tree.item(
                selected[0]
            )
        )

        values = item.get(
            "values",
            []
        )

        if not values:

            return

        command = values[0]

        if command in [
            "General",
            "OZ Control"
        ]:

            return

        if "<n>" in command:

            base_command = (
                command.replace(
                    "<n>",
                    ""
                )
            )

            self.command_entry.delete(
                0,
                tk.END
            )

            self.command_entry.insert(
                0,
                base_command
            )

        else:

            self.command_entry.delete(
                0,
                tk.END
            )

            self.command_entry.insert(
                0,
                command
            )

        self.command_entry.focus()


    # =========================================================
    # HISTORY
    # =========================================================

    def load_history(
        self,
        event=None
    ):

        command = (
            self.history_combo.get()
        )

        self.command_entry.delete(
            0,
            tk.END
        )

        self.command_entry.insert(
            0,
            command
        )

        self.command_entry.focus()


    # =========================================================
    # OZ MODE
    # =========================================================

    def enable_oz_mode(
        self
    ):

        response = (
            self.send_command(
                "OZ-shs1"
            )
        )

        if response:

            if (
                "OZ-Mode: On"
                in response
            ):

                self.status_oz.config(
                    text="OZ Mode: ON",
                    foreground=self.green
                )

            else:

                self.status_oz.config(
                    text=(
                        f"OZ Mode: "
                        f"{response}"
                    )
                )


    # =========================================================
    # READ FREQUENCY
    # =========================================================

    def read_frequency(
        self
    ):

        response = (
            self.send_command(
                "OF?"
            )
        )

        if not response:

            return

        match = re.search(
            r"(\d+(?:\.\d+)?)\s*Hz",
            response,
            re.IGNORECASE
        )

        if match:

            frequency = (
                match.group(1)
            )

            self.status_frequency.config(
                text=(
                    f"Frequency: "
                    f"{frequency} Hz"
                )
            )

            self.frequency_entry.delete(
                0,
                tk.END
            )

            self.frequency_entry.insert(
                0,
                frequency
            )


    # =========================================================
    # SET FREQUENCY
    # =========================================================

    def set_frequency(
        self
    ):

        value = (
            self.frequency_entry
            .get()
            .strip()
        )

        try:

            frequency = int(
                value
            )

        except ValueError:

            messagebox.showerror(
                "Invalid Frequency",
                "Enter an integer frequency."
            )

            return

        if (
            frequency < 100
            or
            frequency > 1000
        ):

            messagebox.showerror(
                "Invalid Frequency",
                "Valid range is "
                "100–1000 Hz."
            )

            return

        response = (
            self.send_command(
                f"OF{frequency}"
            )
        )

        if response is None:

            return

        time.sleep(
            0.2
        )

        self.read_frequency()


    # =========================================================
    # READ AMPLITUDE
    # =========================================================

    def read_amplitude(
        self
    ):

        response = (
            self.send_command(
                "OAMP?"
            )
        )

        if response:

            self.status_amplitude.config(
                text=(
                    f"Amplitude: "
                    f"{response}"
                )
            )


    # =========================================================
    # SET AMPLITUDE
    # =========================================================

    def set_amplitude(
        self
    ):

        value = (
            self.amplitude_entry
            .get()
            .strip()
        )

        try:

            amplitude = int(
                value
            )

        except ValueError:

            messagebox.showerror(
                "Invalid Amplitude",
                "Enter an integer "
                "from 0 to 255."
            )

            return

        if (
            amplitude < 0
            or
            amplitude > 255
        ):

            messagebox.showerror(
                "Invalid Amplitude",
                "Amplitude must be "
                "between 0 and 255."
            )

            return

        self.send_command(
            f"OAMP{amplitude}"
        )

        time.sleep(
            0.2
        )

        self.read_amplitude()


    # =========================================================
    # DEVICE INFORMATION
    # =========================================================

    def device_info(
        self
    ):

        if (
            self.ser is None
            or
            not self.ser.is_open
        ):

            messagebox.showwarning(
                "Not Connected",
                "Connect to the device first."
            )

            return

        self.log(
            "========== DEVICE INFORMATION =========="
        )

        commands = [
            "DEV?",
            "VER?",
            "OZ?",
            "OF?",
            "OAMP?"
        ]

        for command in commands:

            self.send_command(
                command
            )

            time.sleep(
                0.15
            )

        self.log(
            "========== END DEVICE INFORMATION ======"
        )


    # =========================================================
    # CLEAR LOG
    # =========================================================

    def clear_log(
        self
    ):

        self.console.delete(
            "1.0",
            tk.END
        )


    # =========================================================
    # SAVE LOG
    # =========================================================

    def save_log(
        self
    ):

        filename = (
            filedialog.asksaveasfilename(
                title="Save Communication Log",
                defaultextension=".txt",
                filetypes=[
                    (
                        "Text files",
                        "*.txt"
                    ),
                    (
                        "All files",
                        "*.*"
                    )
                ]
            )
        )

        if not filename:

            return

        try:

            text = (
                self.console.get(
                    "1.0",
                    tk.END
                )
            )

            with open(
                filename,
                "w",
                encoding="utf-8"
            ) as file:

                file.write(
                    text
                )

            messagebox.showinfo(
                "Log Saved",
                "Communication log saved successfully."
            )

        except Exception as e:

            messagebox.showerror(
                "Save Error",
                str(e)
            )


    # =========================================================
    # CLOSE APPLICATION
    # =========================================================

    def on_close(
        self
    ):

        self.scan_running = False

        self.mic_running = False

        self.stop_live_spectrum()

        self.disconnect()

        self.root.destroy()


# =============================================================
# MAIN PROGRAM
# =============================================================

if __name__ == "__main__":

    root = tk.Tk()

    app = DespecklerGUI(
        root
    )

    root.mainloop()