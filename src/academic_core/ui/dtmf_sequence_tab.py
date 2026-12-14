"""Pestana 11 (parte DTMF): secuencia DTMF y aliasing acustico."""

from __future__ import annotations
from academic_core.ui.theme import live as _C
from academic_core.domain.circuits.signals.audio_lab import (
    AcousticAliasingEngine,
    AudioPlaybackService,
    DTMFSequenceDialer,
    DTMFStreamDecoder,
)
from academic_core.domain.circuits.signals.dtmf import (
    DTMF_KEYPAD,
    detect_dtmf_key,
    generate_dtmf_tone,
)
from academic_core.domain.circuits.signals.model import Axis, Signal, SignalKind


class DtmfSequenceTabMixin:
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

