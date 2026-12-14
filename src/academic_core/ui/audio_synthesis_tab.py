"""Pestana 11 (parte sintesis): creacion de controles y despacho por modo."""

from __future__ import annotations
from typing import Dict, List
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.ui.workspace import Tabs, button_icon
from academic_core.domain.circuits.signals.audio_lab import (
    AudioPlaybackService,
    AudioSynthesizer,
)
from academic_core.domain.circuits.signals.dtmf import (
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.ui.signals_plots import (
    AudioOscilloscopeWidget,
    AudioSpectrumPlotWidget,
    DTMFPowerPlotWidget,
)


class AudioSynthesisTabMixin:
    # ---------------------------------------------------------------------------
    # Tab 11: Laboratorio Acústico y Audio Real (GNU Radio / Audacity / LabVIEW)
    # ---------------------------------------------------------------------------
    def _create_audio_lab_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        ctrl_box = QGroupBox("Laboratorio Acústico y Audio Real")
        ctrl_lay = QVBoxLayout(ctrl_box)

        ctrl_lay.addWidget(QLabel("Modo de Operación:"))
        self.combo_audio_mode = QComboBox()
        self.combo_audio_mode.addItems([
            "1. Teclado DTMF e ITU-T Goertzel",
            "2. Demostrador de Aliasing Acústico",
            "3. Cuantización, Dither y Noise Shaping",
            "4. Filtrado Biquad en Vivo (Audio EQ)",
            "5. Importar / Exportar Archivo WAV",
        ])
        self.combo_audio_mode.currentIndexChanged.connect(self._on_audio_mode_changed)
        ctrl_lay.addWidget(self.combo_audio_mode)

        self.stack_audio_ctrls = QStackedWidget()

        # Page 0: DTMF Keypad & Goertzel
        page_dtmf = QWidget()
        lay_dtmf = QVBoxLayout(page_dtmf)
        lay_dtmf.setContentsMargins(0, 4, 0, 0)
        lay_dtmf.addWidget(QLabel("Teclado Telefónico DTMF (ITU-T Q.23):"))

        grid_keys = QGridLayout()
        grid_keys.setSpacing(4)
        key_matrix = [
            ["1", "2", "3", "A"],
            ["4", "5", "6", "B"],
            ["7", "8", "9", "C"],
            ["*", "0", "#", "D"],
        ]
        self._dtmf_buttons: Dict[str, QPushButton] = {}
        for r, row in enumerate(key_matrix):
            for c, key in enumerate(row):
                btn = QPushButton(key)  # estilo del tema, sin hoja local (D11)
                btn.setAccessibleName(f"Tecla DTMF {key}")
                btn.clicked.connect(lambda _checked=False, k=key: self._on_dtmf_key_clicked(k))
                self._dtmf_buttons[key] = btn
                grid_keys.addWidget(btn, r, c)
        lay_dtmf.addLayout(grid_keys)

        lay_dtmf.addWidget(QLabel("Secuencia a marcar:"))
        self.edit_dtmf_seq = QLineEdit("934016000*#")
        lay_dtmf.addWidget(self.edit_dtmf_seq)

        lay_dtmf.addWidget(QLabel("Duración de tono / pausa (ms):"))
        dur_hlay = QHBoxLayout()
        self.spin_dtmf_tone_dur = QDoubleSpinBox()
        self.spin_dtmf_tone_dur.setRange(20.0, 500.0)
        self.spin_dtmf_tone_dur.setValue(70.0)
        dur_hlay.addWidget(self.spin_dtmf_tone_dur)
        self.spin_dtmf_pause_dur = QDoubleSpinBox()
        self.spin_dtmf_pause_dur.setRange(10.0, 500.0)
        self.spin_dtmf_pause_dur.setValue(50.0)
        dur_hlay.addWidget(self.spin_dtmf_pause_dur)
        lay_dtmf.addLayout(dur_hlay)

        lay_dtmf.addWidget(QLabel("Twist (dB) y SNR Ruido (dB):"))
        twist_hlay = QHBoxLayout()
        self.spin_dtmf_twist = QDoubleSpinBox()
        self.spin_dtmf_twist.setRange(-12.0, 12.0)
        self.spin_dtmf_twist.setValue(0.0)
        twist_hlay.addWidget(self.spin_dtmf_twist)
        self.spin_dtmf_snr = QDoubleSpinBox()
        self.spin_dtmf_snr.setRange(5.0, 60.0)
        self.spin_dtmf_snr.setValue(35.0)
        twist_hlay.addWidget(self.spin_dtmf_snr)
        lay_dtmf.addLayout(twist_hlay)

        btn_dial_seq = button_icon(QPushButton("Marcar y decodificar cadena DTMF"), "play")
        btn_dial_seq.setProperty("class", "primary")
        btn_dial_seq.clicked.connect(self._run_dtmf_sequence_analysis)
        lay_dtmf.addWidget(btn_dial_seq)
        lay_dtmf.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_dtmf)

        # Page 1: Aliasing Demonstrator
        page_alias = QWidget()
        lay_alias = QVBoxLayout(page_alias)
        lay_alias.setContentsMargins(0, 4, 0, 0)
        lay_alias.addWidget(QLabel("Frecuencia analógica f0 (Hz):"))
        self.spin_alias_f0 = QDoubleSpinBox()
        self.spin_alias_f0.setRange(100.0, 20000.0)
        self.spin_alias_f0.setValue(7000.0)
        lay_alias.addWidget(self.spin_alias_f0)

        lay_alias.addWidget(QLabel("Frecuencia de muestreo fs (Hz):"))
        self.spin_alias_fs = QDoubleSpinBox()
        self.spin_alias_fs.setRange(1000.0, 44100.0)
        self.spin_alias_fs.setValue(8000.0)
        lay_alias.addWidget(self.spin_alias_fs)

        btn_play_orig_alias = button_icon(QPushButton("Escuchar tono original (f0)"), "volume-2")
        btn_play_orig_alias.setProperty("class", "primary")
        btn_play_orig_alias.clicked.connect(lambda: self._run_aliasing_audio_analysis("original"))
        lay_alias.addWidget(btn_play_orig_alias)

        btn_play_fold_alias = button_icon(QPushButton("Escuchar tono con aliasing muestreado"), "volume-2")
        btn_play_fold_alias.clicked.connect(lambda: self._run_aliasing_audio_analysis("aliased"))
        lay_alias.addWidget(btn_play_fold_alias)
        lay_alias.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_alias)

        # Page 2: Cuantización y Dithering
        page_dither = QWidget()
        lay_dither = QVBoxLayout(page_dither)
        lay_dither.setContentsMargins(0, 4, 0, 0)
        lay_dither.addWidget(QLabel("Señal de prueba:"))
        self.combo_dither_sig = QComboBox()
        self.combo_dither_sig.addItems(["Tono Puro 440 Hz", "Barrido Chirp FM", "Ruido Rosa (1/f)", "Multitono Armónico"])
        lay_dither.addWidget(self.combo_dither_sig)

        lay_dither.addWidget(QLabel("Resolución en bits B (1 a 16):"))
        self.spin_dither_bits = QSpinBox()
        self.spin_dither_bits.setRange(1, 16)
        self.spin_dither_bits.setValue(4)
        lay_dither.addWidget(self.spin_dither_bits)

        lay_dither.addWidget(QLabel("Tipo de Dither:"))
        self.combo_dither_mode = QComboBox()
        self.combo_dither_mode.addItems([
            "Sin Dither (Truncado)",
            "Dither RPDF (Uniforme)",
            "Dither TPDF (Triangular)",
            "Noise Shaping (Orden 1)",
        ])
        lay_dither.addWidget(self.combo_dither_mode)

        btn_eval_dither = QPushButton("Analizar espectro y SQNR")
        btn_eval_dither.setProperty("class", "primary")
        btn_eval_dither.clicked.connect(lambda: self._run_dither_audio_analysis(play=False))
        lay_dither.addWidget(btn_eval_dither)

        btn_play_dither = button_icon(QPushButton("Reproducir audio cuantizado"), "volume-2")
        btn_play_dither.clicked.connect(lambda: self._run_dither_audio_analysis(play=True))
        lay_dither.addWidget(btn_play_dither)

        btn_play_orig_dither = button_icon(QPushButton("Reproducir audio original"), "volume-2")
        btn_play_orig_dither.clicked.connect(self._play_dither_orig_audio)
        lay_dither.addWidget(btn_play_orig_dither)
        lay_dither.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_dither)

        # Page 3: Filtrado Biquad en Vivo
        page_filt = QWidget()
        lay_filt = QVBoxLayout(page_filt)
        lay_filt.setContentsMargins(0, 4, 0, 0)
        lay_filt.addWidget(QLabel("Tipo de Filtro Biquad:"))
        self.combo_filter_kind = QComboBox()
        self.combo_filter_kind.addItems(["Pasa Bajos", "Pasa Altos", "Pasa Banda", "Rechazo de Banda (Notch)"])
        lay_filt.addWidget(self.combo_filter_kind)

        lay_filt.addWidget(QLabel("Frecuencia de corte fc (Hz) y Factor Q:"))
        filt_hlay = QHBoxLayout()
        self.spin_filter_fc = QDoubleSpinBox()
        self.spin_filter_fc.setRange(20.0, 20000.0)
        self.spin_filter_fc.setValue(1000.0)
        filt_hlay.addWidget(self.spin_filter_fc)
        self.spin_filter_q = QDoubleSpinBox()
        self.spin_filter_q.setRange(0.1, 20.0)
        self.spin_filter_q.setValue(1.0)
        filt_hlay.addWidget(self.spin_filter_q)
        lay_filt.addLayout(filt_hlay)

        lay_filt.addWidget(QLabel("Señal de entrada:"))
        self.combo_filter_sig = QComboBox()
        self.combo_filter_sig.addItems(["Barrido Chirp FM", "Ruido Blanco", "Tono Puro 1 kHz"])
        lay_filt.addWidget(self.combo_filter_sig)

        btn_eval_filt = QPushButton("Analizar filtro")
        btn_eval_filt.setProperty("class", "primary")
        btn_eval_filt.clicked.connect(lambda: self._run_filter_audio_analysis(play=False))
        lay_filt.addWidget(btn_eval_filt)

        btn_play_filt = button_icon(QPushButton("Escuchar audio filtrado"), "volume-2")
        btn_play_filt.clicked.connect(lambda: self._run_filter_audio_analysis(play=True))
        lay_filt.addWidget(btn_play_filt)

        btn_play_orig_filt = button_icon(QPushButton("Escuchar original"), "volume-2")
        btn_play_orig_filt.clicked.connect(self._play_filter_orig_audio)
        lay_filt.addWidget(btn_play_orig_filt)
        lay_filt.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_filt)

        # Page 4: WAV File I/O
        page_wav = QWidget()
        lay_wav = QVBoxLayout(page_wav)
        lay_wav.setContentsMargins(0, 4, 0, 0)
        btn_load_wav = button_icon(QPushButton("Cargar archivo .WAV…"), "folder-open")
        btn_load_wav.setProperty("class", "primary")
        btn_load_wav.clicked.connect(self._load_wav_file_dialog)
        lay_wav.addWidget(btn_load_wav)

        btn_export_wav = button_icon(QPushButton("Exportar buffer actual a .WAV…"), "save")
        btn_export_wav.clicked.connect(self._export_wav_file_dialog)
        lay_wav.addWidget(btn_export_wav)

        btn_play_buf = button_icon(QPushButton("Reproducir buffer de audio actual"), "volume-2")
        btn_play_buf.clicked.connect(self._play_current_buffer)
        lay_wav.addWidget(btn_play_buf)

        self.lbl_wav_info = QLabel("Buffer: vacío (genere o cargue audio)")
        self.lbl_wav_info.setObjectName("CardStatus")  # texto secundario del tema (D11)
        lay_wav.addWidget(self.lbl_wav_info)
        lay_wav.addStretch(1)
        self.stack_audio_ctrls.addWidget(page_wav)

        ctrl_lay.addWidget(self.stack_audio_ctrls)

        btn_stop = button_icon(QPushButton("Detener toda reproducción"), "square")
        btn_stop.setProperty("class", "danger")
        btn_stop.clicked.connect(AudioPlaybackService.stop)
        ctrl_lay.addWidget(btn_stop)
        ctrl_lay.addStretch(1)

        # Right Splitter: Graphic tabs on top, HTML report on bottom
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.graph_tabs_audio = Tabs()

        self.plot_audio_osc = AudioOscilloscopeWidget("Osciloscopio de Audio (Dominio Temporal)")
        self.plot_audio_spec = AudioSpectrumPlotWidget("Espectro de Frecuencia FFT (Magnitud en dBFS)")
        self.plot_audio_dtmf = DTMFPowerPlotWidget("Espectro de Potencias DTMF (Algoritmo de Goertzel - ITU-T Q.23)")

        self.graph_tabs_audio.addTab(self.plot_audio_osc, "Osciloscopio / Forma de Onda")
        self.graph_tabs_audio.addTab(self.plot_audio_spec, "Espectro FFT (dBFS)")
        self.graph_tabs_audio.addTab(self.plot_audio_dtmf, "Potencias DTMF (Goertzel)")

        self.txt_audio_res = QTextBrowser()
        self.txt_audio_res.setOpenExternalLinks(True)

        right_splitter.addWidget(self.graph_tabs_audio)
        right_splitter.addWidget(self.txt_audio_res)
        right_splitter.setStretchFactor(0, 1)
        right_splitter.setStretchFactor(1, 1)

        lay.addWidget(ctrl_box, 1)
        lay.addWidget(right_splitter, 2)

        self._current_audio_buffer: List[float] = []
        self._current_audio_fs: int = 44100
        return w

    def _on_audio_mode_changed(self, idx: int) -> None:
        """Switch control pages and auto-select relevant graphical tab."""
        self.stack_audio_ctrls.setCurrentIndex(idx)
        if idx == 0:
            self.graph_tabs_audio.setCurrentIndex(2)  # DTMF powers
        elif idx == 1:
            self.graph_tabs_audio.setCurrentIndex(0)  # Oscilloscope
        elif idx in (2, 3):
            self.graph_tabs_audio.setCurrentIndex(1)  # Spectrum

    def _get_dither_test_signal(self) -> List[float]:
        idx = self.combo_dither_sig.currentIndex()
        if idx == 1:
            return AudioSynthesizer.generate_chirp(100.0, 5000.0, duration_s=1.2, sample_rate=44100, amplitude=0.7)
        elif idx == 2:
            return AudioSynthesizer.generate_pink_noise(duration_s=1.2, sample_rate=44100, amplitude=0.6)
        elif idx == 3:
            return AudioSynthesizer.generate_multitone([440.0, 880.0, 1320.0], [1.0, 0.5, 0.25], duration_s=1.2, sample_rate=44100)
        return AudioSynthesizer.generate_sine(440.0, duration_s=1.2, sample_rate=44100, amplitude=0.7)

    def _get_filter_test_signal(self) -> List[float]:
        idx = self.combo_filter_sig.currentIndex()
        if idx == 1:
            return AudioSynthesizer.generate_white_noise(duration_s=1.5, sample_rate=44100, amplitude=0.4)
        elif idx == 2:
            return AudioSynthesizer.generate_sine(1000.0, duration_s=1.5, sample_rate=44100, amplitude=0.7)
        return AudioSynthesizer.generate_chirp(100.0, 10000.0, duration_s=1.5, sample_rate=44100, amplitude=0.7)

    def _run_audio_lab_analysis(self) -> None:
        """Initial baseline analysis on panel startup (DTMF Key '5')."""
        if hasattr(self, "plot_audio_dtmf"):
            sig = generate_dtmf_tone(key="5", duration_s=0.08, fm=8000.0)
            det = detect_dtmf_key(sig)
            self.plot_audio_dtmf.set_powers(
                low_powers=det.low_group_powers,
                high_powers=det.high_group_powers,
                detected_key=det.detected_key,
                twist_db=det.twist_db,
                is_valid=det.is_valid,
            )
            self.plot_audio_osc.set_audio(list(sig.values), sample_rate=8000, title="Forma de Onda DTMF - Tecla '5' [770 Hz + 1336 Hz]")
            self.plot_audio_spec.set_audio(sig.values, sample_rate=8000)
            self._current_audio_buffer = list(sig.values)
            self._current_audio_fs = 8000

