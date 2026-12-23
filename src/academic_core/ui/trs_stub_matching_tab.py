"""Pestana 10 (parte stubs): adaptacion con stubs, barrido y Touchstone."""

from __future__ import annotations

import html

from PySide6.QtWidgets import (
    QFileDialog,
)

from academic_core.domain.signals.errors import SignalsError


class TrsStubMatchingTabMixin:
    def _apply_trs_stub_preset(self) -> None:
        idx = self.combo_trs_stub_preset.currentIndex()
        if idx == 0:  # Dipol 2.4 GHz (73 + j42.5)
            self.spin_trs_rl.setValue(73.0)
            self.spin_trs_xl.setValue(42.5)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(2400.0)
            self.spin_trs_vf.setValue(0.66)
        elif idx == 1:  # Inductiva (25 + j50)
            self.spin_trs_rl.setValue(25.0)
            self.spin_trs_xl.setValue(50.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(2400.0)
            self.spin_trs_vf.setValue(0.66)
        elif idx == 2:  # Capacitiva (30 - j40)
            self.spin_trs_rl.setValue(30.0)
            self.spin_trs_xl.setValue(-40.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(2400.0)
            self.spin_trs_vf.setValue(0.66)
        elif idx == 3:  # Resistiva alta (120 + j0)
            self.spin_trs_rl.setValue(120.0)
            self.spin_trs_xl.setValue(0.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(1000.0)
            self.spin_trs_vf.setValue(0.70)
        elif idx == 4:  # Càrrega baixa (15 + j10)
            self.spin_trs_rl.setValue(15.0)
            self.spin_trs_xl.setValue(10.0)
            self.spin_trs_z0.setValue(50.0)
            self.spin_trs_rf_freq.setValue(1800.0)
            self.spin_trs_vf.setValue(0.66)
        self._run_trs_stub_matching()

    def _run_trs_stub_matching(self) -> None:
        if not hasattr(self, "spin_trs_rl"):
            return

        rl = self.spin_trs_rl.value()
        xl = self.spin_trs_xl.value()
        z0 = self.spin_trs_z0.value()
        f_mhz = self.spin_trs_rf_freq.value()
        f_hz = f_mhz * 1e6
        vf = self.spin_trs_vf.value()
        vp = self.svc.phase_velocity_from_velocity_factor(vf)

        top_str = "shunt" if self.combo_trs_topology.currentIndex() == 0 else "series"
        term_str = "short" if self.combo_trs_stub_term.currentIndex() == 0 else "open"

        z_load = complex(rl, xl)
        rep = self.svc.trs_rf_single_stub(
            z_load=z_load,
            z0=z0,
            f_hz=f_hz,
            vp=vp,
            topology=top_str,
            stub_type=term_str,
        )
        self.last_stub_report = rep

        # Update Smith Chart
        if hasattr(self, "plot_trs_smith"):
            z_norm = self.svc.normalized_impedance(complex(rl, xl), z0)
            self.plot_trs_smith.set_load_impedance(r_norm=z_norm.real, x_norm=z_norm.imag, z0=z0)
            if rep.solutions:
                self.plot_trs_smith.set_matching_trajectory(rep.trajectory_solution1)
                self.last_stub_solution = rep.solutions[0]

        if hasattr(self, "plot_tabs_trs"):
            self.plot_tabs_trs.setCurrentIndex(1)

        lam_mm = rep.wavelength_m * 1000.0
        gamma_l = rep.gamma_load
        mag_gamma, ang_deg = self.svc.reflection_polar_deg(gamma_l)
        rl_db = self.svc.return_loss_db_from_load(complex(rl, xl), z0)
        z_norm_txt = self.svc.normalized_impedance(complex(rl, xl), z0)

        html_out = [
            "<h3>Adaptació d'Impedàncies amb Stub Simple (Single-Stub Tuner)</h3>",
            f"<p><b>Càrrega Z_L</b>: <b>{rl:.1f} {'+' if xl >= 0 else '-'} j{abs(xl):.1f} Ω</b> | "
            f"<b>Z0</b>: <b>{z0:.1f} Ω</b> | <b>Freqüència</b>: <b>{f_mhz:.1f} MHz</b> | <b>VF</b>: <b>{vf:.2f}</b></p>",
            f"<p><b>Coeficient de Reflexió Desadaptat |Γ_L|</b>: <b>{mag_gamma:.4f} ∠{ang_deg:.1f}°</b> | "
            f"<b>ROE inicial</b>: <b>{rep.vswr_unmatched:.2f}</b> | <b>Pèrdues de Retorn (RL)</b>: <b>{rl_db:.1f} dB</b></p>",
            f"<p><b>Longitud d'Ona Guíada λ</b>: <b>{lam_mm:.2f} mm</b> (vp = {vp / 1e8:.2f}·10⁸ m/s)</p>",
            "<hr>",
            f"<h4>Solucions de Disseny ({self.combo_trs_topology.currentText()} - {self.combo_trs_stub_term.currentText()}):</h4>",
            "<table class='grid' border='1' cellspacing='0' cellpadding='6'>",
            "<tr class='th-acc'>"
            "<th>Solució</th><th>Distància d (λ)</th><th>Distància d (mm)</th>"
            "<th>Longitud Stub l (λ)</th><th>Longitud Stub l (mm)</th><th>Susceptància / Reactància</th><th>Z_in Matched</th></tr>",
        ]

        for s in rep.solutions:
            d_mm = s.distance_m * 1000.0
            l_mm = s.stub_length_m * 1000.0
            tag = "<b>Principal (Més curta)</b>" if s.solution_index == 1 else "Alternativa"
            html_out.append(
                f"<tr>"
                f"<td>{tag}</td>"
                f"<td><b>{s.distance_lambda:.4f} λ</b></td>"
                f"<td><b>{d_mm:.2f} mm</b></td>"
                f"<td><b>{s.stub_length_lambda:.4f} λ</b></td>"
                f"<td><b>{l_mm:.2f} mm</b></td>"
                f"<td>{s.stub_susceptance:+.3f}</td>"
                "<td class='ok b'>50.0 + j0.0 Ω (ROE=1.00)</td>"
                f"</tr>"
            )

        html_out.extend([
            "</table>",
            "<hr>",
            "<h4>Procediment sobre la Carta de Smith:</h4>",
            "<ol>",
            f"<li><b>Punt de Càrrega</b>: Situar z_L = {z_norm_txt.real:.2f} {'+' if z_norm_txt.imag >= 0 else '-'} j{abs(z_norm_txt.imag):.2f}. En paral·lel, calcular y_L.</li>",
            "<li><b>Rotació cap al Generador</b>: Avançar una distància <i>d</i> al llarg de la línia sobre el cercle de |Γ| constant (cercle de ROE) fins a tallar la circumferència de conductància unitat <b>g = 1</b>.</li>",
            "<li><b>Cancel·lació de Susceptància</b>: Connectar l'stub de longitud <i>l</i> per aportar la susceptància oposada <i>-j*b</i>, traslladant el punt directament al <b>centre de la Carta de Smith (1 + j0)</b>.</li>",
            "</ol>",
        ])
        self.txt_trs_link_res.setHtml("".join(html_out))

    def _run_trs_stub_sweep(self) -> None:
        if not hasattr(self, "spin_trs_rl"):
            return

        if not self.last_stub_solution:
            self._run_trs_stub_matching()

        if not self.last_stub_solution:
            return

        rl = self.spin_trs_rl.value()
        xl = self.spin_trs_xl.value()
        z0 = self.spin_trs_z0.value()
        f_mhz = self.spin_trs_rf_freq.value()
        f_hz = f_mhz * 1e6
        vf = self.spin_trs_vf.value()
        vp = self.svc.phase_velocity_from_velocity_factor(vf)

        top_str = "shunt" if self.combo_trs_topology.currentIndex() == 0 else "series"
        term_str = "short" if self.combo_trs_stub_term.currentIndex() == 0 else "open"

        # Sweep from 0.5 * f0 to 1.5 * f0 (101 points)
        f_start = 0.5 * f_hz
        f_stop = 1.5 * f_hz
        sweep = self.svc.trs_rf_simulate_stub_network(
            f_start_hz=f_start,
            f_stop_hz=f_stop,
            n_points=101,
            z_load=complex(rl, xl),
            z0=z0,
            vp=vp,
            solution=self.last_stub_solution,
            topology=top_str,
            stub_type=term_str,
        )
        self.last_s_sweep = sweep

        if hasattr(self, "plot_trs_sparam"):
            self.plot_trs_sparam.set_sweep(sweep)

        if hasattr(self, "plot_trs_smith"):
            self.plot_trs_smith.set_frequency_sweep(sweep.s11_complex, sweep.frequencies_hz)

        if hasattr(self, "plot_tabs_trs"):
            self.plot_tabs_trs.setCurrentIndex(2)

        f_dip, s11_dip = sweep.min_s11()
        flow, fhigh, bw_10db = sweep.bandwidth_below_threshold(-10.0)
        bw_pct = self.svc.fractional_bandwidth_pct(bw_10db, f_hz)

        html_out = [
            "<h3>Simulació de Resposta en Freqüència i Paràmetres S</h3>",
            f"<p><b>Freqüència de ressonància (mínim S11)</b>: <b>{f_dip / 1e6:.2f} MHz</b> amb <b>{s11_dip:.1f} dB</b> de reflexió.</p>",
            f"<p><b>Ample de Banda Operatiu (S11 ≤ -10 dB / ROE ≤ 1.92)</b>: <b>{bw_10db / 1e6:.2f} MHz</b> ({bw_pct:.1f}% d'ample de banda fraccional).</p>",
            f"<p><b>Rangs de Banda Passant</b>: [{flow / 1e6:.2f} MHz — {fhigh / 1e6:.2f} MHz]</p>",
            "<p>Els resultats es mostren a la pestanya <i>'Paràmetres S (dB)'</i> i la trajectòria polar a la <i>'Carta de Smith RF'</i>.</p>",
        ]
        self.txt_trs_link_res.setHtml("".join(html_out))

    def _export_touchstone_s2p(self) -> None:
        if self.last_s_sweep is None:
            self._run_trs_stub_sweep()

        if self.last_s_sweep is None:
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar Paràmetres S a Touchstone (.s2p)",
            "stub_matched_network.s2p",
            "Touchstone v1.1 (*.s2p);;All Files (*)",
        )
        if not filename:
            return

        header_notes = (
            f"Generated by AcademicCore SIGNALS_LAB\n"
            f"Topology: {self.combo_trs_topology.currentText()} - {self.combo_trs_stub_term.currentText()}\n"
            f"Z_load = {self.spin_trs_rl.value():.1f} + j{self.spin_trs_xl.value():.1f} Ohm, Z0 = {self.spin_trs_z0.value():.1f} Ohm"
        )
        # dB cannot represent an exactly null parameter: the writer refuses it,
        # and the export falls back to real/imaginary instead of crashing
        # (2026-12-20, SIG-GAP-03: the error was uncaught).
        s2p_text, fmt_used, first_error = None, None, None
        for fmt in ("DB", "RI"):
            try:
                s2p_text = self.svc.trs_rf_export_s2p(
                    sweep=self.last_s_sweep,
                    freq_unit="GHZ",
                    format_type=fmt,
                    r_ref=self.spin_trs_z0.value(),
                    comment_header=header_notes,
                )
                fmt_used = fmt
                break
            except (SignalsError, ValueError) as exc:
                first_error = first_error or exc
        if s2p_text is None:
            self.txt_trs_link_res.append(f"<p class='err'><b>No s'ha pogut exportar el Touchstone:</b> {html.escape(str(first_error))}</p>")
            return
        if fmt_used != "DB":
            self.txt_trs_link_res.append(f"<p class='acc'>Format RI en lloc de dB: {html.escape(str(first_error))}</p>")

        with open(filename, "w", encoding="utf-8") as f:
            f.write(s2p_text)

        self.txt_trs_link_res.append(f"<p class='ok'><b>Fletxer Touchstone exportat correctament:</b> {filename}</p>")

    def _import_touchstone_s2p(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Importar Fitxer Touchstone (.s2p)",
            "",
            "Touchstone Files (*.s2p *.s1p *.s*p);;All Files (*)",
        )
        if not filename:
            return

        with open(filename, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        sweep = self.svc.trs_rf_parse_s2p(content)
        self.last_s_sweep = sweep

        if hasattr(self, "plot_trs_sparam"):
            self.plot_trs_sparam.set_sweep(sweep)

        if hasattr(self, "plot_trs_smith"):
            self.plot_trs_smith.set_frequency_sweep(sweep.s11_complex, sweep.frequencies_hz)

        if hasattr(self, "plot_tabs_trs"):
            self.plot_tabs_trs.setCurrentIndex(2)

        f_min = min(sweep.frequencies_hz)
        f_max = max(sweep.frequencies_hz)
        f_dip, s11_dip = sweep.min_s11()

        html_out = [
            f"<h3>Fitxer Touchstone Carregat: {filename}</h3>",
            f"<p><b>Punts mesurats</b>: <b>{len(sweep.frequencies_hz)}</b> | "
            f"<b>Rang de Freqüències</b>: <b>{f_min / 1e6:.2f} MHz — {f_max / 1e6:.2f} MHz</b></p>",
            f"<p><b>Mínim de S11 (Dip de Ressonància)</b>: <b>{s11_dip:.1f} dB @ {f_dip / 1e6:.2f} MHz</b></p>",
            "<p>Gràfiques actualitzades a la pestanya <i>'Paràmetres S (dB)'</i> i <i>'Carta de Smith RF'</i>.</p>",
        ]
        self.txt_trs_link_res.setHtml("".join(html_out))

