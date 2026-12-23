# SPDX-License-Identifier: MIT
"""Laboratorio de Señales y Sistemas (SignalsLabPanel).

El panel hereda una clase mixin por pestaña (sampling_tab, lti_zplane_tab,
convolution_tab, filter_design_tab, radar_tab, quantization_tab, fdm_tab,
trs_constellation_tab, trs_eye_tab, trs_noise_link_tab, audio_lab_tab,
fourier_synth_tab, stochastic_tab, wiener_tab, transforms_tab, ofdm_tab,
sync_sensors_tab) y conserva __init__/_init_ui.
"""

from __future__ import annotations
from typing import Optional
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QListWidget,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
from academic_core.application.signals_service import SignalsService
from academic_core.ui.sampling_tab import SamplingTabMixin
from academic_core.ui.lti_zplane_tab import LtiZplaneTabMixin
from academic_core.ui.convolution_tab import ConvolutionTabMixin
from academic_core.ui.filter_design_tab import FilterDesignTabMixin
from academic_core.ui.radar_tab import RadarTabMixin
from academic_core.ui.quantization_tab import QuantizationTabMixin
from academic_core.ui.fdm_tab import FdmTabMixin
from academic_core.ui.trs_constellation_tab import TrsConstellationTabMixin
from academic_core.ui.trs_eye_tab import TrsEyeTabMixin
from academic_core.ui.trs_link_budget_tab import TrsLinkBudgetTabMixin
from academic_core.ui.trs_stub_matching_tab import TrsStubMatchingTabMixin
from academic_core.ui.audio_synthesis_tab import AudioSynthesisTabMixin
from academic_core.ui.dtmf_sequence_tab import DtmfSequenceTabMixin
from academic_core.ui.audio_effects_tab import AudioEffectsTabMixin
from academic_core.ui.fourier_synth_tab import FourierSynthTabMixin
from academic_core.ui.stochastic_tab import StochasticTabMixin
from academic_core.ui.wiener_tab import WienerTabMixin
from academic_core.ui.transforms_tab import TransformsTabMixin
from academic_core.ui.ofdm_tab import OfdmTabMixin
from academic_core.ui.sync_sensors_tab import SyncSensorsTabMixin
from academic_core.ui.signals_calculators_tab import SignalsCalculatorsTabMixin
from academic_core.ui.signals_exercises_tab import SignalsExercisesTabMixin
from academic_core.ui.signals_practices_tab import SignalsPracticesTabMixin


class SignalsLabPanel(SamplingTabMixin, LtiZplaneTabMixin, ConvolutionTabMixin, FilterDesignTabMixin, RadarTabMixin, QuantizationTabMixin, FdmTabMixin, TrsConstellationTabMixin, TrsEyeTabMixin, TrsLinkBudgetTabMixin, TrsStubMatchingTabMixin, AudioSynthesisTabMixin, DtmfSequenceTabMixin, AudioEffectsTabMixin, FourierSynthTabMixin, StochasticTabMixin, WienerTabMixin, TransformsTabMixin, OfdmTabMixin, SyncSensorsTabMixin, SignalsCalculatorsTabMixin, SignalsExercisesTabMixin, SignalsPracticesTabMixin, QWidget):
    """Panel interactivo de Señales y Sistemas para AcademicCore."""

    def __init__(self, svc: Optional[SignalsService] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.svc = svc or SignalsService()
        self.setWindowTitle("Laboratorio de Señales y Sistemas")
        self._init_ui()

    # Acción primaria de cada una de las 20 prácticas, en orden de pestaña
    # (catálogo canónico: docs/labs/SIGNALS_UI_TABS.md).
    PRIMARY_RUNS = (
        "_run_sampling_analysis", "_run_lti_analysis", "_run_convolution", "_run_filter_design",
        "_run_radar_detection", "_run_quantization", "_run_fdm", "_run_trs_constellation",
        "_run_trs_eye", "_run_trs_noise_link", "_run_audio_lab_analysis",
        "_run_fourier_synth_analysis", "_run_stochastic", "_run_wiener", "_run_transforms",
        "_run_ofdm", "_run_sync_sensors", "_run_calculators", "_run_exercises", "_run_practices",
    )

    # Navegadores de informe de las 20 prácticas (uno por pestaña, en orden).
    REPORT_BROWSERS = (
        "txt_sampling_res", "txt_lti_res", "txt_conv_res", "txt_filter_res", "txt_radar_res",
        "txt_quant_res", "txt_fdm_res", "txt_trs_const_res", "txt_trs_eye_res", "txt_trs_link_res",
        "txt_audio_res", "txt_fourier_res", "txt_stochastic_res", "txt_wiener_res",
        "txt_transforms_res", "txt_ofdm_res", "txt_sync_res",
        "txt_calculators_res", "txt_exercises_res", "txt_practices_res",
    )

    def _install_report_style(self) -> None:
        from academic_core.ui.signals_report_style import install_report_style
        install_report_style(getattr(self, name) for name in self.REPORT_BROWSERS)

    def _run_all_reports(self) -> None:
        self._install_report_style()
        for name in self.PRIMARY_RUNS:
            getattr(self, name)()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt override
        """SIG-GAP-03: los informes usan clases cuya hoja se genera con los
        tokens del tema activo; Qt resuelve el CSS al analizar el HTML, así que
        al cambiar la paleta se reinstala la hoja y se regeneran los informes."""
        super().changeEvent(event)
        if (event.type() == QEvent.Type.PaletteChange and hasattr(self, "tabs")
                and not getattr(self, "_regenerating_reports", False)):
            self._regenerating_reports = True
            try:
                self._run_all_reports()
            finally:
                self._regenerating_reports = False

    def _init_ui(self) -> None:
        from academic_core.ui.workspace import ListStack, PageHeader, Panel
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)

        # Cabecera de la página (spec §6.4, §8.3): el título lo pone la ventana con la ruta;
        # el subtítulo sustituye al rótulo con estilo propio (D11). Cada práctica conserva
        # su propia acción primaria en su cuerpo (desviación D-9 del spec).
        self.page_header = PageHeader()
        self.page_header.set_subtitle("Laboratorio de Señales y Sistemas (ETSETB / UPC)")
        self.page_header.layout().setContentsMargins(12, 12, 12, 0)
        main_layout.addWidget(self.page_header)

        # Las 17 prácticas se eligen en el panel «Prácticas» (spec §7.4, D10); las
        # etiquetas no cambian.
        self.lista_practicas = QListWidget()
        self.lista_practicas.setAccessibleName("Prácticas del laboratorio de señales")
        self.tabs = ListStack(self.lista_practicas)
        self.tabs.addTab(self._create_sampling_tab(), "1. Muestreo y Aliasing")
        self.tabs.addTab(self._create_lti_zplane_tab(), "2. Sistemas LTI y Plano Z")
        self.tabs.addTab(self._create_convolution_tab(), "3. Convolución")
        self.tabs.addTab(self._create_filter_design_tab(), "4. Diseño de Filtros")
        self.tabs.addTab(self._create_radar_tab(), "5. Radar y Filtro Adaptado")
        self.tabs.addTab(self._create_quantization_tab(), "6. Cuantización ADC")
        self.tabs.addTab(self._create_fdm_tab(), "7. Modulación y FDM")
        self.tabs.addTab(self._create_trs_constellation_tab(), "8. TRS: Constelaciones I/Q y BER")
        self.tabs.addTab(self._create_trs_eye_tab(), "9. TRS: Banda Base y Ojo")
        self.tabs.addTab(self._create_trs_noise_link_tab(), "10. TRS: Ruido y Enlace RF")
        self.tabs.addTab(self._create_audio_lab_tab(), "11. Laboratorio Acústico y Audio Real")
        self.tabs.addTab(self._create_fourier_synth_tab(), "12. Síntesis de Fourier y Fenómeno de Gibbs")
        self.tabs.addTab(self._create_stochastic_tab(), "13. Procesos, Deteccion y Estimacion")
        self.tabs.addTab(self._create_wiener_tab(), "14. Wiener y Filtrado Adaptativo")
        self.tabs.addTab(self._create_transforms_tab(), "15. Transformadas y Compresion")
        self.tabs.addTab(self._create_ofdm_tab(), "16. OFDM, FEC y MIMO")
        self.tabs.addTab(self._create_sync_sensors_tab(), "17. Sincronizacion, Sensores y Punto Fijo")
        self.tabs.addTab(self._create_calculators_tab(), "18. Calculadoras (C1-C25) y Prototipos")
        self.tabs.addTab(self._create_exercises_tab(), "19. Ejercicios y Correccion")
        self.tabs.addTab(self._create_practices_tab(), "20. Practicas P0-P11 e Informes")
        # §19.7: nombres accesibles para los controles alcanzables con Tab
        from academic_core.ui.signals_accessibility import name_page_controls
        for i in range(self.tabs.count()):
            name_page_controls(self.tabs.widget(i), self.tabs.tabText(i))

        practicas = Panel("Prácticas")
        practicas.add(self.lista_practicas, 1)
        practicas.setFixedWidth(240)
        trabajo = Panel()
        trabajo.add(self.tabs, 1)
        cuerpo = QSplitter(Qt.Orientation.Horizontal)
        cuerpo.addWidget(practicas)
        cuerpo.addWidget(trabajo)
        cuerpo.setStretchFactor(1, 1)
        cuerpo.setChildrenCollapsible(False)
        main_layout.addWidget(cuerpo, 1)

        # Pre-populate all tabs with initial analytical curves
        self._run_all_reports()

        # SIG-GAP-01: exportación vectorial (SVG) desde la UI en cada gráfica.
        from academic_core.ui.plot_svg_export import install_svg_export
        self.svg_export_widgets = install_svg_export(self)
