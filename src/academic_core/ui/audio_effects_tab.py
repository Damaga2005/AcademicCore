"""Pestana 11 (parte efectos): dither, filtros, WAV y reproduccion."""

from __future__ import annotations
from PySide6.QtWidgets import (
    QFileDialog,
)
from academic_core.ui.theme import live as _C
from academic_core.domain.circuits.signals.audio_lab import (
    AudioDitherQuantizer,
    AudioFilterEngine,
    AudioPlaybackService,
    DitherKind,
    load_wav_file,
    save_wav_file,
)


class AudioEffectsTabMixin:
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

