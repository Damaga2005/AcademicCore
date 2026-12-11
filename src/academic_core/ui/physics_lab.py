# SPDX-License-Identifier: MIT
"""Laboratorio de Física (PHYSICS_LAB): Interfaz gráfica y panel interactivo.
Proporciona un entorno visual interactivo para explorar, parametrizar y calcular
las 198 operaciones físicas registradas del catálogo de AcademicCore:
- Selector por dominios físicos (Mecánica, Ondas, Termodinámica, Electromagnetismo,
  Óptica, Cuántica, Semiconductores, Fluidos y Exámenes UPC).
- Editor de parámetros estructurados JSON con carga automática de muestras canónicas.
- Ejecución con contratos unificados, verificación honesta (Sellos VERIFIED / DISCREPANT).
- Visualizador interactivo de trazas analíticas paso a paso con justificación física (campo 'why').
- Vista de resultados con magnitudes, unidades del Sistema Internacional e hipótesis validadas.
"""
from __future__ import annotations
import html
import json
from typing import Any
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED
from academic_core.ui import theme
from academic_core.ui.latex_view import MODO_LATEX, MODO_TEXTO, LatexStepsView
from academic_core.ui.lab_view import PlotView
from academic_core.domain.circuits.physics import calculadoras, enunciado, muestras
from academic_core.domain.circuits.physics.contrato import ResultadoFisica
BLOQUES_FISICA: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("01 · Cinemática 1D/3D y Relativa", (
        "analisis_datos_discretos_1d", "integrar_aceleracion_1d", "componentes_intrinsecas",
        "movimiento_relativo_rotatorio", "cinematica_polar", "cruce_rio_relativo",
        "calculadora_cinematica_general_3d", "calculadora_cinematica_mru_mrua_parabolico", "calculadora_moviment_circular_mcu_mcua",
        "calculadora_fisica_relativista_especial",
    )),
    ("02 · Dinámica de Newton y Rozamiento", (
        "leyes_newton", "gravedad_efectiva", "cuna_sin_rozamiento",
        "friccion_viscosa_1d", "impulso_y_momento_lineal", "calculadora_dinamica_newton_general",
        "curva_peraltada_rozamiento", "escalera_apoyada_estatica",
        "viga_biapoyada_cargas",
        "equilibrio_general_2d",
        "equilibrio_general_3d",
    )),
    ("03 · Trabajo, Energía y Conservación", (
        "calculadora_energia_pozo_potencial_general", "trabajo_y_potencia", "trabajo_circulacion_poligonal",
        "analisis_pozo_potencial_1d", "pendulo_vertical_huygens", "despegue_cupula_esferica",
        "potencial_lennard_jones", "talud_cilindrico_despegue",
    )),
    ("04 · Sistemas de Partículas y Colisiones", (
        "centro_de_masas_discreto", "calculadora_sistemes_particules_colisions_general", "centro_de_masas_continuo",
        "momento_cinetico_sistema", "masa_reducida_y_dos_cuerpos", "centro_masas_barra_no_uniforme",
        "teorema_konig_energia", "energia_solido_rodante", "colision_dos_cuerpos_1d",
        "colision_masa_pesada", "choque_con_muelle_1d",
    )),
    ("05 · Rotación y Sólido Rígido", (
        "calculadora_solido_rigido_rodadura_general",
        "tensor_inercia_rotacion_3d",
        "rotacion_libre_euler_general",
        "precesion_y_rotacion_libre", "momento_cinetico_particula", "momento_fuerza_y_fuerzas_centrales",
        "rotacion_radio_variable", "momento_inercia_geometrias", "teorema_steiner",
        "momento_inercia_compuesto", "rodadura_rueda", "rodadura_billar",
        "rodadura_plano_inclinado", "frenado_zapata_cilindro", "atwood_con_inercia_polea",
        "cilindro_deslizamiento_a_rodadura",
    )),
    ("06 · Oscilaciones y Ondas Mecánicas", (
        "oscilador_armonico_simple", "oscilador_amortiguado", "calculadora_ona_mecanica_corda",
        "calculadora_ones_estacionaries_tubs",
        "ondas_dispersion_viga",
        "oscilador_forzado_estacionario",
        "osciladores_acoplados_modos_normales",
        "transmisibilidad_vibracion", "membrana_circular_modos", "membrana_rectangular_modos",
        "calculadora_vibracions_ones_harmonica_optica",
    )),
    ("07 · Acústica y Efecto Doppler", (
        "calculadora_acustica_i_decibels", "calculadora_doppler_acustic",
        "acustica_potencia_directividad", "batidos_ondas",
        "espectro_ruido_acustico",
    )),
    ("08 · Termodinámica y Transferencia de Calor", (
        "radiacion_stefan_boltzmann", "calculadora_termodinamica_processos_cicles_general", "equilibrio_termico_contacto",
        "conduccion_termica_fourier", "conduccion_cilindrica_transitorio", "ley_desplazamiento_wien",
        "conveccion_termica", "gas_ideal_estado", "equiparticion_energia_gas",
        "proceso_termodinamico", "ciclo_carnot", "ciclo_otto",
        "oscilaciones_piston_gas", "variacion_entropia_gas_ideal", "entropia_boltzmann",
        "distribucion_maxwell_boltzmann_velocidades", "distribucion_maxwell_boltzmann_energias", "atmosfera_barometrica_distribucion",
        "niveles_poblacion_boltzmann",
        "exergia_flujo_gas_ideal",
        "destruccion_exergia_proceso", "ciclos_termicos_avanzados",
        "intercambiador_calor_ntu",
        "balance_volumen_control", "numeros_adimensionales",
        "aleta_e_intercambiador_cruzado", "cambio_fase_energia",
    )),
    ("09 · Gravitación, Órbitas y Mecánica de Fluidos", (
        "calculadora_gravitacio_kepler_orbites", "calculadora_maniobres_hohmann", "calculadora_hidrostatica_arquimedes",
        "calculadora_hidrodinamica_bernoulli_poiseuille", "calculadora_camp_gravitatori_newtonia",
        "elasticidad_deformacion",
        "elasticidad_poisson_corte",
        "tensor_tensiones_2d", "histeresis_magnetica_puntos", "plasticidad_endurecimiento_puntos",
        "fuerza_hidrostatica_plana",
        "tension_superficial_presion",
        "perdida_carga_darcy", "mareas_potencial_efectivo",
        "potencial_efectivo_orbita",
    )),
    ("10 · Electrostática y Potencial", (
        "calculadora_electrostatica_continua_simetries", "calculadora_potencial_camp_3d_poisson", "canvi_base_cilindriques_esferiques",
        "dipol_electric_eixos", "potencial_sistema_carregues_puntuals", "energia_electrostica_sistema_puntual",
        "potencial_distribucions_continues_canoniques", "calculadora_distribucio_lineal_general", "calculadora_electromagnetisme_canonico_pau",
    )),
    ("11 · Conductores, Capacidad y Dieléctricos", (
        "calculadora_conductors_i_capacitat_general", "condensador_multicapa_dielectrics", "escorca_dielectrica_carrega_puntual",
        "condensador_amb_placa_conductora_intermitja", "equilibri_conductors_esferics_connectats", "ruptura_dielectrica_van_der_graaff",
        "capacitat_geometries_fonamentals", "energia_densitat_i_forca_condensador", "associacio_condensadors_circuits",
        "reconnexio_condensadors_dissipacio", "condensador_amb_dielectric_polaritzacio", "indicador_capacitiu_combustible",
    )),
    ("12 · Corriente Continua y Conducción", (
        "conductor_bimetal_lic_coaxial_paral_lel", "velocitat_deriva_densitat_corrent", "resistencia_geometria_temperatura",
        "balanc_potencia_fem_bateria", "maxima_transferencia_potencia", "associacio_resistencies_xarxes",
        "lleis_kirchhoff_malles_nusos", "transitori_circuit_rc_carrega_descarrega", "adaptacio_galvanometre_amperimetre_voltimetre",
    )),
    ("13 · Magnetostática y Fuentes de Campo", (
        "espira_poligonal_regular_biot_savart", "calculadora_magnetostatica_corrents_general", "forca_lorentz_particula_i_fil",
        "moviment_carrega_camp_magnetic", "selector_velocitats_wien", "experiment_thomson_relacio_qm",
        "espectrometre_masses_separacio_isotops", "ciclotro_energia_i_frequencia", "moment_dipolar_magnetic_i_efecte_hall",
        "biot_savart_carrega_i_element_corrent", "espira_circular_i_bobina_helmholtz", "camp_fil_rectilini_i_espira_poligonal",
        "forca_entre_fils_paral_lels_i_balanca_corrent", "llei_ampere_geometries_simetriques", "solenoide_camp_interior_i_extrems",
        "magnetisme_materia_susceptibilitat_curie",
    )),
    ("14 · Inducción Electromagnética y Energía", (
        "cable_coaxial_energia_magnetica_densitat", "cable_coaxial_poynting_dissipacio", "cilindre_corrent_azimutal_faraday_poynting",
        "calculadora_induccio_i_acoblament_general", "llei_faraday_camp_induit_no_conservatiu", "fem_moviment_vareta_rails_frenat",
        "generador_corrent_altern_i_bobina_giratoria", "autoinduccio_geometries_canoniques", "inductancia_mutua_solenoides",
        "energia_densitat_magnetica_inductor", "transitori_circuit_rl_i_superconductivitat",
    )),
    ("15 · Maxwell, Ondas EM y Fotónica", (
        "calculadora_ona_plana_general",
        "potenciales_gauge",
        "verificacion_contorno_interfaz", "campo_cercano_lejano_dipolo",
        "calculadora_polsos_electromagnetics", "calculadora_medis_estratificats_slabs",
        "calculadora_poynting_i_medis_general", "calculadora_sensors_triangulacio_multicami", "calculadora_camps_curvilinis_i_vectors",
        "enlace_optico_modulado",
        "calculadora_polaritzacio_i_cascada_retardadors", "corrent_desplacament_camp_induit_condensador", "equacions_maxwell_sistema_integral",
        "ona_electromagnetica_plana_relacions", "vector_poynting_i_intensitat", "pressio_radiacio_i_propulsio_fotonica",
        "antena_dipol_radiacio_i_espectre", "operadors_diferencials_maxwell", "ona_pulsada_parametres_i_fwhm",
        "ona_plana_direccio_arbitraria_i_retards", "lamina_corrent_emissio_ones_hertz", "transformacio_camps_coordenades_curvilinies",
        "descomposicio_vectorial_i_projeccio", "conversio_temporal_fasorial_i_poynting", "espectre_freq_i_propagacio_medi",
        "ona_plana_1d_harmonico_medi", "ona_plana_3d_complexa_transversalitat", "inversio_parametres_ona_plana_i_potencia",
        "ona_plana_medi_permetivitat_i_potencia_ajustada", "ona_plana_triada_ortogonal_camp_i_propagacio", "flux_potencia_superficie_finita_apertura",
        "reconstruccio_ona_restriccions_geometriches", "ona_plana_condicions_contorn_fase_i_polaritzacio", "calculadora_emissio_superficial_corrent",
    )),
    ("16 · Óptica Geométrica y Matricial ABCD", (
        "calculadora_snell_reflexio_total", "calculadora_lents_primes_i_dioptres", "calculadora_optica_matricial_abcd",
        "instrumentos_opticos_aumentos", "aberracion_esferica_lente",
        "aberracion_cromatica_lente",
    )),
    ("17 · Óptica Ondulatoria y Polarización", (
        "calculadora_interferencia_young_films", "calculadora_difraccio_fraunhofer_i_xarxes", "calculadora_polaritzacio_malus_brewster",
        "difraccio_obertura_i_criteri_ona_plana",
    )),
    ("18 · Física Cuántica y Semiconductores", (
        "calculadora_radiacio_cos_negre_planck", "calculadora_efecte_fotoelectric_compton", "calculadora_schrodinger_pou_i_tunel",
        "calculadora_semiconductors_fermi_i_dopatge", "calculadora_fisica_nuclear_i_particules",
        "semiconductor_canonico", "banda_parabolica_dos",
        "transporte_semiconductor_canonico", "union_pn_canonica", "heterounion_bandas",
        "recombinacion_srh", "contacto_metal_semiconductor",
        "superconductor_criticos",
        "cristalografia_reticular", "difusion_arrhenius", "vacantes_concentracion",
        "fracciones_fase_palanca", "masas_efectivas_dos", "cuasi_fermi_no_equilibrio",
        "niveles_atomicos_hidrogenoides", "colision_relativista_conservacion",
    )),
    ("19 · Problemas Canónicos de Exámenes UPC", (
        "esferes_conductores_closca_connexio_terra", "densitat_volum_no_uniforme_esfera_cilindre", "distribucio_lineal_no_uniforme_arc_varetes",
        "potencial_polinomic_i_flux_cub", "fil_indefinit_espira_rectangular_forca_i_fem", "solenoide_amb_espira_giratoria_acoblament",
        "ona_electromagnetica_propagacio_arbitraria",
    )),
    ("20 · Incidencia, Contornos, Guías y Medios con Pérdidas", (
        "calculadora_incidencia_oblicua_i_conductors", "calculadora_guia_ones_rectangular_i_slab", "calculadora_medis_amb_perdues_general",
        "incidencia_normal_dielectric_reflexio_transmissio", "multiples_reflexions_slab_dielectric", "radar_pulsat_abast_atenuacio_i_ambiguitat",
        "triangulacio_radar_directe_i_reflexio_terra", "escalfament_termic_pols_electromagnetic",
        "fibra_optica_parametros",
        "litografia_resolucion_dosis", "guia_canal_efectivo",
        "fibra_dispersion_modal",
    )),
    ("21 · Metrología Experimental y Errores", (
        "propagacion_errores", "estadistica_experimental",
        "regresion_experimental", "calibracion_instrumento",
        "integrador_edo_convergencia", "simulacion_calor_1d_explicita",
    )),
)
def paso_html(paso) -> str:
    """Renderiza un paso analítico de la traza física en HTML accesible."""
    t = theme.current_tokens()
    filas = [
        f"<h4 style='margin:4px 0;'>{html.escape(paso.label)}</h4>",
        f"<p style='color:{t.secondary}; font-size:11px; margin:2px 0;'>Regla: <code>{html.escape(paso.rule)}</code></p>",
    ]
    if paso.before:
        filas.append(f"<p style='margin:4px 0;'><b>Condición inicial / Antes:</b> {html.escape(paso.before)}</p>")
    if paso.after:
        filas.append(f"<p style='margin:4px 0;'><b>Resultado analítico / Después:</b> {html.escape(paso.after)}</p>")
    if paso.why:
        filas.append(f"<p style='margin:4px 0; background:{t.info_bg}; padding:4px; border-left:3px solid {t.accent};'><b>Justificación física:</b> {html.escape(paso.why)}</p>")
    return "".join(filas)
#: texto del visor cuando aún no hay pasos
SIN_PASOS_HTML = "<p>Selecciona una operación y calcula para ver el desarrollo paso a paso.</p>"
class VisorTrazaFisica(QWidget):
    """Panel de navegación secuencial e interactivo de pasos de resolución analítica.
    Fase 2 (tanda Física-A): el paso actual se muestra en ``LatexStepsView``. Con
    «Fórmulas» marcado (por defecto) un paso con ``latex`` se tipografía con KaTeX y,
    debajo, se mantienen los datos y resultados en texto (``con_datos``); sin marcar,
    o sin QtWebEngine, todo en texto. La vista web se crea con el primer paso.
    ``paso_html`` se conserva como función pública (HTML del paso sin fórmula).
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pasos: list[Any] = []
        self.lista = QListWidget()
        self.lista.setAccessibleName("Lista de pasos analíticos de física")
        self.detalle = LatexStepsView(perezosa=True, con_datos=True)
        self.detalle.setAccessibleName("Detalle de la justificación física del paso")
        self.formulas = QCheckBox("&Fórmulas")
        self.formulas.setChecked(True)
        self.formulas.setAccessibleName("Mostrar las fórmulas tipografiadas")
        self.formulas.setToolTip("Tipografía LaTeX (KaTeX); sin marcar, los pasos en texto")
        self.formulas.toggled.connect(
            lambda si: self.detalle.set_modo(MODO_LATEX if si else MODO_TEXTO))
        # Iconos Lucide en vez de símbolos (spec §5, D17).
        from academic_core.ui.workspace import button_icon
        self.btn_ant = button_icon(QPushButton("Anterior"), "chevron-left")
        self.btn_sig = button_icon(QPushButton("Siguiente"), "chevron-right")
        self.btn_sig.setLayoutDirection(Qt.LayoutDirection.RightToLeft)  # el icono, detrás
        self.btn_reprod = button_icon(QPushButton("Reproducir"), "play")
        self.posicion = QLabel("Sin pasos")
        barra = QHBoxLayout()
        barra.addWidget(self.btn_ant)
        barra.addWidget(self.btn_sig)
        barra.addWidget(self.btn_reprod)
        barra.addWidget(self.posicion)
        barra.addStretch(1)
        barra.addWidget(self.formulas)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self.lista)
        split.addWidget(self.detalle)
        split.setSizes([260, 440])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(barra)
        layout.addWidget(split, 1)
        self.timer = QTimer(self)
        self.timer.setInterval(1200)
        self.timer.timeout.connect(self._avanza)
        self.btn_ant.clicked.connect(lambda: self.ir(self.lista.currentRow() - 1))
        self.btn_sig.clicked.connect(lambda: self.ir(self.lista.currentRow() + 1))
        self.btn_reprod.clicked.connect(self.reproducir)
        self.lista.currentRowChanged.connect(self._mostrar)
        self._mostrar(-1)
    def _boton_reproducir(self, sonando: bool) -> None:
        from academic_core.ui.workspace import button_icon
        self.btn_reprod.setText("Pausa" if sonando else "Reproducir")
        button_icon(self.btn_reprod, "square" if sonando else "play")
    def actualizar_traza(self, traza) -> None:
        self.timer.stop()
        self._boton_reproducir(False)
        self.pasos = list(traza.steps) if traza else []
        self.lista.clear()
        for i, p in enumerate(self.pasos):
            self.lista.addItem(f"{i + 1}. {p.label}")
        self.ir(0 if self.pasos else -1)
    def ir(self, i: int) -> None:
        if not self.pasos:
            self._mostrar(-1)
            return
        self.lista.setCurrentRow(max(0, min(i, len(self.pasos) - 1)))
    def reproducir(self) -> None:
        if self.timer.isActive():
            self.timer.stop()
            self._boton_reproducir(False)
            return
        if self.lista.currentRow() >= len(self.pasos) - 1:
            self.ir(0)
        self._boton_reproducir(True)
        self.timer.start()
    def _avanza(self) -> None:
        if self.lista.currentRow() >= len(self.pasos) - 1:
            self.reproducir()
            return
        self.ir(self.lista.currentRow() + 1)
    def _mostrar(self, i: int) -> None:
        hay = 0 <= i < len(self.pasos)
        self.detalle.set_pasos([self.pasos[i]] if hay else [])
        if not hay:
            self.detalle.texto.setHtml(SIN_PASOS_HTML)
        self.posicion.setText(f"Paso {i + 1} de {len(self.pasos)}" if hay else "Sin pasos")
        self.btn_ant.setEnabled(hay and i > 0)
        self.btn_sig.setEnabled(hay and i < len(self.pasos) - 1)
        self.btn_reprod.setEnabled(len(self.pasos) > 1)
class PhysicsLabPanel(QWidget):
    """Panel principal del Laboratorio de Física de AcademicCore."""
    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._resultado_actual: ResultadoFisica | None = None
        # -- Selector de Bloque y Operación --
        self.bloque_combo = QComboBox()
        self.bloque_combo.setAccessibleName("Dominio o bloque temático de física")
        for b_name, _ in BLOQUES_FISICA:
            self.bloque_combo.addItem(b_name)
        self.op_combo = QComboBox()
        self.op_combo.setAccessibleName("Operación física")
        self.buscador = QCompleter(list(calculadoras.OPERACIONES.keys()))
        self.buscador.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.buscador.setFilterMode(Qt.MatchFlag.MatchContains)
        self.op_combo.setCompleter(self.buscador)
        self.btn_cargar_muestra = QPushButton("Cargar muestra")
        self.btn_cargar_muestra.setToolTip("Carga la muestra canónica y certificada de esta operación física")
        # Sin emoji y con el atajo en el tooltip (spec §8.1, D17).
        self.btn_calcular = QPushButton("Calcular")
        self.btn_calcular.setProperty("class", "primary")
        self.btn_calcular.setToolTip("Calcula la operación con los parámetros de entrada (Ctrl+Intro)")
        # Atajo Ctrl+Intro para calcular
        self.shortcut_calc = QShortcut(QKeySequence("Ctrl+Return"), self)
        self.shortcut_calc.activated.connect(self.ejecutar_calculo)
        # -- Panel «Configuración»: Dominio y Operación apilados, etiqueta encima (spec §8.1, D15, D8) --
        from academic_core.ui.workspace import PageHeader, Panel, Tabs
        configuracion = Panel("Configuración")
        for texto, combo in (("Dominio", self.bloque_combo), ("Operación", self.op_combo)):
            etiqueta = QLabel(texto)
            etiqueta.setProperty("role", "key")
            etiqueta.setBuddy(combo)
            configuracion.add(etiqueta)
            configuracion.add(combo)
            # El ancho lo pone el panel, no el texto más largo de la lista.
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(12)
        # -- Panel «Parámetros de entrada (JSON)» --
        self.editor_entrada = QPlainTextEdit()
        self.editor_entrada.setAccessibleName("Parámetros de entrada de la operación física en formato JSON")
        self.editor_entrada.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        # -- Asistente de enunciado: sugiere operación y pre-rellena datos --
        self.editor_enunciado = QPlainTextEdit()
        self.editor_enunciado.setAccessibleName("Enunciado del ejercicio en texto")
        self.editor_enunciado.setMaximumHeight(96)
        self.btn_sugerir_enunciado = QPushButton("Sugerir operación y datos")
        self.btn_sugerir_enunciado.setToolTip(
            "Propone la operación y pre-rellena el JSON desde el texto del enunciado"
        )
        panel_enunciado = Panel("Enunciado (texto)")
        panel_enunciado.add(self.editor_enunciado)
        panel_enunciado.add(self.btn_sugerir_enunciado)
        grupo_entrada = Panel("Parámetros de entrada (JSON)")
        grupo_entrada.add(self.editor_entrada, 1)
        # -- Panel «Resultados»: pestañas de resultados y traza (spec §7.3) --
        self.pestañas_resultados = Tabs()
        # Pestaña 1: Resumen y Magnitudes
        self.texto_resumen = QTextBrowser()
        self.texto_resumen.setAccessibleName("Resultados calculados e hipótesis")
        # Pestaña 2: Visor de Pasos y Traza Analítica
        self.visor_traza = VisorTrazaFisica()
        # Pestaña 3: Informe Técnico Completo
        self.texto_informe = QTextBrowser()
        self.texto_informe.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.pestañas_resultados.addTab(self.texto_resumen, "Magnitudes y Resultados")
        self.pestañas_resultados.addTab(self.visor_traza, "Desarrollo Paso a Paso")
        self.grafica = PlotView("Gráfica")
        self.lbl_grafica_desc = QLabel("este resultado no tiene gráfica")
        widget_grafica = QWidget()
        lay_grafica = QVBoxLayout(widget_grafica)
        lay_grafica.addWidget(self.grafica, 1)
        lay_grafica.addWidget(self.lbl_grafica_desc)
        self.pestañas_resultados.addTab(self.texto_informe, "Informe Textual")
        self.pestañas_resultados.addTab(widget_grafica, "Gráfica")
        # Sello de verificación visual: la pill del PageHeader, sin el prefijo «Estado:»,
        # que pasa a la etiqueta de la cabecera (spec §8.1).
        self.lbl_sello = QLabel("Listo para calcular")
        self.lbl_sello.setAccessibleName("Estado del cálculo")
        theme.apply_status_style(self.lbl_sello, "IDLE")
        panel_derecho = Panel("Resultados")
        panel_derecho.add(self.pestañas_resultados, 1)
        izquierda = QWidget()
        lay_izq = QVBoxLayout(izquierda)
        lay_izq.setContentsMargins(0, 0, 0, 0)
        lay_izq.setSpacing(8)
        lay_izq.addWidget(configuracion)
        lay_izq.addWidget(panel_enunciado)
        lay_izq.addWidget(grupo_entrada, 1)
        # Splitter principal
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(izquierda)
        splitter.addWidget(panel_derecho)
        splitter.setSizes([380, 520])
        self.page_header = hdr = PageHeader()  # spec §8.1
        hdr.set_primary(self.btn_calcular)
        hdr.add_secondary(self.btn_cargar_muestra)
        hdr.set_status(self.lbl_sello)
        hdr.layout().setContentsMargins(12, 12, 12, 0)  # el espaciado de la página es el hueco al primer panel
        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(0, 0, 0, 0)
        layout_principal.setSpacing(12)
        layout_principal.addWidget(hdr)
        layout_principal.addWidget(splitter, 1)
        # Conexiones
        self.bloque_combo.currentIndexChanged.connect(self._al_cambiar_bloque)
        self.op_combo.currentIndexChanged.connect(self._al_cambiar_op)
        self.btn_cargar_muestra.clicked.connect(self.cargar_muestra_actual)
        self.btn_sugerir_enunciado.clicked.connect(self._sugerir_desde_enunciado)
        self.btn_calcular.clicked.connect(self.ejecutar_calculo)
        self._al_cambiar_bloque(0)
    def _al_cambiar_bloque(self, index: int) -> None:
        if 0 <= index < len(BLOQUES_FISICA):
            _, ops = BLOQUES_FISICA[index]
            self.op_combo.blockSignals(True)
            self.op_combo.clear()
            self.op_combo.addItems(list(ops))
            self.op_combo.blockSignals(False)
            self.cargar_muestra_actual()
    def _al_cambiar_op(self) -> None:
        self.cargar_muestra_actual()
    def _sugerir_desde_enunciado(self) -> None:
        borrador = enunciado.proponer_borrador(self.editor_enunciado.toPlainText())
        if borrador.operacion is None:
            self.lbl_sello.setText("Sin sugerencia: describe el fenómeno del ejercicio")
            theme.apply_status_style(self.lbl_sello, "IDLE")
            return
        op = borrador.operacion
        for i, (_, ops) in enumerate(BLOQUES_FISICA):
            if op in ops:
                self.bloque_combo.setCurrentIndex(i)
                break
        idx = self.op_combo.findText(op)
        if idx >= 0:
            self.op_combo.setCurrentIndex(idx)
        entrada = dict(muestras.MUESTRAS[op]) if op in muestras.MUESTRAS else {}
        entrada.update(borrador.entrada_extraida)
        self.editor_entrada.setPlainText(json.dumps(entrada, indent=2, ensure_ascii=False))
        if borrador.faltantes:
            detalle = "faltan: " + ", ".join(borrador.faltantes)
        else:
            detalle = "datos completos en el borrador"
        if borrador.apartados:
            resumen = "; ".join(
                f"{lab}->{sug.operacion}" for lab, sug in borrador.apartados if sug
            )
            detalle += f" · apartados: {resumen}"
        self.lbl_sello.setText(f"Sugerida: {op} · {detalle}")
        theme.apply_status_style(self.lbl_sello, "IDLE")
    def cargar_muestra_actual(self) -> None:
        op = self.op_combo.currentText().strip()
        muestra = muestras.MUESTRAS.get(op, {})
        self.editor_entrada.setPlainText(json.dumps(muestra, indent=2, ensure_ascii=False))
    def ejecutar_calculo(self) -> None:
        op = self.op_combo.currentText().strip()
        if not op:
            return
        try:
            texto_json = self.editor_entrada.toPlainText()
            entrada = json.loads(texto_json) if texto_json.strip() else {}
        except Exception as exc:
            self.lbl_sello.setText(f"Error de formato JSON: {exc}")
            theme.apply_status_style(self.lbl_sello, "ERROR")
            return
        try:
            res = calculadoras.calcular({"operacion": op, "entrada": entrada})
            self._resultado_actual = res
            self._mostrar_resultado(res)
        except Exception as exc:
            self.lbl_sello.setText(f"Error de cálculo: {exc}")
            theme.apply_status_style(self.lbl_sello, "ERROR")
            self.texto_resumen.setPlainText(f"Excepción ocurrida durante el cálculo:\n{exc}")
            self.grafica.set_series([])
            self.lbl_grafica_desc.setText("este resultado no tiene gráfica")
    def _mostrar_resultado(self, res: ResultadoFisica) -> None:
        # 1. Actualizar sello de verificación
        if res.sello.verdict == VERIFIED:
            self.lbl_sello.setText(f"✔ VERIFICADO · {res.sello.method}: {res.sello.detail}")
            theme.apply_status_style(self.lbl_sello, "SUCCESS")
        elif res.sello.verdict == DISCREPANT:
            self.lbl_sello.setText(f"✖ DISCREPANTE · {res.sello.method}: {res.sello.detail}")
            theme.apply_status_style(self.lbl_sello, "ERROR")
        else:
            self.lbl_sello.setText(f"ℹ {res.sello.method}: {res.sello.detail}")
            theme.apply_status_style(self.lbl_sello, "WARNING")
        # 2. Renderizar tabla de magnitudes e hipótesis
        t = theme.current_tokens()
        filas_html = [
            f"<h3>Resultados Físicos Calculados: <code>{html.escape(res.operacion)}</code></h3>",
            f"<table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse; width:100%; border:1px solid {t.hairline};'>",
            f"<tr style='background:{t.field};'><th>Magnitud</th><th>Valor</th><th>Unidades</th></tr>",
        ]
        for k, v in res.valores.items():
            u = res.unidades.get(k, "—")
            v_str = f"{v:.6g}" if isinstance(v, float) else str(v)
            filas_html.append(f"<tr><td><b>{html.escape(k)}</b></td><td><code>{html.escape(v_str)}</code></td><td>{html.escape(u)}</td></tr>")
        filas_html.append("</table>")
        if res.hipotesis:
            filas_html.append("<h4>Hipótesis Físicas Contrastadas</h4><ul>")
            for h, estado in res.hipotesis:
                filas_html.append(f"<li><b>{html.escape(h)}</b>: <i>{html.escape(estado)}</i></li>")
            filas_html.append("</ul>")
        if res.avisos:
            filas_html.append(f"<h4>Avisos Físicos</h4><ul style='color:{t.error_ink};'>")
            for a in res.avisos:
                filas_html.append(f"<li>⚠ {html.escape(a)}</li>")
            filas_html.append("</ul>")
        self.texto_resumen.setHtml("".join(filas_html))
        # 3. Actualizar traza paso a paso
        self.visor_traza.actualizar_traza(res.traza)
        # 4. Actualizar informe textual plano
        self.texto_informe.setPlainText(res.como_texto())
        series_graf = [(s.name, list(s.xs), list(s.ys)) for s in (res.grafica.series if res.grafica else ())]
        self.grafica.set_series(series_graf)
        self.lbl_grafica_desc.setText(res.grafica.describe() if res.grafica else "este resultado no tiene gráfica")
