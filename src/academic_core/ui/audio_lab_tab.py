"""Pestana 11: laboratorio acustico y audio."""

from __future__ import annotations
from typing import Dict, List
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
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
from academic_core.ui.theme import live as _C
from academic_core.ui.workspace import Tabs, button_icon
from academic_core.domain.circuits.signals.audio_lab import (
    AcousticAliasingEngine,
    AudioDitherQuantizer,
    AudioFilterEngine,
    AudioPlaybackService,
    AudioSynthesizer,
    DitherKind,
    DTMFSequenceDialer,
    DTMFStreamDecoder,
    load_wav_file,
    save_wav_file,
)
from academic_core.domain.circuits.signals.dtmf import (
    DTMF_KEYPAD,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind
from academic_core.ui.signals_plots import (
    AudioOscilloscopeWidget,
    AudioSpectrumPlotWidget,
    DTMFPowerPlotWidget,
)


class AudioLabTabMixin:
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

    def _on_dtmf_key_clicked(self, key: str) -> None:
        """Play a single DTMF key and update detector immediately."""
        dur_s = self.spin_dtmf_tone_dur.value() / 1000.0
        fm = 8000.0
        sig = generate_dtmf_tone(key=key, duration_s=dur_s, fm=fm, amplitude=0.8)
        self._current_audio_buffer = list(sig.values)
        self._current_audio_fs = int(fm)
        AudioPlaybackService.play_samples(sig.values, sample_rate=int(fm))

        det = detect_dtmf_key(sig)
        self.plot_audio_dtmf.set_powers(
            low_powers=det.low_group_powers,
            high_powers=det.high_group_powers,
            detected_key=det.detected_key,
            twist_db=det.twist_db,
            is_valid=det.is_valid,
        )
        self.plot_audio_osc.set_audio(
            orig_samples=list(sig.values),
            sample_rate=int(fm),
            title=f"Forma de Onda DTMF - Tecla '{key}' [{det.detected_low_freq:.0f} Hz + {det.detected_high_freq:.0f} Hz]",
        )
        self.plot_audio_spec.set_audio(samples=sig.values, sample_rate=int(fm))

        fl, fh = DTMF_KEYPAD.get(key, (0.0, 0.0))
        valid_color = f"{_C.success_ink}" if det.is_valid else f"{_C.error_ink}"
        html_out = [
            f"<h3>Señalización DTMF ITU-T Q.23: Tecla '{key}'</h3>",
            f"<p><b>Frecuencia Grupo Bajo</b>: <b>{fl:.1f} Hz</b> | <b>Frecuencia Grupo Alto</b>: <b>{fh:.1f} Hz</b></p>",
            f"<p><b>Decodificación Goertzel</b>: Tecla detectada = <span style='color:{valid_color}; font-weight:bold;'>[{det.detected_key}]</span><br>",
            f"<b>Twist medido</b>: <b>{det.twist_db:+.2f} dB</b> (Conforme ITU-T si está en [-8 dB, +4 dB])<br>",
            f"<b>Estado de validación</b>: <span style='color:{valid_color}; font-weight:bold;'>{'VÁLIDO (Cumple norma)' if det.is_valid else 'NO VÁLIDO'}</span></p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _run_dtmf_sequence_analysis(self) -> None:
        """Dial a multi-digit DTMF sequence, play audio, and decode using streaming Goertzel."""
        seq = self.edit_dtmf_seq.text().strip()
        if not seq:
            return
        t_dur = self.spin_dtmf_tone_dur.value()
        p_dur = self.spin_dtmf_pause_dur.value()
        twist = self.spin_dtmf_twist.value()
        snr = self.spin_dtmf_snr.value()
        fm = 8000

        audio = DTMFSequenceDialer.dial_sequence(
            sequence=seq,
            tone_duration_ms=t_dur,
            pause_duration_ms=p_dur,
            sample_rate=fm,
            amplitude=0.8,
            twist_db=twist,
            snr_db=snr,
        )
        self._current_audio_buffer = audio
        self._current_audio_fs = fm

        bursts = DTMFStreamDecoder.decode_stream(audio, sample_rate=fm)
        decoded_str = "".join(b.symbol for b in bursts)

        self.plot_audio_osc.set_audio(audio, sample_rate=fm, title=f"Secuencia DTMF Marcada: '{seq}' (Decodificada: '{decoded_str}')")
        self.plot_audio_spec.set_audio(audio, sample_rate=fm)
        if bursts:
            last_burst = bursts[-1]
            tail_chunk = audio[-int(fm * (t_dur / 1000.0 + 0.05)):] if len(audio) > 100 else audio
            sig_chunk = Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1.0 / fm, len(tail_chunk)), values=tuple(tail_chunk), fm=float(fm))
            det = detect_dtmf_key(sig_chunk)
            self.plot_audio_dtmf.set_powers(det.low_group_powers, det.high_group_powers, last_burst.symbol, last_burst.twist_db, True)

        AudioPlaybackService.play_samples(audio, sample_rate=fm)

        expected_clean = seq.upper().replace("-", "").replace(" ", "").replace(",", "")
        match = decoded_str == expected_clean
        stat_col = f"{_C.success_ink}" if match else f"{_C.error_ink}"
        html_out = [
            f"<h3>Resultado de Decodificación de Secuencia DTMF</h3>",
            f"<p><b>Cadena Original</b>: <code>{seq}</code><br>",
            f"<b>Cadena Decodificada</b>: <span style='color:{stat_col}; font-weight:bold; font-size:14px;'><code>{decoded_str}</code></span><br>",
            f"<b>Concordancia</b>: <span style='color:{stat_col}; font-weight:bold;'>{'100% CORRECTA' if match else 'ERROR DE RECEPCIÓN'}</span> | <b>SNR Canal</b>: {snr:.1f} dB</p>",
            "<hr>",
            "<h4>Ráfagas Detectadas (Goertzel Streaming):</h4>",
            f"<table border='1' cellspacing='0' cellpadding='4' style='border-color:{_C.hairline}; border-collapse:collapse; width:100%; font-size:11px;'>",
            f"<tr style='background:{_C.card}; color:{_C.ink};'><th>Símbolo</th><th>Inicio (s)</th><th>Fin (s)</th><th>Duración (ms)</th><th>Twist (dB)</th><th>f_low (Hz)</th><th>f_high (Hz)</th></tr>",
        ]
        for b in bursts:
            html_out.append(
                f"<tr><td><b>{b.symbol}</b></td><td>{b.start_time_s:.3f}</td><td>{b.end_time_s:.3f}</td>"
                f"<td>{b.duration_ms:.1f}</td><td>{b.twist_db:+.1f}</td><td>{b.low_freq:.0f}</td><td>{b.high_freq:.0f}</td></tr>"
            )
        html_out.append("</table>")
        self.txt_audio_res.setHtml("".join(html_out))

    def _run_aliasing_audio_analysis(self, play_mode: str = "aliased") -> None:
        """Run acoustic aliasing simulation and play chosen buffer."""
        f0 = self.spin_alias_f0.value()
        fs = self.spin_alias_fs.value()
        res = AcousticAliasingEngine.simulate_aliasing(f0=f0, fs_decimated=int(fs), fs_nominal=44100, duration_s=1.2)

        self._current_audio_buffer = res.aliased_playback_samples if play_mode == "aliased" else res.original_samples
        self._current_audio_fs = 44100

        self.plot_audio_osc.set_audio(
            orig_samples=res.original_samples,
            proc_samples=res.aliased_playback_samples,
            sample_rate=44100,
            title=f"Aliasing Auditivo: f0 = {f0:.0f} Hz muestreada a fs = {fs:.0f} Hz (Alias dominante = {res.dominant_alias:.0f} Hz)",
        )
        self.plot_audio_spec.set_audio(self._current_audio_buffer, sample_rate=44100, peak_freq=res.dominant_alias if play_mode == "aliased" else f0)

        if play_mode == "aliased":
            AudioPlaybackService.play_samples(res.aliased_playback_samples, sample_rate=44100)
        else:
            AudioPlaybackService.play_samples(res.original_samples, sample_rate=44100)

        alias_col = f"{_C.error_ink}" if res.has_aliasing else f"{_C.success_ink}"
        alias_stat = "ALIASED (f0 > fs/2: Se produce repliegue espectral)" if res.has_aliasing else "SIN ALIASING (f0 < fs/2)"
        html_out = [
            f"<h3>Demostrador de Aliasing Acústico y Repliegue</h3>",
            f"<p><b>Estado Espectral</b>: <span style='color:{alias_col}; font-weight:bold;'>{alias_stat}</span><br>",
            f"<b>Frecuencia original f0</b>: {f0:.1f} Hz | <b>Frecuencia de Nyquist (fs/2)</b>: {res.nyquist_freq:.1f} Hz<br>",
            f"<b>Frecuencia percibida al reproducir</b>: <span style='color:{_C.accent}; font-weight:bold; font-size:14px;'>{res.dominant_alias:.1f} Hz</span></p>",
            "<hr>",
            "<h4>Réplicas Espectrales en Banda Base [0, fs/2]:</h4>",
            "<ul>" + "".join(f"<li>Frecuencia aparente: <b>{fa:.1f} Hz</b></li>" for fa in res.theoretical_aliases) + "</ul>",
            "<p><i>Comentario Acústico: Al reproducir con aliasing, el oído percibe físicamente el tono doblado hacia abajo en lugar de la frecuencia aguda original.</i></p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _get_dither_test_signal(self) -> List[float]:
        idx = self.combo_dither_sig.currentIndex()
        if idx == 1:
            return AudioSynthesizer.generate_chirp(100.0, 5000.0, duration_s=1.2, sample_rate=44100, amplitude=0.7)
        elif idx == 2:
            return AudioSynthesizer.generate_pink_noise(duration_s=1.2, sample_rate=44100, amplitude=0.6)
        elif idx == 3:
            return AudioSynthesizer.generate_multitone([440.0, 880.0, 1320.0], [1.0, 0.5, 0.25], duration_s=1.2, sample_rate=44100)
        return AudioSynthesizer.generate_sine(440.0, duration_s=1.2, sample_rate=44100, amplitude=0.7)

    def _play_dither_orig_audio(self) -> None:
        sig = self._get_dither_test_signal()
        self._current_audio_buffer = sig
        self._current_audio_fs = 44100
        AudioPlaybackService.play_samples(sig, sample_rate=44100)

    def _run_dither_audio_analysis(self, play: bool = False) -> None:
        orig = self._get_dither_test_signal()
        bits = self.spin_dither_bits.value()
        d_idx = self.combo_dither_mode.currentIndex()
        d_kinds = [DitherKind.NONE, DitherKind.RPDF, DitherKind.TPDF, DitherKind.NOISE_SHAPING]
        d_kind = d_kinds[min(d_idx, len(d_kinds) - 1)]

        res = AudioDitherQuantizer.quantize(orig, bits=bits, dither_kind=d_kind)
        self._current_audio_buffer = res.quantized_samples
        self._current_audio_fs = 44100

        self.plot_audio_osc.set_audio(
            orig_samples=orig,
            proc_samples=res.quantized_samples,
            sample_rate=44100,
            title=f"Cuantización Audio ({bits} bits, Dither: {d_kind.value})",
        )
        self.plot_audio_spec.set_audio(res.quantized_samples, sample_rate=44100, thd_pct=res.thd_pct)

        if play:
            AudioPlaybackService.play_samples(res.quantized_samples, sample_rate=44100)

        html_out = [
            f"<h3>Cuantización de Audio y Dithering ({bits} bits / {d_kind.value})</h3>",
            f"<p><b>SQNR Medida</b>: <b>{res.sqnr_db:.2f} dB</b> | <b>SQNR Teórica (6.02B+1.76)</b>: <b>{res.theoretical_sqnr_db:.2f} dB</b><br>",
            f"<b>Distorsión Armónica Total (THD)</b>: <b>{res.thd_pct:.2f}%</b></p>",
            "<hr>",
            "<h4>Efecto Psicoacústico:</h4>",
            f"<p>{'Sin Dither: El error está correlado con la señal armónica, produciendo granulación áspera y armónicos espurios.' if d_kind == DitherKind.NONE else 'Con Dither: El ruido triangular decorrelaciona completamente el error de la señal, transformando la distorsión áspera en ruido blanco benigno y suave.'}</p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _get_filter_test_signal(self) -> List[float]:
        idx = self.combo_filter_sig.currentIndex()
        if idx == 1:
            return AudioSynthesizer.generate_white_noise(duration_s=1.5, sample_rate=44100, amplitude=0.4)
        elif idx == 2:
            return AudioSynthesizer.generate_sine(1000.0, duration_s=1.5, sample_rate=44100, amplitude=0.7)
        return AudioSynthesizer.generate_chirp(100.0, 10000.0, duration_s=1.5, sample_rate=44100, amplitude=0.7)

    def _play_filter_orig_audio(self) -> None:
        sig = self._get_filter_test_signal()
        self._current_audio_buffer = sig
        self._current_audio_fs = 44100
        AudioPlaybackService.play_samples(sig, sample_rate=44100)

    def _run_filter_audio_analysis(self, play: bool = False) -> None:
        orig = self._get_filter_test_signal()
        fc = self.spin_filter_fc.value()
        q = self.spin_filter_q.value()
        kind_map = {0: "lowpass", 1: "highpass", 2: "bandpass", 3: "notch"}
        f_kind = kind_map.get(self.combo_filter_kind.currentIndex(), "lowpass")

        filtered = AudioFilterEngine.filter_audio(orig, filter_kind=f_kind, fc=fc, sample_rate=44100.0, q=q)
        self._current_audio_buffer = filtered
        self._current_audio_fs = 44100

        self.plot_audio_osc.set_audio(
            orig_samples=orig,
            proc_samples=filtered,
            sample_rate=44100,
            title=f"Filtrado Biquad {f_kind.upper()}: fc = {fc:.0f} Hz, Q = {q:.2f}",
        )
        self.plot_audio_spec.set_audio(filtered, sample_rate=44100)

        if play:
            AudioPlaybackService.play_samples(filtered, sample_rate=44100)

        html_out = [
            f"<h3>Filtrado Biquad SOS en Tiempo Real ({f_kind.upper()})</h3>",
            f"<p><b>Frecuencia de corte / sintonía fc</b>: <b>{fc:.1f} Hz</b> | <b>Factor Q</b>: <b>{q:.2f}</b><br>",
            f"<b>Topología</b>: Transposed Direct Form II (TDF2 de bajo ruido dinámico)</p>",
        ]
        self.txt_audio_res.setHtml("".join(html_out))

    def _load_wav_file_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Cargar Archivo WAV", "", "Archivos WAV (*.wav)")
        if not path:
            return
        try:
            samples, fs = load_wav_file(path)
            self._current_audio_buffer = samples
            self._current_audio_fs = fs
            dur_s = len(samples) / float(fs)
            self.lbl_wav_info.setText(f"Cargado: {dur_s:.2f} s, {fs} Hz ({len(samples)} muestras)")
            self.plot_audio_osc.set_audio(samples, sample_rate=fs, title=f"WAV: {path}")
            self.plot_audio_spec.set_audio(samples, sample_rate=fs)
            self.txt_audio_res.setHtml(f"<h3>Archivo WAV Cargado con Éxito</h3><p>Ruta: <code>{path}</code><br>Frecuencia de muestreo: <b>{fs} Hz</b> | Duración: <b>{dur_s:.2f} s</b></p>")
        except Exception as e:
            self.txt_audio_res.setHtml(f"<p style='color:{_C.error_ink};'>Error al cargar archivo WAV: {e}</p>")

    def _export_wav_file_dialog(self) -> None:
        if not self._current_audio_buffer:
            self.txt_audio_res.setHtml(f"<p style='color:{_C.error_ink};'>El buffer de audio está vacío. Genere o marque un tono primero.</p>")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Guardar Archivo WAV", "audio_export.wav", "Archivos WAV (*.wav)")
        if not path:
            return
        try:
            save_wav_file(path, self._current_audio_buffer, sample_rate=self._current_audio_fs)
            self.txt_audio_res.setHtml(f"<h3>Archivo WAV Exportado con Éxito</h3><p>Guardado en: <code>{path}</code></p>")
        except Exception as e:
            self.txt_audio_res.setHtml(f"<p style='color:{_C.error_ink};'>Error al exportar archivo WAV: {e}</p>")

    def _play_current_buffer(self) -> None:
        if self._current_audio_buffer:
            AudioPlaybackService.play_samples(self._current_audio_buffer, sample_rate=self._current_audio_fs)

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

