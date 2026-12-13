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
import base64
import html
import json
import math
import re
from typing import Any
from PySide6.QtCore import QBuffer, QPoint, Qt, QTimer
from PySide6.QtGui import QFontDatabase, QKeySequence, QPainter, QPdfWriter, QPen, QShortcut
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED
from academic_core.ui import theme
from academic_core.ui.latex_view import MODO_LATEX, MODO_TEXTO, LatexStepsView
from academic_core.ui.lab_view import PlotView, PlotView3D
from academic_core.domain.circuits.physics.graficas import campo_carga_puntual_en, campo_cargas_en, csv_de_grafica, fotogramas_prefijo, informe_grafica_texto, isosuperficie_potencial_cargas, lineas_campo_carga_puntual, mallas_equipotenciales_carga, proyecto_dcl_a_texto, proyecto_dcl_desde_texto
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
        "leyes_newton", "dinamica_inversa_fuerza_variable", "dinamica_inversa_analitica", "gravedad_efectiva", "cuna_sin_rozamiento",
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
        "tensor_tensiones_2d", "tensor_tensiones_3d_principales", "histeresis_magnetica_puntos", "plasticidad_endurecimiento_puntos",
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
        "aberracion_cromatica_lente", "aberraciones_seidel_aplicacion", "seidel_desde_traza_paraxial", "seidel_desde_geometria", "seidel_con_stop_desplazado", "seidel_stop_desde_posicion", "trazado_optico_completo", "trazado_optico_conico", "sensibilidad_tolerancias_optica", "presupuesto_tolerancias_optica", "presupuesto_tolerancias_correlacionado", "epsilon_stop_trazado_exacto", "trazado_optico_asferico", "trazado_optico_skew_3d",
    )),
    ("17 · Óptica Ondulatoria y Polarización", (
        "calculadora_interferencia_young_films", "calculadora_difraccio_fraunhofer_i_xarxes", "calculadora_polaritzacio_malus_brewster",
        "difraccio_obertura_i_criteri_ona_plana",
    )),
    ("18 · Física Cuántica y Semiconductores", (
        "calculadora_radiacio_cos_negre_planck", "calculadora_efecte_fotoelectric_compton", "calculadora_schrodinger_pou_i_tunel",
        "calculadora_semiconductors_fermi_i_dopatge", "calculadora_fisica_nuclear_i_particules", "secciones_eficaces_reaccion",
        "semiconductor_canonico", "banda_parabolica_dos",
        "transporte_semiconductor_canonico", "union_pn_canonica", "heterounion_bandas",
        "recombinacion_srh", "contacto_metal_semiconductor",
        "superconductor_criticos",
        "cristalografia_reticular", "difusion_arrhenius", "vacantes_concentracion",
        "magnetizacion_langevin_brillouin", "viscoelasticidad_kelvin_voigt", "histeresis_play_preisach_elemental",
        "fracciones_fase_palanca", "masas_efectivas_dos", "cuasi_fermi_no_equilibrio",
        "niveles_atomicos_hidrogenoides", "colision_relativista_conservacion",
        "niveles_moleculares_rotovibracionales", "niveles_moleculares_acoplados", "niveles_moleculares_anarmonicos", "niveles_moleculares_distorsion_centrifuga", "niveles_moleculares_orden_superior", "niveles_moleculares_tercer_orden", "niveles_moleculares_cuarto_orden", "niveles_moleculares_quinto_orden", "niveles_moleculares_sexto_orden", "niveles_moleculares_septimo_orden", "niveles_moleculares_octavo_orden", "niveles_moleculares_noveno_orden", "niveles_moleculares_decimo_orden", "niveles_moleculares_undecimo_orden", "niveles_moleculares_duodecimo_orden", "niveles_moleculares_decimotercero_orden", "niveles_moleculares_vigesimocuarto_orden", "niveles_moleculares_vigesimoquinto_orden", "niveles_moleculares_vigesimosexto_orden", "niveles_moleculares_vigesimoseptimo_orden", "niveles_moleculares_vigesimoctavo_orden", "niveles_moleculares_vigesimonoveno_orden", "niveles_moleculares_trigesimo_orden", "niveles_moleculares_trigesimoprimer_orden", "niveles_moleculares_trigesimosegundo_orden", "niveles_moleculares_trigesimotercer_orden", "niveles_moleculares_trigesimocuartos_orden", "niveles_moleculares_trigesimoquintos_orden", "niveles_moleculares_trigesimosextos_orden", "niveles_moleculares_trigesimoseptimos_orden", "niveles_moleculares_trigesimoctavos_orden", "niveles_moleculares_trigesimonovenos_orden", "niveles_moleculares_cuadragesimos_orden", "niveles_moleculares_cuadragesimoprimer_orden", "niveles_moleculares_cuadragesimosegundos_orden", "niveles_moleculares_cuadragesimotercer_orden", "niveles_moleculares_cuadragesimocuartos_orden", "niveles_moleculares_cuadragesimoquintos_orden", "niveles_moleculares_cuadragesimosextos_orden", "niveles_moleculares_cuadragesimoseptimos_orden", "niveles_moleculares_cuadragesimoctavos_orden", "niveles_moleculares_cuadragesimonovenos_orden", "niveles_moleculares_quincuagesimos_orden", "niveles_moleculares_quincuagesimoprimer_orden", "niveles_moleculares_quincuagesimosegundos_orden", "niveles_moleculares_quincuagesimotercer_orden", "niveles_moleculares_quincuagesimocuartos_orden", "niveles_moleculares_quincuagesimoquintos_orden", "niveles_moleculares_quincuagesimosextos_orden", "niveles_moleculares_quincuagesimoseptimos_orden", "niveles_moleculares_quincuagesimoctavos_orden", "niveles_moleculares_quincuagesimonovenos_orden", "niveles_moleculares_sexagesimos_orden", "niveles_moleculares_sexagesimoprimer_orden", "niveles_moleculares_sexagesimosegundos_orden", "niveles_moleculares_decimocuarto_orden", "niveles_moleculares_decimoquinto_orden", "niveles_moleculares_decimosexto_orden", "niveles_moleculares_decimoseptimo_orden", "niveles_moleculares_decimoctavo_orden", "niveles_moleculares_decimonoveno_orden", "niveles_moleculares_vigesimo_orden", "niveles_moleculares_vigesimoprimer_orden", "niveles_moleculares_vigesimosegundo_orden", "niveles_moleculares_vigesimotercer_orden", "umbral_produccion_relativista",
        "oscilador_cuantico_armonico", "operadores_escalera_armonico", "operadores_momento_angular", "rotor_rigido_energetico", "particula_caja_3d", "esperanzas_hidrogenoides", "pozo_finito_1d_enlazados", "oscilador_3d_isotropo", "acoplamiento_momento_angular", "colision_relativista_creacion",
        "colision_relativista_multicuerpo", "colision_relativista_dinamica", "colision_relativista_dinamica_inelastica", "decaimiento_cascada_tres_cuerpos", "sistema_dos_estados_cuantico", "sistema_tres_niveles_cuantico", "sistema_n_niveles_cuantico",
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
        "integrador_edo_convergencia", "simulacion_calor_1d_explicita", "simulacion_calor_2d_explicita",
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
TIPOS_ELEMENTO_DCL: tuple[str, ...] = (
    "apoyo_simple", "apoyo_fijo", "polea_fija", "restriccion_lisa",
)


class LienzoDCL(QWidget):
    """Lienzo vectorial del diagrama de cuerpo libre (PHY-VIS-002).

    Dibuja las fuerzas suministradas/editadas en la tabla vecina como
    flechas desde el cuerpo central, con escala declarada: la longitud
    es proporcional a la magnitud vectorial (escala lineal por máximo).
    Seleccionable en tanto que los datos viven en la tabla editable; la
    resultante se calcula fuera del pintado.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.fuerzas: list[tuple[str, float, float]] = []
        # Elementos de apoyo/restricción/polea (§9.15.3): símbolos geométricos;
        # sus reacciones se introducen como fuerzas en la tabla (no se inventan).
        self.elementos: list[str] = []
        self.setMinimumSize(320, 220)
        self.setAccessibleName("Diagrama de cuerpo libre editable")

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        cx, cy = ancho / 2.0, alto / 2.0
        pintor.setPen(QPen(Qt.GlobalColor.gray))
        pintor.drawLine(0, int(cy), ancho, int(cy))
        pintor.drawLine(int(cx), 0, int(cx), alto)
        pintor.setPen(QPen(Qt.GlobalColor.black))
        pintor.drawRect(int(cx - 14), int(cy - 10), 28, 20)
        for tipo in self.elementos:
            if tipo == "apoyo_simple":
                pintor.drawLine(int(cx - 18), int(cy + 28), int(cx + 18), int(cy + 28))
                pintor.drawLine(int(cx - 18), int(cy + 28), int(cx), int(cy + 10))
                pintor.drawLine(int(cx + 18), int(cy + 28), int(cx), int(cy + 10))
                for dx in range(-18, 19, 9):
                    pintor.drawLine(int(cx + dx), int(cy + 28), int(cx + dx - 5), int(cy + 35))
                pintor.drawText(int(cx + 22), int(cy + 30), "apoyo simple")
            elif tipo == "apoyo_fijo":
                pintor.drawRect(int(cx - 30), int(cy + 12), 60, 9)
                for dx in range(-30, 31, 10):
                    pintor.drawLine(int(cx + dx), int(cy + 21), int(cx + dx - 6), int(cy + 29))
                pintor.drawText(int(cx + 34), int(cy + 22), "apoyo fijo")
            elif tipo == "polea_fija":
                py = cy - 74
                pintor.drawEllipse(int(cx - 16), int(py - 16), 32, 32)
                pintor.drawLine(int(cx), int(py - 16), int(cx), int(py - 30))
                pintor.drawLine(int(cx - 16), int(py), int(cx - 14), int(cy - 10))
                pintor.drawLine(int(cx + 16), int(py), int(cx + 14), int(cy - 10))
                pintor.drawText(int(cx + 20), int(py), "polea fija")
            elif tipo == "restriccion_lisa":
                pluma = QPen(Qt.GlobalColor.black)
                pluma.setDashPattern([6.0, 4.0])
                pintor.setPen(pluma)
                pintor.drawLine(int(cx - 70), int(cy + 34), int(cx + 70), int(cy + 34))
                pintor.setPen(QPen(Qt.GlobalColor.black))
                pintor.drawText(int(cx + 74), int(cy + 38), "restricción lisa")
        mag_max = max((math.hypot(fx, fy) for _, fx, fy in self.fuerzas), default=0.0)
        if mag_max > 0:
            escala = 0.42 * min(ancho, alto) / mag_max
            for nombre, fx, fy in self.fuerzas:
                ex, ey = cx + fx * escala, cy - fy * escala
                pintor.drawLine(int(cx), int(cy), int(ex), int(ey))
                ang = math.atan2(cy - ey, ex - cx)
                for des in (2.6, -2.6):
                    hx = ex - 9 * math.cos(ang + des)
                    hy = ey + 9 * math.sin(ang + des)
                    pintor.drawLine(int(ex), int(ey), int(hx), int(hy))
                pintor.drawText(int(ex) + 4, int(ey) - 4, nombre)
        pintor.end()

    def anadir_elemento(self, tipo: str) -> None:
        if tipo not in TIPOS_ELEMENTO_DCL:
            raise ValueError(
                f"tipo de elemento DCL no soportado: {tipo!r} "
                f"(válidos: {', '.join(TIPOS_ELEMENTO_DCL)})")
        self.elementos.append(tipo)
        self.update()

    def eliminar_elemento(self, indice: int) -> None:
        del self.elementos[indice]
        self.update()


class LienzoSeccionCapas(QWidget):
    """Sección por capas (§9.15.3): estratos horizontales proporcionales.

    Datos: lista de (nombre, espesor_relativo>0). El dibujo es proporcional
    al espesor declarado (escala lineal por la suma); sin materiales de
    librería: el nombre lo suministra el usuario.
    """

    _PALETA = ("#8ecae6", "#ffb703", "#90be6d", "#f28482", "#bdb2ff", "#ffc8dd")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.capas: list[tuple[str, float]] = []
        self.setMinimumSize(320, 200)
        self.setAccessibleName("Sección por capas editable")

    def anadir_capa(self, nombre: str, espesor: float) -> None:
        if not (math.isfinite(espesor) and espesor > 0):
            raise ValueError(f"espesor debe ser finito y > 0, llegó {espesor!r}")
        self.capas.append((str(nombre), float(espesor)))
        self.update()

    def eliminar_capa(self, indice: int) -> None:
        del self.capas[indice]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        total = sum(e for _n, e in self.capas)
        if total <= 0:
            pintor.drawText(10, 24, "sin capas: añade la primera capa")
            pintor.end()
            return
        from PySide6.QtGui import QColor as _QC
        y = 8.0
        disponible = alto - 16.0
        for i, (nombre, espesor) in enumerate(self.capas):
            h_i = disponible * espesor / total
            pintor.setBrush(_QC(self._PALETA[i % len(self._PALETA)]))
            pintor.setPen(QPen(Qt.GlobalColor.black))
            pintor.drawRect(16, int(y), ancho - 32, max(2, int(h_i)))
            pintor.drawText(22, int(y + min(h_i, 18.0)), f"{nombre} ({espesor:g})")
            y += h_i
        pintor.end()


class LienzoNivelesEnergia(QWidget):
    """Diagrama de niveles de energía con transiciones (§9.15.3).

    Niveles: energías suministradas (eV). Transiciones: pares (i,j)
    dibujados como flechas entre niveles con su ΔE. Escala vertical
    lineal declarada entre mínimo y máximo suministrados.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.niveles: list[float] = []
        self.transiciones: list[tuple[int, int]] = []
        self.setMinimumSize(320, 220)
        self.setAccessibleName("Diagrama de niveles de energía editable")

    def anadir_nivel(self, energia_ev: float) -> None:
        if not math.isfinite(energia_ev):
            raise ValueError(f"energía no finita: {energia_ev!r}")
        self.niveles.append(float(energia_ev))
        self.update()

    def anadir_transicion(self, i: int, j: int) -> None:
        if not (0 <= i < len(self.niveles) and 0 <= j < len(self.niveles)) or i == j:
            raise ValueError(f"transición inválida ({i}->{j}) con {len(self.niveles)} niveles")
        self.transiciones.append((int(i), int(j)))
        self.update()

    def eliminar_nivel(self, indice: int) -> None:
        del self.niveles[indice]
        nuevas = []
        for a, b in self.transiciones:
            if a == indice or b == indice:
                continue
            nuevas.append((a - 1 if a > indice else a, b - 1 if b > indice else b))
        self.transiciones = nuevas
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        if not self.niveles:
            pintor.drawText(10, 24, "sin niveles: añade el primero")
            pintor.end()
            return
        emin, emax = min(self.niveles), max(self.niveles)
        margen = max(0.1 * (emax - emin), 0.05)
        emin -= margen
        emax += margen
        def y_de(e: float) -> float:
            return alto - 24 - (e - emin) / (emax - emin) * (alto - 48)
        pintor.setPen(QPen(Qt.GlobalColor.black))
        for i, e in enumerate(self.niveles):
            yy = y_de(e)
            pintor.drawLine(90, int(yy), ancho - 16, int(yy))
            pintor.drawText(4, int(yy) + 4, f"E{i}={e:g}")
        for k, (a, b) in enumerate(self.transiciones):
            x = 110 + (k % 6) * 22
            ya, yb = y_de(self.niveles[a]), y_de(self.niveles[b])
            pintor.drawLine(x, int(ya), x, int(yb))
            pintor.drawText(x + 3, int((ya + yb) / 2), f"{abs(self.niveles[b] - self.niveles[a]):g}")
        pintor.end()


class LienzoRedCristalina(QWidget):
    """Red cristalina cúbica en proyección de gabinete (§9.15.3).

    Posiciones fraccionarias de la celda convencional declaradas por
    estructura (sc/bcc/fcc/diamante); enlaces entre vecinos más próximos
    (distancia mínima del conjunto ×1,01). Proyección: px ∝ x+0,45z,
    py ∝ −y+0,45z (declarada, sin perspectiva).
    """

    _BASES = {
        "sc": [(x, y, z) for x in (0.0, 1.0) for y in (0.0, 1.0) for z in (0.0, 1.0)],
        "bcc": None,  # se construye abajo: esquinas + centro
        "fcc": None,  # esquinas + caras
        "diamante": None,  # fcc + fcc desplazada (1/4,1/4,1/4) sin duplicados
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.estructura = ""
        self.atomos: list[tuple[float, float, float]] = []
        self.enlaces: list[tuple[int, int]] = []
        self.setMinimumSize(320, 240)
        self.setAccessibleName("Red cristalina cúbica editable")
        self.fijar_estructura("fcc")

    @classmethod
    def _posiciones(cls, tipo: str, celdas: int = 1) -> list[tuple[float, float, float]]:
        esquinas = [(x, y, z) for x in (0.0, 1.0) for y in (0.0, 1.0) for z in (0.0, 1.0)]
        caras = [(0.5, 0.5, 0.0), (0.5, 0.0, 0.5), (0.0, 0.5, 0.5),
                 (0.5, 0.5, 1.0), (0.5, 1.0, 0.5), (1.0, 0.5, 0.5)]
        if tipo == "sc":
            base = esquinas
        elif tipo == "bcc":
            base = esquinas + [(0.5, 0.5, 0.5)]
        else:
            fcc = esquinas + caras
            if tipo == "fcc":
                base = fcc
            else:
                desplazadas = [tuple((c + 0.25) % 1.0 for c in p) for p in fcc]
                vistos: dict[tuple[float, float, float], None] = {}
                for p in fcc + desplazadas:
                    vistos[p] = None
                base = list(vistos)
        if celdas == 1:
            return base
        extendidas: dict[tuple[float, float, float], None] = {}
        for ix in range(celdas):
            for iy in range(celdas):
                for iz in range(celdas):
                    for (x, y, z) in base:
                        extendidas[(x + ix, y + iy, z + iz)] = None
        return list(extendidas)

    def fijar_estructura(self, tipo: str, celdas: int = 1) -> None:
        if tipo not in ("sc", "bcc", "fcc", "diamante"):
            raise ValueError(f"estructura no soportada: {tipo!r} (sc, bcc, fcc, diamante)")
        if isinstance(celdas, bool) or int(celdas) != celdas or not (1 <= int(celdas) <= 4):
            raise ValueError(f"celdas debe ser un entero en [1, 4], llegó {celdas!r}")
        self.estructura = tipo
        self.celdas = int(celdas)
        self.atomos = self._posiciones(tipo, int(celdas))
        distancias = sorted(
            math.dist(self.atomos[i], self.atomos[j])
            for i in range(len(self.atomos)) for j in range(i + 1, len(self.atomos)))
        corte = distancias[0] * 1.01 if distancias else 0.0
        self.enlaces = [(i, j) for i in range(len(self.atomos))
                        for j in range(i + 1, len(self.atomos))
                        if math.dist(self.atomos[i], self.atomos[j]) <= corte]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        from PySide6.QtGui import QColor as _QC
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        rango = max([max(p) for p in self.atomos] + [1.0])
        escala = min(ancho, alto) * 0.62
        divisor = rango * 1.45
        OX, OY = ancho * 0.32, alto * 0.72
        def proy(p):
            return (OX + (p[0] + 0.45 * p[2]) * escala / divisor,
                    OY + (-p[1] + 0.45 * p[2]) * escala / divisor)
        pintor.setPen(QPen(Qt.GlobalColor.black))
        pintor.drawText(8, 20, f"Red {self.estructura}: {len(self.atomos)} átomos en la celda")
        pintor.setPen(QPen(Qt.GlobalColor.gray))
        for i, j in self.enlaces:
            x1, y1 = proy(self.atomos[i])
            x2, y2 = proy(self.atomos[j])
            pintor.drawLine(int(x1), int(y1), int(x2), int(y2))
        orden = sorted(range(len(self.atomos)), key=lambda i: self.atomos[i][2])
        pintor.setBrush(_QC("#4a7fb5"))
        for i in orden:
            x, y = proy(self.atomos[i])
            pintor.drawEllipse(int(x) - 7, int(y) - 7, 14, 14)
        pintor.end()


class LienzoRayosOptica(QWidget):
    """Diagrama de rayos de lente delgada (§9.15.3).

    Datos: distancia al objeto s>0, focal f (signo: + convergente) y
    altura del objeto, suministrados. Imagen por 1/s+1/s'=1/f; rayos:
    paralelo→foco opuesto, central por el centro y focal→paralelo.
    Si s=f no hay imagen (rayos de salida paralelos, declarado).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.distancia_objeto_m = 0.30
        self.focal_m = 0.10
        self.altura_objeto_m = 0.04
        self.setMinimumSize(360, 240)
        self.setAccessibleName("Diagrama de rayos de lente delgada editable")

    def fijar(self, distancia_objeto_m: float, focal_m: float, altura_objeto_m: float) -> None:
        if not (math.isfinite(distancia_objeto_m) and distancia_objeto_m > 0):
            raise ValueError(f"distancia_objeto_m debe ser > 0, llegó {distancia_objeto_m!r}")
        if not (math.isfinite(focal_m) and focal_m != 0):
            raise ValueError(f"focal_m debe ser finita y ≠ 0, llegó {focal_m!r}")
        if not (math.isfinite(altura_objeto_m) and altura_objeto_m != 0):
            raise ValueError(f"altura_objeto_m debe ser finita y ≠ 0, llegó {altura_objeto_m!r}")
        self.distancia_objeto_m = float(distancia_objeto_m)
        self.focal_m = float(focal_m)
        self.altura_objeto_m = float(altura_objeto_m)
        self.update()

    def imagen(self) -> dict[str, float] | None:
        s, f = self.distancia_objeto_m, self.focal_m
        if math.isclose(s, f):
            return None
        s_imagen = f * s / (s - f)
        aumento = -s_imagen / s
        return {"distancia_imagen_m": s_imagen, "aumento": aumento,
                "altura_imagen_m": aumento * self.altura_objeto_m}

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        img = self.imagen()
        s, f, h_obj = self.distancia_objeto_m, self.focal_m, self.altura_objeto_m
        xs = [-s, 0.0, abs(f), -abs(f)]
        if img is not None:
            xs.append(img["distancia_imagen_m"])
        span = max(xs) - min(xs) or 1.0
        escala = (ancho - 90) / span
        x0 = 60 - min(xs) * escala
        eje_y = alto * 0.62
        def PX(x: float) -> float:
            return x0 + x * escala
        def PY(y: float) -> float:
            return eje_y - y * escala
        pintor.setPen(QPen(Qt.GlobalColor.gray))
        pintor.drawLine(8, int(eje_y), ancho - 8, int(eje_y))
        # Lente en x=0: convergente (flechas) o divergente (barras)
        pintor.setPen(QPen(Qt.GlobalColor.black))
        pintor.drawLine(int(PX(0.0)), int(eje_y - 70), int(PX(0.0)), int(eje_y + 70))
        if f > 0:
            for sgn in (1, -1):
                pintor.drawLine(int(PX(0.0)), int(eje_y + sgn * 70), int(PX(0.0)) - 6, int(eje_y + sgn * 58))
                pintor.drawLine(int(PX(0.0)), int(eje_y + sgn * 70), int(PX(0.0)) + 6, int(eje_y + sgn * 58))
        else:
            for sgn in (1, -1):
                pintor.drawLine(int(PX(0.0)) - 6, int(eje_y + sgn * 58), int(PX(0.0)), int(eje_y + sgn * 70))
                pintor.drawLine(int(PX(0.0)) + 6, int(eje_y + sgn * 58), int(PX(0.0)), int(eje_y + sgn * 70))
        for fx in (abs(f), -abs(f)):
            pintor.drawText(int(PX(fx)) - 6, int(eje_y) + 14, "F")
        # Objeto
        pintor.drawLine(int(PX(-s)), int(PY(0.0)), int(PX(-s)), int(PY(h_obj)))
        pintor.drawText(int(PX(-s)) - 14, int(PY(h_obj)) - 4, "objeto")
        # Rayo central (pasa por el centro sin desviarse)
        pintor.drawLine(int(PX(-s)), int(PY(h_obj)), int(PX(abs(f) * 1.6)), int(PY(-h_obj * abs(f) * 1.6 / s)))
        # Rayo paralelo -> foco opuesto (o virtual si divergente)
        pintor.drawLine(int(PX(-s)), int(PY(h_obj)), int(PX(0.0)), int(PY(h_obj)))
        if img is not None:
            h_img = img["altura_imagen_m"]
            s_img = img["distancia_imagen_m"]
            pintor.drawLine(int(PX(0.0)), int(PY(h_obj)), int(PX(s_img)), int(PY(h_img)))
            pintor.drawLine(int(PX(-s)), int(PY(h_obj)), int(PX(s_img)), int(PY(h_img)))
            pintor.drawLine(int(PX(s_img)), int(PY(0.0)), int(PX(s_img)), int(PY(h_img)))
            pintor.drawText(int(PX(s_img)) - 10, int(PY(h_img)) - 4, "imagen")
        pintor.end()


TIPOS_COMPONENTE_CIRCUITO: tuple[str, ...] = (
    "resistencia", "fuente", "condensador", "bobina",
)


def circuito_a_netlist_spice(componentes) -> str:
    """Exporta el esquema sencillo en lazo a un netlist SPICE para CircuitsLab (§9.15.3).

    Los componentes se conectan en serie en el orden de la tabla (el
    mismo orden del dibujo en lazo): el primero sale del nodo 0 (masa) y
    el ultimo vuelve a el, con los nodos intermedios n1, n2... Los
    valores se interpretan en SI segun el tipo (resistencia en ohm,
    fuente en V DC, condensador en F, bobina en H) y asi se declara en
    la cabecera de comentarios del netlist. Las referencias se sanean a
    letra+digitos y se hacen unicas. Sin ramas en paralelo: el esquema
    de partida es un unico lazo.
    """
    letras = {"resistencia": "R", "fuente": "V", "condensador": "C", "bobina": "L"}
    if not componentes:
        raise ValueError("sin componentes: anade al menos dos al esquema para exportar")
    if len(componentes) < 2:
        raise ValueError("el lazo SPICE necesita al menos 2 componentes (con uno, ambos extremos serian la masa)")
    lineas = [
        "* Exportado desde PhysicsLab (esquema sencillo en lazo) para CircuitsLab: Importar SPICE.",
        "* Valores en SI segun el tipo: resistencia ohm, fuente V DC, condensador F, bobina H.",
        "* Serie en el orden de la tabla; el ultimo nodo es la masa (0).",
    ]
    usados: set[str] = set()
    total = len(componentes)
    for i, (tipo, etiqueta, valor) in enumerate(componentes):
        if tipo not in letras:
            raise ValueError(f"tipo de componente no exportable: {tipo!r}")
        valor = float(valor)
        if not math.isfinite(valor):
            raise ValueError(f"valor no finito en {etiqueta!r}: {valor!r}")
        letra = letras[tipo]
        limpio = re.sub(r"[^A-Za-z0-9]", "", str(etiqueta))
        digitos = re.sub(r"\D", "", limpio)
        numero = int(digitos) if digitos else i + 1
        ref = f"{letra}{numero}"
        while ref.upper() in usados:
            numero += 1
            ref = f"{letra}{numero}"
        usados.add(ref.upper())
        nodo_a = "0" if i == 0 else f"n{i}"
        nodo_b = "0" if i == total - 1 else f"n{i + 1}"
        if tipo == "fuente":
            lineas.append(f"{ref} {nodo_a} {nodo_b} DC {valor:.12g}")
        else:
            lineas.append(f"{ref} {nodo_a} {nodo_b} {valor:.12g}")
    return "\n".join(lineas) + "\n"


class LienzoCircuitoSimple(QWidget):
    """Esquema de circuito sencillo en lazo (§9.15.3).

    Componentes (tipo, etiqueta, valor) suministrados/editados en la tabla
    vecina, colocados en orden sobre el perímetro rectangular del lazo.
    Símbolos vectoriales declarados: resistencia en zigzag, fuente como
    placas larga/corta, condensador de dos placas y bobina como arcos.
    Es un dibujo esquemático: el cálculo eléctrico detallado vive en
    CircuitsLab (enlace documental, sin acoplamiento de código).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.componentes: list[tuple[str, str, float]] = []
        self.setMinimumSize(360, 240)
        self.setAccessibleName("Esquema de circuito sencillo editable")

    def anadir_componente(self, tipo: str, etiqueta: str, valor: float) -> None:
        if tipo not in TIPOS_COMPONENTE_CIRCUITO:
            raise ValueError(
                f"tipo de componente no soportado: {tipo!r} "
                f"(válidos: {', '.join(TIPOS_COMPONENTE_CIRCUITO)})")
        if not math.isfinite(valor):
            raise ValueError(f"valor no finito: {valor!r}")
        self.componentes.append((tipo, str(etiqueta), float(valor)))
        self.update()

    def eliminar_componente(self, indice: int) -> None:
        del self.componentes[indice]
        self.update()

    def _punto_en_perimetro(self, fraccion: float, ancho: int, alto: int):
        x0, y0, x1, y1 = 44.0, 44.0, ancho - 44.0, alto - 44.0
        lados = [(x1 - x0, 0.0), (0.0, y1 - y0), (-(x1 - x0), 0.0), (0.0, -(y1 - y0))]
        perimetro = sum(math.hypot(dx, dy) for dx, dy in lados)
        distancia = (fraccion % 1.0) * perimetro
        x, y = x0, y0
        for dx, dy in lados:
            tramo = math.hypot(dx, dy)
            if distancia <= tramo:
                t = distancia / tramo if tramo else 0.0
                return (x + dx * t, y + dy * t, dx / tramo if tramo else 1.0, dy / tramo if tramo else 0.0)
            distancia -= tramo
            x += dx
            y += dy
        return (x0, y0, 1.0, 0.0)

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        pintor.setPen(QPen(Qt.GlobalColor.black))
        pintor.drawRect(44, 44, ancho - 88, alto - 88)
        if not self.componentes:
            pintor.drawText(54, 64, "sin componentes: añade el primero")
            pintor.end()
            return
        n = len(self.componentes)
        for i, (tipo, etiqueta, valor) in enumerate(self.componentes):
            cx, cy, tx, ty = self._punto_en_perimetro((i + 0.5) / n, ancho, alto)
            px, py = -ty, tx  # normal
            lon = 15.0
            if tipo == "resistencia":
                puntos = []
                pasos = 6
                for k in range(pasos + 1):
                    s = -lon + 2.0 * lon * k / pasos
                    amp = 6.0 if k % 2 == 1 else 0.0
                    puntos.append((cx + tx * s + px * amp, cy + ty * s + py * amp))
                for k in range(pasos):
                    pintor.drawLine(int(puntos[k][0]), int(puntos[k][1]),
                                    int(puntos[k + 1][0]), int(puntos[k + 1][1]))
            elif tipo == "fuente":
                for desplazamiento, mitad in ((-3.0, 10.0), (3.0, 5.0)):
                    bx, by = cx + tx * desplazamiento, cy + ty * desplazamiento
                    pintor.drawLine(int(bx - px * mitad), int(by - py * mitad),
                                    int(bx + px * mitad), int(by + py * mitad))
            elif tipo == "condensador":
                for desplazamiento in (-3.0, 3.0):
                    bx, by = cx + tx * desplazamiento, cy + ty * desplazamiento
                    pintor.drawLine(int(bx - px * 9), int(by - py * 9),
                                    int(bx + px * 9), int(by + py * 9))
            elif tipo == "bobina":
                for k in range(4):
                    s = -lon + (k + 0.5) * (2.0 * lon / 4.0)
                    bx, by = cx + tx * s, cy + ty * s
                    pintor.drawEllipse(int(bx) - 5, int(by) - 5, 10, 10)
            pintor.drawText(int(cx + px * 14) - 8, int(cy + py * 14) - 4,
                            f"{etiqueta} {valor:g}")
        pintor.end()


class LienzoExperimento(QWidget):
    """Esquema de montaje experimental lineal (§9.15.3).

    Elementos del banco (fuente, muestra, detector, lente, pantalla,
    sensor) suministrados en orden y dibujados sobre la línea del banco
    con glifos vectoriales declarados y su etiqueta. Es un esquema de
    disposición, no un modelo óptico/electrónico del montaje.
    """

    TIPOS = ("fuente", "muestra", "detector", "lente", "pantalla", "sensor")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.elementos: list[tuple[str, str]] = []
        self.setMinimumSize(360, 220)
        self.setAccessibleName("Esquema de experimento editable")

    def anadir_elemento(self, tipo: str, etiqueta: str) -> None:
        if tipo not in self.TIPOS:
            raise ValueError(
                f"tipo de elemento no soportado: {tipo!r} (válidos: {', '.join(self.TIPOS)})")
        self.elementos.append((tipo, str(etiqueta)))
        self.update()

    def eliminar_elemento(self, indice: int) -> None:
        del self.elementos[indice]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        banco_y = int(alto * 0.68)
        pintor.setPen(QPen(Qt.GlobalColor.black))
        pintor.drawLine(16, banco_y, ancho - 16, banco_y)
        for x_band in range(24, ancho - 16, 28):
            pintor.drawLine(x_band, banco_y, x_band - 8, banco_y + 10)
        if not self.elementos:
            pintor.drawText(20, 28, "sin elementos: añade el primero del banco")
            pintor.end()
            return
        n = len(self.elementos)
        for i, (tipo, etiqueta) in enumerate(self.elementos):
            cx = 40 + (ancho - 80) * (i + 0.5) / n
            if tipo == "fuente":
                pintor.drawEllipse(int(cx) - 13, banco_y - 34, 26, 26)
                for dx, dy in ((-9, -12), (0, -16), (9, -12)):
                    pintor.drawLine(int(cx), banco_y - 16, int(cx + dx), banco_y - 16 + dy)
            elif tipo == "muestra":
                pintor.drawRect(int(cx) - 14, banco_y - 34, 28, 34)
            elif tipo == "detector":
                pintor.drawRect(int(cx) - 15, banco_y - 26, 30, 26)
                pintor.drawLine(int(cx) - 15, banco_y - 26, int(cx) + 15, banco_y - 26)
            elif tipo == "lente":
                pintor.drawLine(int(cx), banco_y - 44, int(cx), banco_y)
                for sgn in (1, -1):
                    pintor.drawLine(int(cx), banco_y + sgn * 44, int(cx) - 6, banco_y + sgn * 34)
                    pintor.drawLine(int(cx), banco_y + sgn * 44, int(cx) + 6, banco_y + sgn * 34)
            elif tipo == "pantalla":
                pintor.drawLine(int(cx), banco_y - 48, int(cx), banco_y)
                pintor.drawLine(int(cx) - 8, banco_y - 48, int(cx) + 8, banco_y - 48)
            else:  # sensor
                pintor.drawRect(int(cx) - 12, banco_y - 22, 24, 22)
                pintor.drawEllipse(int(cx) - 3, banco_y - 16, 6, 6)
            pintor.drawText(int(cx) - 18, banco_y + 22, etiqueta)
            if i + 1 < n:
                x_sig = 40 + (ancho - 80) * (i + 1.5) / n
                pintor.drawLine(int(cx) + 16, banco_y - 14, int(x_sig) - 16, banco_y - 14)
        pintor.end()


class LienzoCicloPV(QWidget):
    """Diagrama de ciclo p-V editable (§9.15.3).

    Estados suministrados (etiqueta, p_Pa, V_m3) unidos por procesos
    clasificados desde los extremos: isobara (p cte), isócora (V cte),
    isoterma (pV cte) o adiabática (p·V^γ cte, γ suministrado); si el
    ciclo se cierra, el último proceso vuelve al primer estado.
    Escalas lineales declaradas por los máximos suministrados.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.estados: list[tuple[str, float, float]] = []
        self.gamma = 1.4
        self.cerrar_ciclo = False
        self.setMinimumSize(360, 240)
        self.setAccessibleName("Diagrama de ciclo p-V editable")

    def fijar(self, estados, gamma: float, cerrar_ciclo: bool) -> None:
        limpios: list[tuple[str, float, float]] = []
        for etiqueta, presion, volumen in estados:
            presion = float(presion)
            volumen = float(volumen)
            if not (math.isfinite(presion) and math.isfinite(volumen)) or presion <= 0 or volumen <= 0:
                raise ValueError(f"estado {etiqueta!r} con p/V no positivos o no finitos")
            limpios.append((str(etiqueta), presion, volumen))
        if len(limpios) < 2:
            raise ValueError("el diagrama necesita al menos 2 estados")
        if not (math.isfinite(gamma) and gamma >= 1.0):
            raise ValueError(f"gamma debe ser finito y ≥ 1, llegó {gamma!r}")
        self.estados = limpios
        self.gamma = float(gamma)
        self.cerrar_ciclo = bool(cerrar_ciclo)
        self.update()

    def clasificar_proceso(self, a, b) -> str:
        _ea, pa, va = a
        _eb, pb, vb = b
        tol = 1e-9
        if math.isclose(presion_a := pa, pb, rel_tol=tol) and not math.isclose(va, vb, rel_tol=tol):
            return "isobara"
        if math.isclose(va, vb, rel_tol=tol) and not math.isclose(pa, pb, rel_tol=tol):
            return "isocora"
        if math.isclose(pa * va, pb * vb, rel_tol=1e-9):
            return "isoterma"
        if math.isclose(pa * va ** self.gamma, pb * vb ** self.gamma, rel_tol=1e-9):
            return "adiabatica"
        return "proceso"

    def procesos(self) -> list[str]:
        pares = list(zip(self.estados, self.estados[1:]))
        if self.cerrar_ciclo and len(self.estados) > 2:
            pares.append((self.estados[-1], self.estados[0]))
        return [self.clasificar_proceso(a, b) for a, b in pares]

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        pintor.drawText(8, 18, "p (Pa) frente a V (m³) — escalas lineales declaradas")
        if len(self.estados) < 2:
            pintor.drawText(10, 44, "sin estados suficientes")
            pintor.end()
            return
        p_max = max(p for _e, p, _v in self.estados) * 1.1
        v_max = max(v for _e, _p, v in self.estados) * 1.1
        x0, y0 = 54.0, alto - 30.0
        span_x, span_y = ancho - 74.0, alto - 70.0
        def PX(v: float) -> float:
            return x0 + v / v_max * span_x
        def PY(p: float) -> float:
            return y0 - p / p_max * span_y
        pintor.setPen(QPen(Qt.GlobalColor.gray))
        pintor.drawLine(int(x0), int(y0), int(x0 + span_x), int(y0))
        pintor.drawLine(int(x0), int(y0), int(x0), int(y0 - span_y))
        pintor.setPen(QPen(Qt.GlobalColor.black))
        pares = list(zip(self.estados, self.estados[1:]))
        if self.cerrar_ciclo and len(self.estados) > 2:
            pares.append((self.estados[-1], self.estados[0]))
        for (ea, pa, va), (eb, pb, vb) in pares:
            pintor.drawLine(int(PX(va)), int(PY(pa)), int(PX(vb)), int(PY(pb)))
            tipo = self.clasificar_proceso((ea, pa, va), (eb, pb, vb))
            pintor.drawText(int((PX(va) + PX(vb)) / 2) - 14, int((PY(pa) + PY(pb)) / 2) - 4, tipo)
        for etiqueta, presion, volumen in self.estados:
            pintor.drawEllipse(int(PX(volumen)) - 4, int(PY(presion)) - 4, 8, 8)
            pintor.drawText(int(PX(volumen)) + 6, int(PY(presion)) - 4, etiqueta)
        pintor.end()


class LienzoEsquemasEM(QWidget):
    """Esquemas de componentes E/M (§9.15.3): condensador, conductor, espira, solenoide y fuente.

    Dibujo vectorial de esquemas de campo, no simbolos de circuito (esos
    viven en LienzoCircuitoSimple y su calculo en CircuitsLab): el
    condensador plano muestra cargas, un dielectrico suministrado y las
    flechas de E; el conductor recto y la espira muestran las lineas de B;
    el solenoide, el campo interior; la fuente, el simbolo de fem simple.
    Las magnitudes etiquetadas en el dibujo se calculan de los parametros
    suministrados (ver magnitudes()); las longitudes del dibujo son
    declaracion visual, no estan a escala.
    """

    TIPOS = ("condensador", "conductor", "espira", "solenoide", "fuente")
    _EPS0 = 8.8541878128e-12
    _MU0 = 4.0 * math.pi * 1e-7
    _CLAVES = ("tension_V", "separacion_m", "epsilon_r", "corriente_A",
               "distancia_m", "radio_m", "vueltas_por_metro")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tipo = "condensador"
        self.parametros = {
            "tension_V": 12.0,
            "separacion_m": 0.001,
            "epsilon_r": 4.0,
            "corriente_A": 2.0,
            "distancia_m": 0.01,
            "radio_m": 0.05,
            "vueltas_por_metro": 1000.0,
        }
        self.setMinimumSize(360, 240)
        self.setAccessibleName("Esquemas de condensador, conductor, espira, bobina y fuente")

    def fijar(self, tipo: str, **params: float) -> None:
        if tipo not in self.TIPOS:
            raise ValueError(f"esquema no soportado: {tipo!r} (validos: {', '.join(self.TIPOS)})")
        for clave, valor in params.items():
            if clave not in self._CLAVES:
                raise ValueError(f"parametro no soportado: {clave!r} (validos: {', '.join(self._CLAVES)})")
            valor = float(valor)
            if not math.isfinite(valor) or valor <= 0:
                raise ValueError(f"{clave} debe ser finito y > 0, llego {valor!r}")
            if clave == "epsilon_r" and valor < 1.0:
                raise ValueError(f"epsilon_r debe ser >= 1, llego {valor!r}")
            self.parametros[clave] = valor
        self.tipo = tipo
        self.update()

    def magnitudes(self) -> dict[str, float]:
        p = self.parametros
        if self.tipo == "condensador":
            campo_e = p["tension_V"] / p["separacion_m"]
            return {"campo_E_V_m": campo_e,
                    "desplazamiento_D_C_m2": self._EPS0 * p["epsilon_r"] * campo_e}
        if self.tipo == "conductor":
            return {"campo_B_T": self._MU0 * p["corriente_A"] / (2.0 * math.pi * p["distancia_m"])}
        if self.tipo == "espira":
            return {"campo_B_centro_T": self._MU0 * p["corriente_A"] / (2.0 * p["radio_m"])}
        if self.tipo == "solenoide":
            return {"campo_B_interior_T": self._MU0 * p["vueltas_por_metro"] * p["corriente_A"]}
        return {"fem_V": p["tension_V"]}

    @staticmethod
    def _flecha(pintor, x1: float, y1: float, x2: float, y2: float) -> None:
        pintor.drawLine(int(x1), int(y1), int(x2), int(y2))
        if math.hypot(x2 - x1, y2 - y1) < 1.0:
            return
        ang = math.atan2(y2 - y1, x2 - x1)
        for desv in (2.6, -2.6):
            pintor.drawLine(int(x2), int(y2),
                            int(x2 + 9.0 * math.cos(ang + desv)), int(y2 + 9.0 * math.sin(ang + desv)))

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        pintor.setPen(QPen(Qt.GlobalColor.black))
        titulos = {"condensador": "Condensador plano con dielectrico",
                   "conductor": "Conductor recto con corriente",
                   "espira": "Espira circular con corriente",
                   "solenoide": "Solenoide (bobina larga)",
                   "fuente": "Fuente de fem"}
        pintor.drawText(8, 18, titulos[self.tipo] + " (longitudes declarativas, no a escala)")
        pintor.drawText(8, 36, "; ".join(f"{k} = {v:.6g}" for k, v in self.magnitudes().items()))
        cx, cy = ancho / 2.0, alto / 2.0 + 14.0
        p = self.parametros
        if self.tipo == "condensador":
            for x, signo in ((cx - 70.0, "+"), (cx + 70.0, "-")):
                pintor.drawRect(int(x) - 5, int(cy - 70), 10, 140)
                pintor.drawText(int(x) - 4, int(cy - 80), signo)
            pintor.setPen(QPen(Qt.GlobalColor.gray))
            hx = int(cx - 56)
            while hx < int(cx + 58):
                pintor.drawLine(hx, int(cy - 56), hx, int(cy + 56))
                hx += 18
            pintor.setPen(QPen(Qt.GlobalColor.black))
            for yy in (cy - 45.0, cy, cy + 45.0):
                self._flecha(pintor, cx - 56, yy, cx + 56, yy)
            pintor.drawText(int(cx - 120), int(cy + 92),
                            f"dielectrico eps_r={p['epsilon_r']:g}; d={p['separacion_m'] * 1000:g} mm; E de + a -")
        elif self.tipo == "conductor":
            pintor.drawLine(int(cx), 48, int(cx), int(alto - 24))
            self._flecha(pintor, cx, alto - 64.0, cx, 64.0)
            pintor.drawText(int(cx) + 8, int(alto - 70), f"I = {p['corriente_A']:g} A")
            for r in (34.0, 58.0, 82.0):
                pintor.drawEllipse(int(cx - r), int(cy - r), int(2 * r), int(2 * r))
                self._flecha(pintor, cx + r, cy + 9, cx + r, cy - 9)
            pintor.drawEllipse(int(cx + 82) - 3, int(cy) - 3, 6, 6)
            pintor.drawText(int(cx + 94), int(cy) - 6, f"r = {p['distancia_m'] * 1000:g} mm")
        elif self.tipo == "espira":
            r_px = min(ancho, alto) * 0.26
            pintor.drawEllipse(int(cx - r_px), int(cy - r_px), int(2 * r_px), int(2 * r_px))
            self._flecha(pintor, cx - 16, cy - r_px, cx + 16, cy - r_px)
            pintor.drawText(int(cx + 22), int(cy - r_px) - 6, f"I = {p['corriente_A']:g} A")
            self._flecha(pintor, cx, cy - 26, cx, cy + 30)
            pintor.drawText(int(cx) - 3, int(cy) + 4, "x")
            pintor.drawText(int(cx + 8), int(cy + 52), "B en el centro (hacia dentro)")
            pintor.drawText(int(cx - r_px), int(cy + r_px) + 22, f"R = {p['radio_m'] * 1000:g} mm")
        elif self.tipo == "solenoide":
            x0, x1, y0, y1 = cx - 150.0, cx + 150.0, cy - 55.0, cy + 55.0
            pintor.drawLine(int(x0 - 24), int(y0), int(x1 + 24), int(y0))
            self._flecha(pintor, x0 - 20, y0, x0 + 30, y0)
            pintor.drawText(int(x0 - 20), int(y0) - 8,
                            f"I = {p['corriente_A']:g} A; n = {p['vueltas_por_metro']:g} 1/m")
            for i in range(7):
                x = x0 + i * (x1 - x0) / 6.0
                pintor.drawEllipse(int(x) - 14, int(y0), 28, int(y1 - y0))
            for yy in (cy - 24.0, cy, cy + 24.0):
                self._flecha(pintor, x0 + 12, yy, x1 - 12, yy)
            pintor.drawText(int(cx - 60), int(y1) + 24, "B interior uniforme (ideal)")
        else:
            pintor.drawLine(int(cx - 150), int(cy), int(cx + 150), int(cy))
            for bx, mitad, signo in ((cx - 60, 38.0, "+"), (cx - 44, 20.0, "-"),
                                     (cx + 10, 38.0, "+"), (cx + 26, 20.0, "-")):
                pintor.drawLine(int(bx), int(cy - mitad), int(bx), int(cy + mitad))
                pintor.drawText(int(bx) - 3, int(cy - mitad - 8), signo)
            pintor.drawEllipse(int(cx - 150) - 3, int(cy) - 3, 6, 6)
            pintor.drawEllipse(int(cx + 150) - 3, int(cy) - 3, 6, 6)
            pintor.drawText(int(cx - 70), int(cy - 66), f"FEM = {p['tension_V']:g} V (fuente ideal, sin carga)")
        pintor.end()


class LienzoVolumenControl(QWidget):
    """Volumen de control y balance de energia (§9.15.3).

    Convencion de signos declarada: los flujos de entrada y salida son
    magnitudes >= 0 con su sentido en la etiqueta; Qdot > 0 entra en el
    volumen de control y Wdot > 0 sale de el (trabajo realizado por el
    sistema). El balance etiquetado es
        dE/dt = suma(entradas) - suma(salidas) + Qdot - Wdot
    y el regimen es estacionario si el balance es cero. El dibujo es un
    esquema declarativo: las posiciones de las flechas no estan a escala.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.entradas: list[tuple[str, float]] = []
        self.salidas: list[tuple[str, float]] = []
        self.calor_W = 0.0
        self.trabajo_W = 0.0
        self.setMinimumSize(360, 240)
        self.setAccessibleName("Diagrama de volumen de control y balance")

    @staticmethod
    def _limpiar(flujos, nombre: str) -> list[tuple[str, float]]:
        limpios: list[tuple[str, float]] = []
        for etiqueta, valor in flujos:
            etiqueta = str(etiqueta).strip()
            valor = float(valor)
            if not etiqueta:
                raise ValueError(f"flujo de {nombre} sin etiqueta")
            if not math.isfinite(valor) or valor < 0:
                raise ValueError(f"flujo {etiqueta!r} debe ser finito y >= 0, llego {valor!r}")
            limpios.append((etiqueta, valor))
        return limpios

    def fijar(self, entradas, salidas, calor_W: float, trabajo_W: float) -> None:
        limpias_in = self._limpiar(list(entradas), "entrada")
        limpias_out = self._limpiar(list(salidas), "salida")
        if not limpias_in and not limpias_out:
            raise ValueError("el volumen de control necesita al menos un flujo")
        calor_W = float(calor_W)
        trabajo_W = float(trabajo_W)
        if not math.isfinite(calor_W) or not math.isfinite(trabajo_W):
            raise ValueError("Qdot y Wdot deben ser finitos")
        self.entradas = limpias_in
        self.salidas = limpias_out
        self.calor_W = calor_W
        self.trabajo_W = trabajo_W
        self.update()

    def magnitudes(self) -> dict[str, float]:
        suma_in = sum(v for _e, v in self.entradas)
        suma_out = sum(v for _e, v in self.salidas)
        return {"entradas_W": suma_in, "salidas_W": suma_out,
                "balance_dEdt_W": suma_in - suma_out + self.calor_W - self.trabajo_W}

    @staticmethod
    def _flecha(pintor, x1: float, y1: float, x2: float, y2: float) -> None:
        pintor.drawLine(int(x1), int(y1), int(x2), int(y2))
        if math.hypot(x2 - x1, y2 - y1) < 1.0:
            return
        ang = math.atan2(y2 - y1, x2 - x1)
        for desv in (2.6, -2.6):
            pintor.drawLine(int(x2), int(y2),
                            int(x2 + 9.0 * math.cos(ang + desv)), int(y2 + 9.0 * math.sin(ang + desv)))

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        pintor.setPen(QPen(Qt.GlobalColor.black))
        pintor.drawText(8, 18, "Volumen de control y balance (Q > 0 entra; W > 0 sale)")
        balance = self.magnitudes()["balance_dEdt_W"]
        pintor.drawText(8, 36, f"dE/dt = entradas - salidas + Q - W = {balance:.6g} W"
                        + (" (estacionario)" if balance == 0.0 else ""))
        cx, cy = ancho / 2.0, alto / 2.0 + 10.0
        mitad_x = min(130.0, ancho * 0.22)
        mitad_y = 75.0
        x0, x1, y0, y1 = cx - mitad_x, cx + mitad_x, cy - mitad_y, cy + mitad_y
        def _filas(flujos):
            if not flujos:
                return []
            paso = (y1 - y0) / (len(flujos) + 1)
            return [(y0 + paso * (i + 1), etq, val) for i, (etq, val) in enumerate(flujos)]
        for yy, etq, val in _filas(self.entradas):
            self._flecha(pintor, x0 - 64, yy, x0, yy)
            pintor.drawText(max(4, int(x0 - 190)), int(yy) - 6, f"{etq} {val:g} W")
        for yy, etq, val in _filas(self.salidas):
            self._flecha(pintor, x1, yy, x1 + 64, yy)
            pintor.drawText(int(x1 + 70), int(yy) - 6, f"{etq} {val:g} W")
        pintor.drawRect(int(x0), int(y0), int(x1 - x0), int(y1 - y0))
        pintor.drawText(int(cx - 42), int(y0) + 20, "Volumen de control")
        if self.calor_W >= 0:
            self._flecha(pintor, cx, y0 - 34, cx, y0)
        else:
            self._flecha(pintor, cx, y0, cx, y0 - 34)
        pintor.drawText(int(cx) + 8, int(y0) - 14, f"Q = {self.calor_W:g} W")
        if self.trabajo_W >= 0:
            self._flecha(pintor, cx, y1, cx, y1 + 34)
        else:
            self._flecha(pintor, cx, y1 + 34, cx, y1)
        pintor.drawText(int(cx) + 8, int(y1) + 30, f"W = {self.trabajo_W:g} W")
        pintor.drawText(int(cx - 70), int(y1) - 10, f"dE/dt = {balance:.6g} W")
        pintor.end()


class LienzoInstrumentos(QWidget):
    """Instrumentos y sensores detallados (§9.15.3): multimetro, osciloscopio y termopar.

    Esquemas de frente de equipo con manecillas/sondas y la lectura
    calculada de los parametros suministrados, no glifos de banco (eso es
    LienzoExperimento): el multimetro lee V, I o V/I segun el modo; el
    osciloscopio dibuja la senoide suministrada con tiempo autoescalado
    declarado (2 periodos en pantalla) y da pico, pico-pico, rms y
    periodo; el termopar da la tension de Seebeck S*(Tm - Tr). Las
    longitudes del dibujo son declarativas, no estan a escala.
    """

    TIPOS = ("multimetro", "osciloscopio", "termopar")
    MODOS = ("V", "A", "Ω")
    _CLAVES = ("tension_V", "corriente_A", "amplitud_V", "frecuencia_Hz",
               "offset_V", "seebeck_uV_K", "temp_medida_C", "temp_ref_C")
    _POSITIVOS = {"tension_V", "corriente_A", "amplitud_V", "frecuencia_Hz", "seebeck_uV_K"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tipo = "multimetro"
        self.modo = "V"
        self.parametros = {
            "tension_V": 12.0,
            "corriente_A": 2.0,
            "amplitud_V": 3.0,
            "frecuencia_Hz": 1000.0,
            "offset_V": 0.5,
            "seebeck_uV_K": 41.0,
            "temp_medida_C": 100.0,
            "temp_ref_C": 25.0,
        }
        self.setMinimumSize(360, 260)
        self.setAccessibleName("Esquemas de instrumentos y sensores")

    def fijar(self, tipo: str, modo: str = "V", **params: float) -> None:
        if tipo not in self.TIPOS:
            raise ValueError(f"instrumento no soportado: {tipo!r} (validos: {', '.join(self.TIPOS)})")
        if modo not in self.MODOS:
            raise ValueError(f"modo de multimetro no soportado: {modo!r} (validos: V, A, Ω)")
        for clave, valor in params.items():
            if clave not in self._CLAVES:
                raise ValueError(f"parametro no soportado: {clave!r} (validos: {', '.join(self._CLAVES)})")
            valor = float(valor)
            if not math.isfinite(valor):
                raise ValueError(f"{clave} debe ser finito, llego {valor!r}")
            if clave in self._POSITIVOS and valor <= 0:
                raise ValueError(f"{clave} debe ser > 0, llego {valor!r}")
            self.parametros[clave] = valor
        self.tipo = tipo
        self.modo = modo
        self.update()

    def magnitudes(self) -> dict[str, float]:
        p = self.parametros
        if self.tipo == "multimetro":
            if self.modo == "V":
                return {"lectura_V": p["tension_V"]}
            if self.modo == "A":
                return {"lectura_A": p["corriente_A"]}
            return {"lectura_ohm": p["tension_V"] / p["corriente_A"]}
        if self.tipo == "osciloscopio":
            return {"tension_pico_V": p["amplitud_V"],
                    "tension_pico_pico_V": 2.0 * p["amplitud_V"],
                    "tension_rms_V": p["amplitud_V"] / math.sqrt(2.0),
                    "periodo_s": 1.0 / p["frecuencia_Hz"],
                    "offset_V": p["offset_V"]}
        salto = p["temp_medida_C"] - p["temp_ref_C"]
        return {"salto_temperatura_C": salto,
                "tension_uV": p["seebeck_uV_K"] * salto}

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
        pintor = QPainter(self)
        ancho, alto = self.width(), self.height()
        pintor.setPen(QPen(Qt.GlobalColor.black))
        titulos = {"multimetro": f"Multimetro (modo {self.modo})",
                   "osciloscopio": "Osciloscopio (senoide; 2 periodos en pantalla, escala declarada)",
                   "termopar": "Termopar (sensor de temperatura)"}
        pintor.drawText(8, 18, titulos[self.tipo] + " (longitudes declarativas, no a escala)")
        pintor.drawText(8, 36, "; ".join(f"{k} = {v:.6g}" for k, v in self.magnitudes().items()))
        cx, cy = ancho / 2.0, alto / 2.0 + 12.0
        p = self.parametros
        if self.tipo == "multimetro":
            bw, bh = max(130.0, ancho * 0.36), max(150.0, alto * 0.60)
            bx, by = cx - bw * 0.72, cy - bh / 2.0
            pintor.drawRect(int(bx), int(by), int(bw), int(bh))
            pintor.drawRect(int(bx) + 14, int(by) + 14, int(bw) - 28, 42)
            lectura = next(iter(self.magnitudes().values()))
            unidad = {"V": "V", "A": "A", "Ω": "ohm"}[self.modo]
            pintor.drawText(int(bx) + 22, int(by) + 40, f"{lectura:.6g} {unidad}")
            dcx, dcy = bx + bw / 2.0, by + bh - 62
            pintor.drawEllipse(int(dcx - 26), int(dcy - 26), 52, 52)
            ang = math.radians({"V": -50.0, "A": 0.0, "Ω": 50.0}[self.modo])
            pintor.drawLine(int(dcx), int(dcy), int(dcx + 20 * math.sin(ang)), int(dcy - 20 * math.cos(ang)))
            for etq, grados in (("V", -50.0), ("A", 0.0), ("Ω", 50.0)):
                rad = math.radians(grados)
                pintor.drawText(int(dcx + 32 * math.sin(rad)) - 3, int(dcy - 32 * math.cos(rad)) + 4, etq)
            for jx, etq in ((bx + bw * 0.28, "COM"), (bx + bw * 0.72, self.modo)):
                pintor.drawEllipse(int(jx) - 7, int(by + bh - 18), 14, 14)
                pintor.drawText(int(jx) - 12, int(by + bh) + 14, etq)
            rx0, rx1 = cx + 56, cx + 150
            pintor.drawLine(int(bx + bw), int(by + bh - 11), int(rx0), int(cy))
            pintor.drawLine(int(bx + bw), int(by + bh - 11), int(rx1), int(cy))
            puntos = [(rx0 + (rx1 - rx0) * k / 6.0,
                       cy + (-7.0 if k % 2 == 1 else 7.0) * (0 if k in (0, 6) else 1))
                      for k in range(7)]
            for k in range(6):
                pintor.drawLine(int(puntos[k][0]), int(puntos[k][1]), int(puntos[k + 1][0]), int(puntos[k + 1][1]))
            pintor.drawText(int(rx0 - 10), int(cy) - 16,
                            f"carga: V={p['tension_V']:g} V, I={p['corriente_A']:g} A")
        elif self.tipo == "osciloscopio":
            bx, by = cx - ancho * 0.37, cy - alto * 0.33
            bw, bh = ancho * 0.74, alto * 0.66
            pintor.drawRect(int(bx), int(by), int(bw), int(bh))
            sx, sy, sw, sh = bx + 18, by + 16, bw * 0.62, bh - 32
            pintor.setPen(QPen(Qt.GlobalColor.gray))
            for i in range(11):
                pintor.drawLine(int(sx + sw * i / 10.0), int(sy), int(sx + sw * i / 10.0), int(sy + sh))
            for i in range(9):
                pintor.drawLine(int(sx), int(sy + sh * i / 8.0), int(sx + sw), int(sy + sh * i / 8.0))
            pintor.setPen(QPen(Qt.GlobalColor.black))
            pintor.drawRect(int(sx), int(sy), int(sw), int(sh))
            escala = (sh / 2.0 - 8.0) / (p["amplitud_V"] + abs(p["offset_V"]) + 1e-30)
            n_puntos = 90
            anterior = None
            for i in range(n_puntos + 1):
                frac = i / n_puntos
                px = sx + frac * sw
                py = sy + sh / 2.0 - p["offset_V"] * escala \
                    - p["amplitud_V"] * escala * math.sin(2.0 * math.pi * 2.0 * frac)
                if anterior is not None:
                    pintor.drawLine(int(anterior[0]), int(anterior[1]), int(px), int(py))
                anterior = (px, py)
            for ky, etq in ((by + 52, "TIME"), (by + 96, "VOLTS")):
                pintor.drawEllipse(int(sx + sw + 26), int(ky) - 13, 26, 26)
                pintor.drawText(int(sx + sw + 18), int(ky) + 30, etq)
            pintor.drawRect(int(sx + 26), int(by + bh - 16), 22, 12)
            pintor.drawText(int(sx + 54), int(by + bh) - 4,
                            f"entrada: senoide A={p['amplitud_V']:g} V, f={p['frecuencia_Hz']:g} Hz")
        else:
            mx, my = cx, cy + 8
            pintor.drawEllipse(int(mx - 46), int(my - 46), 92, 92)
            pintor.drawText(int(mx - 30), int(my) + 4, f"{self.magnitudes()['tension_uV']:.6g} uV")
            pintor.drawText(int(mx - 34), int(my) - 58, "voltimetro")
            hx, hy = cx + 168, cy + 8
            rx, ry = cx - 168, cy + 8
            pintor.drawEllipse(int(hx) - 5, int(hy) - 5, 10, 10)
            pintor.drawEllipse(int(rx) - 5, int(ry) - 5, 10, 10)
            pintor.drawText(int(hx) - 44, int(hy) - 14, f"medida {p['temp_medida_C']:g} C")
            pintor.drawText(int(rx) - 44, int(ry) - 14, f"referencia {p['temp_ref_C']:g} C")
            pintor.drawLine(int(hx), int(hy), int(hx), int(hy - 54))
            pintor.drawLine(int(hx), int(hy - 54), int(mx + 22), int(hy - 54))
            pintor.drawLine(int(mx + 22), int(hy - 54), int(mx + 22), int(my - 30))
            pintor.drawLine(int(rx), int(ry), int(rx), int(ry + 54))
            pintor.drawLine(int(rx), int(ry + 54), int(mx - 22), int(ry + 54))
            pintor.drawLine(int(mx - 22), int(ry + 54), int(mx - 22), int(my + 30))
            pintor.drawText(int(mx - 120), int(my + 86),
                            f"S = {p['seebeck_uV_K']:g} uV/K (suministrado)")
        pintor.end()


class VistaCampo3DConClic(PlotView3D):
    """PlotView3D con selección por clic (PHY-VIS-003, §9.72).

    Un clic sin arrastre selecciona el vértice visible (curvas/mallas)
    más cercano al píxel, proyectado con la misma transformación del
    pintor; el arrastre sigue rotando la cámara (comportamiento heredado).
    La selección hace snap al vértice: se declara, no es un punto continuo.
    """

    def __init__(self, title: str = "", parent=None):
        super().__init__(title, parent)
        self.al_seleccionar_punto = None
        self._pos_pulsacion: tuple[float, float] | None = None

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._pos_pulsacion = (event.position().x(), event.position().y())
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().mouseReleaseEvent(event)
        if self._pos_pulsacion is None:
            return
        dx = event.position().x() - self._pos_pulsacion[0]
        dy = event.position().y() - self._pos_pulsacion[1]
        self._pos_pulsacion = None
        if dx * dx + dy * dy > 25.0:
            return  # fue un arrastre de rotación, no una selección
        punto = self._punto_mas_cercano(event.position().x(), event.position().y())
        if punto is not None and self.al_seleccionar_punto is not None:
            self.al_seleccionar_punto(punto)

    def _punto_mas_cercano(self, x_px: float, y_px: float):
        marco = self._marco()
        ancho, alto = self.width(), self.height()
        if marco is None or ancho < 80 or alto < 80:
            return None
        los, his = marco
        centro = [(a + b) / 2 for a, b in zip(los, his)]
        radio = max([b - a for a, b in zip(los, his)] + [1e-9]) / 2
        escala = min(ancho, alto - 30) / 2 / max(radio, 1e-9) * 0.85
        ox, oy = ancho / 2, 30 + (alto - 30) / 2
        candidatos = [pt for _n, xs, ys, zs in self.curvas for pt in zip(xs, ys, zs)]
        candidatos += [pt for _n, _nu, _nv, pts in self.mallas for pt in pts]
        mejor = None
        mejor_d2 = None
        for pt in candidatos:
            if any(c != c for c in pt):
                continue
            sx, sy, _prof = self._proyecta(pt, centro, radio, escala, ox, oy)
            d2 = (sx - x_px) ** 2 + (sy - y_px) ** 2
            if mejor_d2 is None or d2 < mejor_d2:
                mejor, mejor_d2 = pt, d2
        if mejor is None or mejor_d2 > 40.0 ** 2:
            return None
        return (float(mejor[0]), float(mejor[1]), float(mejor[2]))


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
        # Animación temporal (PHY-VIS-004) y paneles coordinados (PHY-VIS-005):
        # un único índice temporal sincroniza gráfica (prefijo calculado),
        # etiqueta de lectura con tiempo físico y valor. Sin interpolación:
        # cada fotograma es un prefijo de la serie del resultado.
        self._series_completas: list = []
        self._fotogramas: tuple = ()
        self._grafica_actual = None
        self._timer_anim = QTimer(self)
        self._timer_anim.setInterval(60)
        self._timer_anim.timeout.connect(self._avanzar_animacion)
        fila_anim = QHBoxLayout()
        self.btn_reproducir = QPushButton("▶ Reproducir")
        self.btn_reproducir.setToolTip("Reproduce/pausa la animación temporal de la gráfica")
        self.btn_reproducir.clicked.connect(self._alternar_reproduccion)
        self.btn_paso_anim = QPushButton("Paso →")
        self.btn_paso_anim.clicked.connect(self._paso_animacion)
        self.slider_anim = QSlider(Qt.Orientation.Horizontal)
        self.slider_anim.setRange(0, 100)
        self.slider_anim.setValue(100)
        self.slider_anim.setToolTip("Scrubber temporal: coordina gráfica y lectura")
        self.slider_anim.valueChanged.connect(self._sincronizar_tiempo)
        self.lbl_lectura = QLabel("sin gráfica temporal")
        fila_anim.addWidget(self.btn_reproducir)
        fila_anim.addWidget(self.btn_paso_anim)
        fila_anim.addWidget(self.slider_anim, 1)
        lay_grafica.addLayout(fila_anim)
        lay_grafica.addWidget(self.lbl_lectura)
        # Exportación de figuras/datos (§9.15.6): vectorial SVG/PDF, raster PNG, CSV.
        fila_exp = QHBoxLayout()
        for _fmt, _txt in (("svg", "Exportar SVG"), ("pdf", "Exportar PDF"),
                           ("png", "Exportar PNG"), ("csv", "Exportar CSV"),
                           ("informe", "Informe HTML")):
            _btn = QPushButton(_txt)
            _btn.clicked.connect(lambda _ok=False, f=_fmt: self._exportar_grafica(f))
            fila_exp.addWidget(_btn)
        fila_exp.addStretch(1)
        lay_grafica.addLayout(fila_exp)
        self.pestañas_resultados.addTab(self.texto_informe, "Informe Textual")
        self.pestañas_resultados.addTab(widget_grafica, "Gráfica")
        # DCL editable (PHY-VIS-002): tabla de fuerzas + lienzo vectorial.
        widget_dcl = QWidget()
        lay_dcl = QVBoxLayout(widget_dcl)
        self.tabla_dcl = QTableWidget(0, 3)
        self.tabla_dcl.setHorizontalHeaderLabels(["Nombre", "Fx (N)", "Fy (N)"])
        self.tabla_dcl.itemChanged.connect(self._actualizar_dcl)
        self.lienzo_dcl = LienzoDCL()
        self.lbl_resultante_dcl = QLabel("Resultante: —")
        fila_dcl = QHBoxLayout()
        self.btn_anadir_fuerza = QPushButton("Añadir fuerza")
        self.btn_anadir_fuerza.clicked.connect(lambda: self._anadir_fuerza_dcl())
        self.btn_eliminar_fuerza = QPushButton("Eliminar fuerza seleccionada")
        self.btn_eliminar_fuerza.clicked.connect(self._eliminar_fuerza_dcl)
        self.btn_guardar_proyecto = QPushButton("Guardar proyecto DCL")
        self.btn_guardar_proyecto.clicked.connect(self._guardar_proyecto_dcl)
        self.btn_cargar_proyecto = QPushButton("Cargar proyecto DCL")
        self.btn_cargar_proyecto.clicked.connect(self._cargar_proyecto_dcl)
        fila_dcl.addWidget(self.btn_anadir_fuerza)
        fila_dcl.addWidget(self.btn_eliminar_fuerza)
        fila_dcl.addWidget(self.btn_guardar_proyecto)
        fila_dcl.addWidget(self.btn_cargar_proyecto)
        fila_elem = QHBoxLayout()
        fila_elem.addWidget(QLabel("Elemento:"))
        self.combo_elemento = QComboBox()
        self.combo_elemento.addItems(TIPOS_ELEMENTO_DCL)
        self.btn_anadir_elemento = QPushButton("Añadir elemento")
        self.btn_anadir_elemento.clicked.connect(self._anadir_elemento_dcl)
        self.btn_eliminar_elemento = QPushButton("Eliminar elemento")
        self.btn_eliminar_elemento.clicked.connect(self._eliminar_elemento_dcl)
        fila_elem.addWidget(self.combo_elemento)
        fila_elem.addWidget(self.btn_anadir_elemento)
        fila_elem.addWidget(self.btn_eliminar_elemento)
        self.lista_elementos = QListWidget()
        self.lista_elementos.setMaximumHeight(84)
        lay_dcl.addWidget(self.tabla_dcl, 1)
        lay_dcl.addLayout(fila_dcl)
        lay_dcl.addLayout(fila_elem)
        lay_dcl.addWidget(self.lista_elementos)
        lay_dcl.addWidget(self.lienzo_dcl, 1)
        lay_dcl.addWidget(self.lbl_resultante_dcl)
        self.pestañas_resultados.addTab(widget_dcl, "DCL (editable)")
        # Campo 3D (PHY-VIS-003): reutiliza PlotView3D con líneas radiales.
        widget_campo = QWidget()
        lay_campo = QVBoxLayout(widget_campo)
        self.vista3d = VistaCampo3DConClic("Campo de carga puntual")
        self.vista3d.al_seleccionar_punto = self._seleccionar_punto_campo3d
        self._niveles_v: list[float] = [10.0]
        fila_campo = QHBoxLayout()
        fila_campo.addWidget(QLabel("Carga (nC):"))
        self.spin_carga = QDoubleSpinBox()
        self.spin_carga.setRange(-100.0, 100.0)
        self.spin_carga.setDecimals(1)
        self.spin_carga.setValue(10.0)
        self.spin_carga.valueChanged.connect(self._actualizar_campo3d)
        self.spin_carga.valueChanged.connect(self._consultar_punto_campo)
        fila_campo.addWidget(self.spin_carga)
        self.combo_modo_campo = QComboBox()
        self.combo_modo_campo.addItems(["Carga puntual", "Dos cargas iguales"])
        self.combo_modo_campo.currentTextChanged.connect(self._actualizar_campo3d)
        self.combo_modo_campo.currentTextChanged.connect(self._consultar_punto_campo)
        fila_campo.addWidget(self.combo_modo_campo)
        fila_campo.addWidget(QLabel("Separación (m):"))
        self.spin_sep = QDoubleSpinBox()
        self.spin_sep.setRange(0.1, 4.0)
        self.spin_sep.setDecimals(2)
        self.spin_sep.setValue(1.0)
        self.spin_sep.valueChanged.connect(self._actualizar_campo3d)
        self.spin_sep.valueChanged.connect(self._consultar_punto_campo)
        fila_campo.addWidget(self.spin_sep)
        fila_campo.addWidget(QLabel("Nivel V (V):"))
        self.spin_nivel = QDoubleSpinBox()
        self.spin_nivel.setRange(-2000.0, 2000.0)
        self.spin_nivel.setDecimals(1)
        self.spin_nivel.setValue(10.0)
        fila_campo.addWidget(self.spin_nivel)
        self.btn_anadir_nivel = QPushButton("Añadir nivel")
        self.btn_anadir_nivel.clicked.connect(self._anadir_nivel)
        self.btn_quitar_nivel = QPushButton("Quitar nivel")
        self.btn_quitar_nivel.clicked.connect(self._quitar_nivel)
        fila_campo.addWidget(self.btn_anadir_nivel)
        fila_campo.addWidget(self.btn_quitar_nivel)
        fila_campo.addStretch(1)
        lay_campo.addLayout(fila_campo)
        self.lista_niveles = QListWidget()
        self.lista_niveles.setMaximumHeight(64)
        self.lista_niveles.addItem("10 V")
        lay_campo.addWidget(self.lista_niveles)
        lay_campo.addWidget(self.vista3d, 1)
        # Selección de punto: consulta de V/E de la carga puntual en (x,y,z)
        fila_punto = QHBoxLayout()
        fila_punto.addWidget(QLabel("Punto (x, y, z) m:"))
        self.spin_punto_x = QDoubleSpinBox()
        self.spin_punto_y = QDoubleSpinBox()
        self.spin_punto_z = QDoubleSpinBox()
        for _spin, _valor in ((self.spin_punto_x, 3.0), (self.spin_punto_y, 0.0), (self.spin_punto_z, 0.0)):
            _spin.setRange(-10.0, 10.0)
            _spin.setDecimals(2)
            _spin.setValue(_valor)
            _spin.valueChanged.connect(self._consultar_punto_campo)
            fila_punto.addWidget(_spin)
        lay_campo.addLayout(fila_punto)
        self.lbl_punto_campo = QLabel("—")
        lay_campo.addWidget(self.lbl_punto_campo)
        self.lbl_campo_desc = QLabel("—")
        lay_campo.addWidget(self.lbl_campo_desc)
        self.pestañas_resultados.addTab(widget_campo, "Campo 3D")
        # Incertidumbre y residuos (PHY-VIS-007): banda ±1σ y residuos del ajuste.
        widget_incert = QWidget()
        lay_incert = QVBoxLayout(widget_incert)
        self.grafica_banda = PlotView("Ajuste con banda ±1σ", "x", "y")
        self.grafica_residuos = PlotView("Residuos", "x", "residuo (unidades de y)")
        self.lbl_incert_desc = QLabel(
            "este resultado no incluye visualización de incertidumbre/residuos")
        lay_incert.addWidget(self.grafica_banda, 1)
        lay_incert.addWidget(self.grafica_residuos, 1)
        lay_incert.addWidget(self.lbl_incert_desc)
        self.pestañas_resultados.addTab(widget_incert, "Incertidumbre")
        # Secciones por capas (§9.15.3): tabla editable + lienzo de estratos.
        widget_seccion = QWidget()
        lay_seccion = QVBoxLayout(widget_seccion)
        self.tabla_capas = QTableWidget(0, 2)
        self.tabla_capas.setHorizontalHeaderLabels(["Capa", "Espesor (rel)"])
        self.tabla_capas.itemChanged.connect(self._actualizar_seccion)
        fila_capa = QHBoxLayout()
        fila_capa.addWidget(QLabel("Capa:"))
        self.edit_nombre_capa = QLineEdit("SiO2")
        fila_capa.addWidget(self.edit_nombre_capa)
        fila_capa.addWidget(QLabel("Espesor:"))
        self.spin_espesor_capa = QDoubleSpinBox()
        self.spin_espesor_capa.setRange(0.1, 100.0)
        self.spin_espesor_capa.setValue(1.0)
        fila_capa.addWidget(self.spin_espesor_capa)
        self.btn_anadir_capa = QPushButton("Añadir capa")
        self.btn_anadir_capa.clicked.connect(self._anadir_capa_ui)
        self.btn_eliminar_capa = QPushButton("Eliminar capa")
        self.btn_eliminar_capa.clicked.connect(self._eliminar_capa_ui)
        fila_capa.addWidget(self.btn_anadir_capa)
        fila_capa.addWidget(self.btn_eliminar_capa)
        self.lienzo_seccion = LienzoSeccionCapas()
        lay_seccion.addWidget(self.tabla_capas, 1)
        lay_seccion.addLayout(fila_capa)
        lay_seccion.addWidget(self.lienzo_seccion, 1)
        self.pestañas_resultados.addTab(widget_seccion, "Secciones")
        # Niveles de energía (§9.15.3): energías y transiciones editables.
        widget_niv = QWidget()
        lay_niv = QVBoxLayout(widget_niv)
        fila_niv1 = QHBoxLayout()
        fila_niv1.addWidget(QLabel("Energía (eV):"))
        self.spin_nivel_energia = QDoubleSpinBox()
        self.spin_nivel_energia.setRange(-100.0, 100.0)
        self.spin_nivel_energia.setDecimals(3)
        self.spin_nivel_energia.setValue(0.0)
        fila_niv1.addWidget(self.spin_nivel_energia)
        self.btn_anadir_nivel_energia = QPushButton("Añadir nivel")
        self.btn_anadir_nivel_energia.clicked.connect(self._anadir_nivel_ui)
        self.btn_eliminar_nivel_energia = QPushButton("Eliminar nivel")
        self.btn_eliminar_nivel_energia.clicked.connect(self._eliminar_nivel_ui)
        fila_niv1.addWidget(self.btn_anadir_nivel_energia)
        fila_niv1.addWidget(self.btn_eliminar_nivel_energia)
        self.lista_niveles_e = QListWidget()
        self.lista_niveles_e.setMaximumHeight(84)
        fila_niv2 = QHBoxLayout()
        fila_niv2.addWidget(QLabel("Transición:"))
        self.combo_trans_desde = QComboBox()
        fila_niv2.addWidget(self.combo_trans_desde)
        fila_niv2.addWidget(QLabel("→"))
        self.combo_trans_hasta = QComboBox()
        fila_niv2.addWidget(self.combo_trans_hasta)
        self.btn_anadir_transicion = QPushButton("Añadir transición")
        self.btn_anadir_transicion.clicked.connect(self._anadir_transicion_ui)
        fila_niv2.addWidget(self.btn_anadir_transicion)
        self.lienzo_niveles = LienzoNivelesEnergia()
        lay_niv.addLayout(fila_niv1)
        lay_niv.addWidget(self.lista_niveles_e)
        lay_niv.addLayout(fila_niv2)
        lay_niv.addWidget(self.lienzo_niveles, 1)
        self.pestañas_resultados.addTab(widget_niv, "Niveles")
        # Red cristalina y rayos de lente (§9.15.3)
        widget_cristal = QWidget()
        lay_cristal = QVBoxLayout(widget_cristal)
        fila_cristal = QHBoxLayout()
        fila_cristal.addWidget(QLabel("Estructura:"))
        self.combo_estructura_cristal = QComboBox()
        self.combo_estructura_cristal.addItems(["sc", "bcc", "fcc", "diamante"])
        self.combo_estructura_cristal.setCurrentText("fcc")
        self.combo_estructura_cristal.currentTextChanged.connect(self._cambiar_estructura_cristal)
        fila_cristal.addWidget(self.combo_estructura_cristal)
        fila_cristal.addWidget(QLabel("Celdas/eje:"))
        self.spin_celdas_cristal = QDoubleSpinBox()
        self.spin_celdas_cristal.setRange(1.0, 4.0)
        self.spin_celdas_cristal.setDecimals(0)
        self.spin_celdas_cristal.setValue(1.0)
        self.spin_celdas_cristal.valueChanged.connect(self._cambiar_estructura_cristal)
        fila_cristal.addWidget(self.spin_celdas_cristal)
        fila_cristal.addStretch(1)
        self.lbl_cristal_desc = QLabel(
            "Celda convencional cúbica; enlaces = vecinos más próximos (declarado).")
        self.lienzo_cristal = LienzoRedCristalina()
        lay_cristal.addLayout(fila_cristal)
        lay_cristal.addWidget(self.lienzo_cristal, 1)
        lay_cristal.addWidget(self.lbl_cristal_desc)
        self.pestañas_resultados.addTab(widget_cristal, "Cristal")
        widget_rayos = QWidget()
        lay_rayos = QVBoxLayout(widget_rayos)
        fila_rayos = QHBoxLayout()
        fila_rayos.addWidget(QLabel("Distancia al objeto (m):"))
        self.spin_dist_objeto = QDoubleSpinBox()
        self.spin_dist_objeto.setRange(0.01, 5.0)
        self.spin_dist_objeto.setDecimals(3)
        self.spin_dist_objeto.setValue(0.30)
        fila_rayos.addWidget(self.spin_dist_objeto)
        fila_rayos.addWidget(QLabel("Focal (m, + convergente):"))
        self.spin_focal_rayos = QDoubleSpinBox()
        self.spin_focal_rayos.setRange(-5.0, 5.0)
        self.spin_focal_rayos.setDecimals(3)
        self.spin_focal_rayos.setValue(0.10)
        fila_rayos.addWidget(self.spin_focal_rayos)
        fila_rayos.addWidget(QLabel("Altura objeto (m):"))
        self.spin_altura_objeto = QDoubleSpinBox()
        self.spin_altura_objeto.setRange(0.005, 1.0)
        self.spin_altura_objeto.setDecimals(3)
        self.spin_altura_objeto.setValue(0.04)
        fila_rayos.addWidget(self.spin_altura_objeto)
        for _spin in (self.spin_dist_objeto, self.spin_focal_rayos, self.spin_altura_objeto):
            _spin.valueChanged.connect(self._actualizar_rayos)
        self.lienzo_rayos = LienzoRayosOptica()
        self.lbl_rayos_imagen = QLabel("—")
        lay_rayos.addLayout(fila_rayos)
        lay_rayos.addWidget(self.lienzo_rayos, 1)
        lay_rayos.addWidget(self.lbl_rayos_imagen)
        self.pestañas_resultados.addTab(widget_rayos, "Rayos")
        # Esquema de circuito sencillo (§9.15.3): tabla editable + lazo dibujado.
        # El cálculo eléctrico detallado vive en CircuitsLab (enlace documental).
        widget_circuito = QWidget()
        lay_circuito = QVBoxLayout(widget_circuito)
        self.tabla_circuito = QTableWidget(0, 3)
        self.tabla_circuito.setHorizontalHeaderLabels(["Tipo", "Valor", "Etiqueta"])
        self.tabla_circuito.itemChanged.connect(self._actualizar_circuito)
        fila_circuito = QHBoxLayout()
        fila_circuito.addWidget(QLabel("Tipo:"))
        self.combo_tipo_circuito = QComboBox()
        self.combo_tipo_circuito.addItems(TIPOS_COMPONENTE_CIRCUITO)
        fila_circuito.addWidget(self.combo_tipo_circuito)
        fila_circuito.addWidget(QLabel("Valor:"))
        self.spin_valor_circuito = QDoubleSpinBox()
        self.spin_valor_circuito.setRange(-10000.0, 10000.0)
        self.spin_valor_circuito.setDecimals(2)
        self.spin_valor_circuito.setValue(100.0)
        fila_circuito.addWidget(self.spin_valor_circuito)
        fila_circuito.addWidget(QLabel("Etiqueta:"))
        self.edit_etiqueta_circuito = QLineEdit("R1")
        fila_circuito.addWidget(self.edit_etiqueta_circuito)
        self.btn_anadir_componente = QPushButton("Añadir componente")
        self.btn_anadir_componente.clicked.connect(self._anadir_componente_ui)
        self.btn_eliminar_componente = QPushButton("Eliminar componente")
        self.btn_eliminar_componente.clicked.connect(self._eliminar_componente_ui)
        fila_circuito.addWidget(self.btn_anadir_componente)
        fila_circuito.addWidget(self.btn_eliminar_componente)
        self.btn_exportar_circuitslab = QPushButton("Exportar a CircuitsLab (.cir)")
        self.btn_exportar_circuitslab.clicked.connect(self._exportar_circuito_circuitslab)
        self.btn_copiar_circuitslab = QPushButton("Copiar netlist SPICE")
        self.btn_copiar_circuitslab.clicked.connect(self._copiar_circuito_circuitslab)
        self.lbl_circuito_enlace = QLabel(
            "Sin exportar: guarda un .cir o copia el netlist y pegalo en CircuitsLab (Importar SPICE).")
        fila_enlace_circuito = QHBoxLayout()
        fila_enlace_circuito.addWidget(self.btn_exportar_circuitslab)
        fila_enlace_circuito.addWidget(self.btn_copiar_circuitslab)
        self.lienzo_circuito = LienzoCircuitoSimple()
        self.lbl_circuito_desc = QLabel(
            "Esquema en lazo (profundidad de detalle de dibujo, no de cálculo): "
            "el análisis eléctrico completo vive en CircuitsLab.")
        lay_circuito.addWidget(self.tabla_circuito, 1)
        lay_circuito.addLayout(fila_circuito)
        lay_circuito.addWidget(self.lienzo_circuito, 1)
        lay_circuito.addWidget(self.lbl_circuito_desc)
        lay_circuito.addLayout(fila_enlace_circuito)
        lay_circuito.addWidget(self.lbl_circuito_enlace)
        self.pestañas_resultados.addTab(widget_circuito, "Circuito")
        # Esquema de experimento (§9.15.3): banco lineal de elementos.
        widget_exp = QWidget()
        lay_exp = QVBoxLayout(widget_exp)
        fila_exp_ui = QHBoxLayout()
        fila_exp_ui.addWidget(QLabel("Elemento:"))
        self.combo_tipo_experimento = QComboBox()
        self.combo_tipo_experimento.addItems(LienzoExperimento.TIPOS)
        fila_exp_ui.addWidget(self.combo_tipo_experimento)
        fila_exp_ui.addWidget(QLabel("Etiqueta:"))
        self.edit_etiqueta_experimento = QLineEdit("Láser")
        fila_exp_ui.addWidget(self.edit_etiqueta_experimento)
        self.btn_anadir_elemento_exp = QPushButton("Añadir al banco")
        self.btn_anadir_elemento_exp.clicked.connect(self._anadir_elemento_exp_ui)
        self.btn_eliminar_elemento_exp = QPushButton("Eliminar del banco")
        self.btn_eliminar_elemento_exp.clicked.connect(self._eliminar_elemento_exp_ui)
        fila_exp_ui.addWidget(self.btn_anadir_elemento_exp)
        fila_exp_ui.addWidget(self.btn_eliminar_elemento_exp)
        self.lienzo_experimento = LienzoExperimento()
        self.lista_experimento = QListWidget()
        self.lista_experimento.setMaximumHeight(84)
        lay_exp.addLayout(fila_exp_ui)
        lay_exp.addWidget(self.lista_experimento)
        lay_exp.addWidget(self.lienzo_experimento, 1)
        self.pestañas_resultados.addTab(widget_exp, "Experimento")
        # Diagrama de ciclo p-V (§9.15.3): estados editables + procesos clasificados.
        widget_ciclo = QWidget()
        lay_ciclo = QVBoxLayout(widget_ciclo)
        self.tabla_estados = QTableWidget(0, 3)
        self.tabla_estados.setHorizontalHeaderLabels(["Estado", "p (Pa)", "V (m3)"])
        self.tabla_estados.itemChanged.connect(self._actualizar_ciclo)
        fila_ciclo = QHBoxLayout()
        fila_ciclo.addWidget(QLabel("p (Pa):"))
        self.spin_p_estado = QDoubleSpinBox()
        self.spin_p_estado.setRange(1000.0, 10000000.0)
        self.spin_p_estado.setDecimals(0)
        self.spin_p_estado.setValue(100000.0)
        fila_ciclo.addWidget(self.spin_p_estado)
        fila_ciclo.addWidget(QLabel("V (m3):"))
        self.spin_v_estado = QDoubleSpinBox()
        self.spin_v_estado.setRange(0.0001, 10.0)
        self.spin_v_estado.setDecimals(4)
        self.spin_v_estado.setValue(0.001)
        fila_ciclo.addWidget(self.spin_v_estado)
        self.btn_anadir_estado = QPushButton("Añadir estado")
        self.btn_anadir_estado.clicked.connect(self._anadir_estado_ui)
        self.btn_eliminar_estado = QPushButton("Eliminar estado")
        self.btn_eliminar_estado.clicked.connect(self._eliminar_estado_ui)
        fila_ciclo.addWidget(self.btn_anadir_estado)
        fila_ciclo.addWidget(self.btn_eliminar_estado)
        fila_ciclo.addWidget(QLabel("γ:"))
        self.spin_gamma_ciclo = QDoubleSpinBox()
        self.spin_gamma_ciclo.setRange(1.0, 2.0)
        self.spin_gamma_ciclo.setDecimals(2)
        self.spin_gamma_ciclo.setValue(1.4)
        self.spin_gamma_ciclo.valueChanged.connect(self._actualizar_ciclo)
        fila_ciclo.addWidget(self.spin_gamma_ciclo)
        self.chk_cerrar_ciclo = QCheckBox("Cerrar el ciclo")
        self.chk_cerrar_ciclo.toggled.connect(self._actualizar_ciclo)
        fila_ciclo.addWidget(self.chk_cerrar_ciclo)
        self.lienzo_ciclo = LienzoCicloPV()
        self.lbl_ciclo_procesos = QLabel("—")
        lay_ciclo.addWidget(self.tabla_estados, 1)
        lay_ciclo.addLayout(fila_ciclo)
        lay_ciclo.addWidget(self.lienzo_ciclo, 1)
        lay_ciclo.addWidget(self.lbl_ciclo_procesos)
        self.pestañas_resultados.addTab(widget_ciclo, "Ciclo")
        for _etq, _pres, _vol in (("1", 100000.0, 0.001), ("2", 100000.0, 0.002), ("3", 200000.0, 0.001)):
            _fila = self.tabla_estados.rowCount()
            self.tabla_estados.insertRow(_fila)
            self.tabla_estados.setItem(_fila, 0, QTableWidgetItem(_etq))
            self.tabla_estados.setItem(_fila, 1, QTableWidgetItem(f"{_pres:g}"))
            self.tabla_estados.setItem(_fila, 2, QTableWidgetItem(f"{_vol:g}"))
        self.chk_cerrar_ciclo.setChecked(True)
        self._actualizar_ciclo()
        widget_esq = QWidget()
        lay_esq = QVBoxLayout(widget_esq)
        fila_esq = QHBoxLayout()
        fila_esq.addWidget(QLabel("Esquema:"))
        self.combo_esquema_em = QComboBox()
        self.combo_esquema_em.addItems(list(LienzoEsquemasEM.TIPOS))
        fila_esq.addWidget(self.combo_esquema_em)
        fila_esq.addWidget(QLabel("V (V):"))
        self.spin_tension_esq = QDoubleSpinBox()
        self.spin_tension_esq.setRange(0.01, 1000.0)
        self.spin_tension_esq.setDecimals(2)
        self.spin_tension_esq.setValue(12.0)
        fila_esq.addWidget(self.spin_tension_esq)
        fila_esq.addWidget(QLabel("d (mm):"))
        self.spin_sep_mm_esq = QDoubleSpinBox()
        self.spin_sep_mm_esq.setRange(0.01, 1000.0)
        self.spin_sep_mm_esq.setDecimals(2)
        self.spin_sep_mm_esq.setValue(1.0)
        fila_esq.addWidget(self.spin_sep_mm_esq)
        fila_esq.addWidget(QLabel("eps_r:"))
        self.spin_epsilon_esq = QDoubleSpinBox()
        self.spin_epsilon_esq.setRange(1.0, 80.0)
        self.spin_epsilon_esq.setDecimals(2)
        self.spin_epsilon_esq.setValue(4.0)
        fila_esq.addWidget(self.spin_epsilon_esq)
        fila_esq.addWidget(QLabel("I (A):"))
        self.spin_corriente_esq = QDoubleSpinBox()
        self.spin_corriente_esq.setRange(0.001, 1000.0)
        self.spin_corriente_esq.setDecimals(3)
        self.spin_corriente_esq.setValue(2.0)
        fila_esq.addWidget(self.spin_corriente_esq)
        fila_esq.addWidget(QLabel("r/R (mm):"))
        self.spin_radio_mm_esq = QDoubleSpinBox()
        self.spin_radio_mm_esq.setRange(0.1, 10000.0)
        self.spin_radio_mm_esq.setDecimals(2)
        self.spin_radio_mm_esq.setValue(50.0)
        fila_esq.addWidget(self.spin_radio_mm_esq)
        fila_esq.addWidget(QLabel("n (1/m):"))
        self.spin_vueltas_esq = QDoubleSpinBox()
        self.spin_vueltas_esq.setRange(1.0, 1000000.0)
        self.spin_vueltas_esq.setDecimals(0)
        self.spin_vueltas_esq.setValue(1000.0)
        fila_esq.addWidget(self.spin_vueltas_esq)
        self.lienzo_esquemas_em = LienzoEsquemasEM()
        self.lbl_esquema_em = QLabel("—")
        self.combo_esquema_em.currentTextChanged.connect(self._actualizar_esquema_em)
        for _spin in (self.spin_tension_esq, self.spin_sep_mm_esq, self.spin_epsilon_esq,
                      self.spin_corriente_esq, self.spin_radio_mm_esq, self.spin_vueltas_esq):
            _spin.valueChanged.connect(self._actualizar_esquema_em)
        lay_esq.addLayout(fila_esq)
        lay_esq.addWidget(self.lienzo_esquemas_em, 1)
        lay_esq.addWidget(self.lbl_esquema_em)
        self.pestañas_resultados.addTab(widget_esq, "Esquemas E/M")
        self._actualizar_esquema_em()
        widget_vc = QWidget()
        lay_vc = QVBoxLayout(widget_vc)
        self.tabla_flujos_vc = QTableWidget(0, 3)
        self.tabla_flujos_vc.setHorizontalHeaderLabels(["Tipo", "Flujo", "Valor (W)"])
        fila_vc = QHBoxLayout()
        self.combo_tipo_flujo_vc = QComboBox()
        self.combo_tipo_flujo_vc.addItems(["entrada", "salida"])
        fila_vc.addWidget(self.combo_tipo_flujo_vc)
        self.line_etiqueta_flujo_vc = QLineEdit("flujo")
        fila_vc.addWidget(self.line_etiqueta_flujo_vc)
        fila_vc.addWidget(QLabel("Valor (W):"))
        self.spin_valor_flujo_vc = QDoubleSpinBox()
        self.spin_valor_flujo_vc.setRange(0.0, 10000000.0)
        self.spin_valor_flujo_vc.setDecimals(1)
        self.spin_valor_flujo_vc.setValue(1000.0)
        fila_vc.addWidget(self.spin_valor_flujo_vc)
        self.btn_anadir_flujo_vc = QPushButton("Añadir flujo")
        fila_vc.addWidget(self.btn_anadir_flujo_vc)
        self.btn_eliminar_flujo_vc = QPushButton("Eliminar flujo")
        fila_vc.addWidget(self.btn_eliminar_flujo_vc)
        fila_vc.addWidget(QLabel("Qdot (W, + entra):"))
        self.spin_q_vc = QDoubleSpinBox()
        self.spin_q_vc.setRange(-10000000.0, 10000000.0)
        self.spin_q_vc.setDecimals(1)
        self.spin_q_vc.setValue(-500.0)
        fila_vc.addWidget(self.spin_q_vc)
        fila_vc.addWidget(QLabel("Wdot (W, + sale):"))
        self.spin_w_vc = QDoubleSpinBox()
        self.spin_w_vc.setRange(-10000000.0, 10000000.0)
        self.spin_w_vc.setDecimals(1)
        self.spin_w_vc.setValue(1000.0)
        fila_vc.addWidget(self.spin_w_vc)
        self.lienzo_volumen_control = LienzoVolumenControl()
        self.lbl_balance_vc = QLabel("—")
        self.tabla_flujos_vc.itemChanged.connect(self._actualizar_volumen_control)
        self.btn_anadir_flujo_vc.clicked.connect(self._anadir_flujo_vc_ui)
        self.btn_eliminar_flujo_vc.clicked.connect(self._eliminar_flujo_vc_ui)
        self.spin_q_vc.valueChanged.connect(self._actualizar_volumen_control)
        self.spin_w_vc.valueChanged.connect(self._actualizar_volumen_control)
        lay_vc.addWidget(self.tabla_flujos_vc, 1)
        lay_vc.addLayout(fila_vc)
        lay_vc.addWidget(self.lienzo_volumen_control, 1)
        lay_vc.addWidget(self.lbl_balance_vc)
        self.pestañas_resultados.addTab(widget_vc, "Volumen de control")
        for _tipo, _etq, _val in (("entrada", "corriente de entrada", 5000.0), ("salida", "corriente de salida", 3000.0)):
            _fila = self.tabla_flujos_vc.rowCount()
            self.tabla_flujos_vc.insertRow(_fila)
            self.tabla_flujos_vc.setItem(_fila, 0, QTableWidgetItem(_tipo))
            self.tabla_flujos_vc.setItem(_fila, 1, QTableWidgetItem(_etq))
            self.tabla_flujos_vc.setItem(_fila, 2, QTableWidgetItem(f"{_val:g}"))
        self._actualizar_volumen_control()
        widget_inst = QWidget()
        lay_inst = QVBoxLayout(widget_inst)
        fila_inst1 = QHBoxLayout()
        fila_inst1.addWidget(QLabel("Instrumento:"))
        self.combo_instrumento = QComboBox()
        self.combo_instrumento.addItems(list(LienzoInstrumentos.TIPOS))
        fila_inst1.addWidget(self.combo_instrumento)
        fila_inst1.addWidget(QLabel("Modo (multimetro):"))
        self.combo_modo_inst = QComboBox()
        self.combo_modo_inst.addItems(list(LienzoInstrumentos.MODOS))
        fila_inst1.addWidget(self.combo_modo_inst)
        fila_inst2 = QHBoxLayout()
        fila_inst2.addWidget(QLabel("V (V):"))
        self.spin_tension_inst = QDoubleSpinBox()
        self.spin_tension_inst.setRange(0.01, 1000.0)
        self.spin_tension_inst.setDecimals(2)
        self.spin_tension_inst.setValue(12.0)
        fila_inst2.addWidget(self.spin_tension_inst)
        fila_inst2.addWidget(QLabel("I (A):"))
        self.spin_corriente_inst = QDoubleSpinBox()
        self.spin_corriente_inst.setRange(0.001, 1000.0)
        self.spin_corriente_inst.setDecimals(3)
        self.spin_corriente_inst.setValue(2.0)
        fila_inst2.addWidget(self.spin_corriente_inst)
        fila_inst2.addWidget(QLabel("Amplitud (V):"))
        self.spin_amplitud_inst = QDoubleSpinBox()
        self.spin_amplitud_inst.setRange(0.001, 1000.0)
        self.spin_amplitud_inst.setDecimals(3)
        self.spin_amplitud_inst.setValue(3.0)
        fila_inst2.addWidget(self.spin_amplitud_inst)
        fila_inst2.addWidget(QLabel("Frecuencia (Hz):"))
        self.spin_frecuencia_inst = QDoubleSpinBox()
        self.spin_frecuencia_inst.setRange(0.01, 10000000.0)
        self.spin_frecuencia_inst.setDecimals(1)
        self.spin_frecuencia_inst.setValue(1000.0)
        fila_inst2.addWidget(self.spin_frecuencia_inst)
        fila_inst3 = QHBoxLayout()
        fila_inst3.addWidget(QLabel("Offset (V):"))
        self.spin_offset_inst = QDoubleSpinBox()
        self.spin_offset_inst.setRange(-100.0, 100.0)
        self.spin_offset_inst.setDecimals(2)
        self.spin_offset_inst.setValue(0.5)
        fila_inst3.addWidget(self.spin_offset_inst)
        fila_inst3.addWidget(QLabel("Seebeck (uV/K):"))
        self.spin_seebeck_inst = QDoubleSpinBox()
        self.spin_seebeck_inst.setRange(0.01, 1000.0)
        self.spin_seebeck_inst.setDecimals(2)
        self.spin_seebeck_inst.setValue(41.0)
        fila_inst3.addWidget(self.spin_seebeck_inst)
        fila_inst3.addWidget(QLabel("T medida (C):"))
        self.spin_tmed_inst = QDoubleSpinBox()
        self.spin_tmed_inst.setRange(-200.0, 2000.0)
        self.spin_tmed_inst.setDecimals(1)
        self.spin_tmed_inst.setValue(100.0)
        fila_inst3.addWidget(self.spin_tmed_inst)
        fila_inst3.addWidget(QLabel("T referencia (C):"))
        self.spin_tref_inst = QDoubleSpinBox()
        self.spin_tref_inst.setRange(-200.0, 2000.0)
        self.spin_tref_inst.setDecimals(1)
        self.spin_tref_inst.setValue(25.0)
        fila_inst3.addWidget(self.spin_tref_inst)
        self.lienzo_instrumentos = LienzoInstrumentos()
        self.lbl_instrumento = QLabel("—")
        self.combo_instrumento.currentTextChanged.connect(self._actualizar_instrumento)
        self.combo_modo_inst.currentTextChanged.connect(self._actualizar_instrumento)
        for _spin in (self.spin_tension_inst, self.spin_corriente_inst, self.spin_amplitud_inst,
                      self.spin_frecuencia_inst, self.spin_offset_inst, self.spin_seebeck_inst,
                      self.spin_tmed_inst, self.spin_tref_inst):
            _spin.valueChanged.connect(self._actualizar_instrumento)
        lay_inst.addLayout(fila_inst1)
        lay_inst.addLayout(fila_inst2)
        lay_inst.addLayout(fila_inst3)
        lay_inst.addWidget(self.lienzo_instrumentos, 1)
        lay_inst.addWidget(self.lbl_instrumento)
        self.pestañas_resultados.addTab(widget_inst, "Instrumentos")
        self._actualizar_instrumento()
        self.lienzo_experimento.anadir_elemento("fuente", "Láser")
        self.lienzo_experimento.anadir_elemento("muestra", "Muestra")
        self.lienzo_experimento.anadir_elemento("detector", "Detector")
        for _tipo, _etq in self.lienzo_experimento.elementos:
            self.lista_experimento.addItem(f"{_tipo}: {_etq}")
        self.combo_tipo_circuito.setCurrentText("fuente")
        self.spin_valor_circuito.setValue(9.0)
        self.edit_etiqueta_circuito.setText("V1")
        self._anadir_componente_ui()
        self.combo_tipo_circuito.setCurrentText("resistencia")
        self.spin_valor_circuito.setValue(100.0)
        self.edit_etiqueta_circuito.setText("R1")
        self._anadir_componente_ui()
        self._actualizar_rayos()
        self.lienzo_niveles.anadir_nivel(-3.4)
        self.lienzo_niveles.anadir_nivel(-1.5)
        self._sincronizar_widgets_niveles()
        self._anadir_capa_ui()
        self.edit_nombre_capa.setText("Si")
        self.spin_espesor_capa.setValue(5.0)
        self._anadir_capa_ui()
        self._actualizar_campo3d()
        self._consultar_punto_campo()
        self._anadir_fuerza_dcl("Peso", 0.0, -49.0)
        self._anadir_fuerza_dcl("Normal", 0.0, 49.0)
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
            self._series_completas = []
            self._fotogramas = ()
            self._grafica_actual = None
            self.grafica_banda.set_series([])
            self.grafica_residuos.set_series([])
            self.lbl_incert_desc.setText(
                "este resultado no incluye visualización de incertidumbre/residuos")
            self._timer_anim.stop()
            self.lbl_lectura.setText("sin gráfica temporal")
            self.btn_reproducir.setText("▶ Reproducir")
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
        # Animación/paneles coordinados: fotogramas por prefijo de la 1ª serie.
        self._grafica_actual = res.grafica
        self._series_completas = series_graf
        if series_graf:
            _nom0, _xs0, _ys0 = series_graf[0]
            self._fotogramas = fotogramas_prefijo(_xs0, _ys0, 101)
        else:
            self._fotogramas = ()
        self.slider_anim.blockSignals(True)
        self.slider_anim.setValue(100)
        self.slider_anim.blockSignals(False)
        self._sincronizar_tiempo(100)
        # PHY-VIS-007: banda ±1σ y residuos si la operación los emite.
        _por_nombre = {n: (xs, ys) for n, xs, ys in series_graf}
        _banda = [(n, xs, ys) for n, xs, ys in series_graf
                  if n in ("datos", "ajuste", "ajuste +1σ", "ajuste -1σ")]
        self.grafica_banda.set_series(_banda)
        if "residuos" in _por_nombre:
            _xs_r, _ys_r = _por_nombre["residuos"]
            _cero = [("cero", [min(_xs_r), max(_xs_r)], [0.0, 0.0])] if _xs_r else []
            self.grafica_residuos.set_series(
                [("residuos", list(_xs_r), list(_ys_r))] + _cero)
            self.lbl_incert_desc.setText(
                "Banda ±1σ de la media ajustada y residuos (observado − predicho) frente a x")
        else:
            self.grafica_residuos.set_series([])
            self.lbl_incert_desc.setText(
                "este resultado no incluye visualización de incertidumbre/residuos")
        self.lbl_grafica_desc.setText(res.grafica.describe() if res.grafica else "este resultado no tiene gráfica")
    # -- PHY-VIS-002: diagrama de cuerpo libre editable --
    def _fuerzas_dcl(self) -> list[tuple[str, float, float]]:
        fuerzas: list[tuple[str, float, float]] = []
        for fila in range(self.tabla_dcl.rowCount()):
            nombre_item = self.tabla_dcl.item(fila, 0)
            nombre = nombre_item.text() if nombre_item else f"F{fila + 1}"
            valores = []
            for col in (1, 2):
                item = self.tabla_dcl.item(fila, col)
                try:
                    valores.append(float(item.text()) if item else 0.0)
                except ValueError:
                    valores.append(0.0)
            fuerzas.append((nombre or f"F{fila + 1}", valores[0], valores[1]))
        return fuerzas

    def _actualizar_dcl(self, *_args) -> None:
        fuerzas = self._fuerzas_dcl()
        self.lienzo_dcl.fuerzas = fuerzas
        self.lienzo_dcl.update()
        fx_total = sum(fx for _, fx, _ in fuerzas)
        fy_total = sum(fy for _, _, fy in fuerzas)
        mag_total = math.hypot(fx_total, fy_total)
        escala_ref = max([1.0] + [math.hypot(fx, fy) for _, fx, fy in fuerzas])
        equilibrado = abs(fx_total) <= 1e-9 * escala_ref and abs(fy_total) <= 1e-9 * escala_ref
        estado = "en equilibrio (ΣF ≈ 0)" if equilibrado else "no equilibrado"
        self.lbl_resultante_dcl.setText(
            f"Resultante: ΣFx={fx_total:.6g} N, ΣFy={fy_total:.6g} N, "
            f"|ΣF|={mag_total:.6g} N — {estado}"
        )

    def _anadir_fuerza_dcl(self, nombre: str = "Fuerza", fx: float = 0.0, fy: float = 0.0) -> None:
        fila = self.tabla_dcl.rowCount()
        self.tabla_dcl.insertRow(fila)
        for col, texto in enumerate((nombre, f"{fx:.6g}", f"{fy:.6g}")):
            self.tabla_dcl.setItem(fila, col, QTableWidgetItem(texto))
        self._actualizar_dcl()

    def _eliminar_fuerza_dcl(self) -> None:
        fila = self.tabla_dcl.currentRow()
        if fila >= 0:
            self.tabla_dcl.removeRow(fila)
        self._actualizar_dcl()

    # -- PHY-VIS-003: campo 3D de carga puntual --
    def _actualizar_campo3d(self, *_args) -> None:
        q_nc = self.spin_carga.value()
        if self.combo_modo_campo.currentText() == "Dos cargas iguales":
            sep = self.spin_sep.value()
            cargas = [(q_nc * 1e-9, (-sep / 2.0, 0.0, 0.0)),
                      (q_nc * 1e-9, (sep / 2.0, 0.0, 0.0))]
            mallas = [isosuperficie_potencial_cargas(cargas, v) for v in self._niveles_v]
            self.vista3d.set_datos([], list(mallas))
            niveles_txt = ", ".join(f"{v:g} V" for v in self._niveles_v)
            self.lbl_campo_desc.setText(
                f"Dos cargas iguales de {q_nc:.6g} nC separadas {sep:.6g} m: "
                f"equipotenciales por ray-casting (primer cruce desde el centro) "
                f"en niveles [{niveles_txt}]. Criterio (§9.15.4): método numérico "
                "declarado en `graficas.isosuperficie_potencial_cargas`. "
                "Arrastra para rotar la cámara.")
            return
        curvas = lineas_campo_carga_puntual(q_nc * 1e-9)
        mallas = mallas_equipotenciales_carga(q_nc * 1e-9)
        self.vista3d.set_datos(list(curvas), list(mallas))
        if q_nc > 0:
            sentido = "saliente (Q > 0)"
        elif q_nc < 0:
            sentido = "entrante (Q < 0)"
        else:
            sentido = "sin líneas (Q = 0)"
        self.lbl_campo_desc.setText(
            f"Carga {q_nc:.6g} nC: líneas de campo radiales {sentido} y "
            "mallas equipotenciales esféricas (r = 1.5, 3.0, 4.5 m de escena; "
            "V = kQ/r en cada una, con el signo de Q). "
            "Criterio de dibujo (§9.15.4): densidad y escala de escena "
            "normalizadas, no magnitudes físicas; escena radial 1–5 m. "
            "Arrastra para rotar la cámara."
        )

    # -- PHY-VIS-004/005: animación temporal y paneles coordinados --
    def _sincronizar_tiempo(self, valor: int) -> None:
        """Índice temporal único: actualiza gráfica y lectura a la vez."""
        if not self._fotogramas or not self._series_completas:
            self.lbl_lectura.setText("sin gráfica temporal")
            return
        idx = int(round(valor / 100 * (len(self._fotogramas) - 1)))
        xs_f, ys_f = self._fotogramas[idx]
        nombre = self._series_completas[0][0]
        series = [(nombre, list(xs_f), list(ys_f))] + list(self._series_completas[1:])
        self.grafica.set_series(series)
        self.lbl_lectura.setText(
            f"{self.grafica.x_label}: {xs_f[-1]:.6g} · "
            f"{self.grafica.y_label}: {ys_f[-1]:.6g} "
            f"(fotograma {idx + 1}/{len(self._fotogramas)})"
        )

    def _alternar_reproduccion(self) -> None:
        if self._timer_anim.isActive():
            self._timer_anim.stop()
            self.btn_reproducir.setText("▶ Reproducir")
            return
        if self.slider_anim.value() >= 100:
            self.slider_anim.setValue(0)
        self._timer_anim.start()
        self.btn_reproducir.setText("⏸ Pausar")

    def _avanzar_animacion(self) -> None:
        valor = self.slider_anim.value() + 2
        if valor >= 100:
            self.slider_anim.setValue(100)
            self._alternar_reproduccion()
        else:
            self.slider_anim.setValue(valor)

    def _paso_animacion(self) -> None:
        self.slider_anim.setValue(min(100, self.slider_anim.value() + 5))
    # -- Exportación de figuras/datos (§9.15.6) --
    def _renderizar_grafica_a(self, ruta: str, formato: str) -> bool:
        """Renderiza la gráfica actual a `ruta` (svg/pdf/png/csv)."""
        if formato == "csv":
            if self._grafica_actual is None:
                return False
            with open(ruta, "w", encoding="utf-8") as fh:
                fh.write(csv_de_grafica(self._grafica_actual))
            return True
        if formato == "svg":
            generador = QSvgGenerator()
            generador.setFileName(ruta)
            generador.setSize(self.grafica.size())
            pintor = QPainter(generador)
            self.grafica.render(pintor, QPoint(0, 0))
            pintor.end()
            return True
        if formato == "pdf":
            escritor = QPdfWriter(ruta)
            pintor = QPainter(escritor)
            self.grafica.render(pintor, QPoint(0, 0))
            pintor.end()
            return True
        if formato == "png":
            return bool(self.grafica.grab().save(ruta, "PNG"))
        return False

    def _exportar_grafica(self, formato: str) -> None:
        extension = "html" if formato == "informe" else formato
        ruta, _ = QFileDialog.getSaveFileName(
            self, f"Exportar gráfica ({formato.upper()})", f"grafica.{extension}")
        if not ruta:
            return
        ok = (self._exportar_informe_a(ruta) if formato == "informe"
              else self._renderizar_grafica_a(ruta, formato))
        if ok:
            self.lbl_grafica_desc.setText(f"Gráfica exportada a {ruta}")
        else:
            self.lbl_grafica_desc.setText("No hay gráfica exportable para este resultado")
    # -- PHY-VIS-002: elementos avanzados del DCL (apoyos/restricciones/poleas) --
    def _anadir_elemento_dcl(self) -> None:
        tipo = self.combo_elemento.currentText()
        self.lienzo_dcl.anadir_elemento(tipo)
        self.lista_elementos.addItem(tipo)

    def _eliminar_elemento_dcl(self) -> None:
        fila = self.lista_elementos.currentRow()
        if fila < 0:
            return
        self.lista_elementos.takeItem(fila)
        self.lienzo_dcl.eliminar_elemento(fila)
    # -- Informe completo (§9.15.6): figura + pie + método + unidades + hipótesis --
    def _construir_informe_html(self) -> str:
        res = self._resultado_actual
        if res is None or res.grafica is None:
            return ("<!doctype html><html><head><meta charset='utf-8'></head>"
                    "<body><p>Sin resultado con gráfica para informar.</p></body></html>")
        buffer = QBuffer()
        self.grafica.grab().save(buffer, "PNG")
        b64 = base64.b64encode(bytes(buffer.data().data())).decode("ascii")
        texto = informe_grafica_texto(
            res.grafica, res.operacion,
            f"{res.sello.method}: {res.sello.detail}",
            dict(res.unidades), list(res.hipotesis),
            fuente="PhysicsLab (motor general, cálculo local)",
            version=f"registro de {len(calculadoras.OPERACIONES)} operaciones",
        )
        filas = "".join(
            f"<tr><td>{html.escape(k)}</td><td>{html.escape(str(v))}</td>"
            f"<td>{html.escape(res.unidades.get(k, '—'))}</td></tr>"
            for k, v in res.valores.items())
        return (
            "<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>Informe — {html.escape(res.operacion)}</title></head><body>"
            f"<h1>Informe — {html.escape(res.operacion)}</h1>"
            f"<img alt='{html.escape(res.grafica.x_label)} frente a "
            f"{html.escape(res.grafica.y_label)}' "
            f"src='data:image/png;base64,{b64}'>"
            f"<p><i>Figura: {html.escape(res.grafica.describe())}</i></p>"
            f"<pre>{html.escape(texto)}</pre>"
            "<table border='1' cellpadding='5'>"
            "<tr><th>Magnitud</th><th>Valor</th><th>Unidades</th></tr>"
            f"{filas}</table></body></html>"
        )

    def _exportar_informe_a(self, ruta: str) -> bool:
        if self._resultado_actual is None or self._grafica_actual is None:
            return False
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(self._construir_informe_html())
        return True
    # -- Proyecto DCL JSON (§9.15.6) y consulta de punto en Campo 3D (§9.15.4) --
    def _exportar_proyecto_dcl_a(self, ruta: str) -> bool:
        texto = proyecto_dcl_a_texto(self._fuerzas_dcl(), list(self.lienzo_dcl.elementos))
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        return True

    def _importar_proyecto_dcl_desde(self, ruta: str) -> bool:
        try:
            with open(ruta, encoding="utf-8") as fh:
                fuerzas, elementos = proyecto_dcl_desde_texto(fh.read())
        except (OSError, ValueError):
            return False
        self.tabla_dcl.setRowCount(0)
        self.lienzo_dcl.elementos.clear()
        self.lista_elementos.clear()
        for nombre, fx, fy in fuerzas:
            self._anadir_fuerza_dcl(nombre, fx, fy)
        for tipo in elementos:
            self.lienzo_dcl.anadir_elemento(tipo)
            self.lista_elementos.addItem(tipo)
        self._actualizar_dcl()
        return True

    def _guardar_proyecto_dcl(self) -> None:
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar proyecto DCL", "proyecto_dcl.json", "JSON (*.json)")
        if ruta and self._exportar_proyecto_dcl_a(ruta):
            self.lbl_resultante_dcl.setText(f"Proyecto DCL guardado en {ruta}")

    def _cargar_proyecto_dcl(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Cargar proyecto DCL", "", "JSON (*.json)")
        if not ruta:
            return
        if self._importar_proyecto_dcl_desde(ruta):
            self.lbl_resultante_dcl.setText(f"Proyecto DCL cargado desde {ruta}")
            self._actualizar_dcl()
        else:
            self.lbl_resultante_dcl.setText("Proyecto DCL no válido (sin cambios)")

    def _consultar_punto_campo(self, *_args) -> None:
        punto = (self.spin_punto_x.value(), self.spin_punto_y.value(), self.spin_punto_z.value())
        q_carga = self.spin_carga.value() * 1e-9
        try:
            if self.combo_modo_campo.currentText() == "Dos cargas iguales":
                sep = self.spin_sep.value()
                v, campo, modulo = campo_cargas_en(
                    [(q_carga, (-sep / 2.0, 0.0, 0.0)), (q_carga, (sep / 2.0, 0.0, 0.0))], punto)
            else:
                v, campo, modulo = campo_carga_puntual_en(q_carga, punto)
        except ValueError:
            self.lbl_punto_campo.setText(
                "Punto en la carga: V y E son singulares (sin valor definible)")
            return
        self.lbl_punto_campo.setText(
            f"Punto ({punto[0]:g}, {punto[1]:g}, {punto[2]:g}) m: "
            f"V={v:.6g} V, E=({campo[0]:.6g}, {campo[1]:.6g}, {campo[2]:.6g}) V/m, "
            f"|E|={modulo:.6g} V/m")
    def _anadir_nivel(self) -> None:
        nivel = self.spin_nivel.value()
        if nivel not in self._niveles_v:
            self._niveles_v.append(nivel)
            self.lista_niveles.addItem(f"{nivel:g} V")
        self._actualizar_campo3d()

    def _quitar_nivel(self) -> None:
        fila = self.lista_niveles.currentRow()
        if fila < 0 or len(self._niveles_v) <= 1:
            return
        self._niveles_v.pop(fila)
        self.lista_niveles.takeItem(fila)
        self._actualizar_campo3d()
    def _seleccionar_punto_campo3d(self, punto: tuple[float, float, float]) -> None:
        """Snap del clic 3D a los spins de consulta y refresco de V/E."""
        for spin, valor in ((self.spin_punto_x, punto[0]),
                            (self.spin_punto_y, punto[1]),
                            (self.spin_punto_z, punto[2])):
            spin.blockSignals(True)
            spin.setValue(max(-10.0, min(10.0, float(valor))))
            spin.blockSignals(False)
        self._consultar_punto_campo()
    # -- Diagramas §9.15.3: secciones por capas y niveles de energía --
    def _actualizar_seccion(self, *_args) -> None:
        capas: list[tuple[str, float]] = []
        for fila in range(self.tabla_capas.rowCount()):
            nombre_item = self.tabla_capas.item(fila, 0)
            esp_item = self.tabla_capas.item(fila, 1)
            try:
                espesor = float(esp_item.text()) if esp_item else 0.0
            except ValueError:
                continue
            if espesor > 0:
                nombre = nombre_item.text() if nombre_item and nombre_item.text() else f"Capa {fila + 1}"
                capas.append((nombre, espesor))
        self.lienzo_seccion.capas = capas
        self.lienzo_seccion.update()

    def _anadir_capa_ui(self) -> None:
        nombre = self.edit_nombre_capa.text().strip() or f"Capa {self.tabla_capas.rowCount() + 1}"
        fila = self.tabla_capas.rowCount()
        self.tabla_capas.insertRow(fila)
        self.tabla_capas.setItem(fila, 0, QTableWidgetItem(nombre))
        self.tabla_capas.setItem(fila, 1, QTableWidgetItem(f"{self.spin_espesor_capa.value():.6g}"))
        self._actualizar_seccion()

    def _eliminar_capa_ui(self) -> None:
        fila = self.tabla_capas.currentRow()
        if fila >= 0:
            self.tabla_capas.removeRow(fila)
        self._actualizar_seccion()

    def _sincronizar_widgets_niveles(self) -> None:
        self.lista_niveles_e.clear()
        etiquetas = []
        for i, energia in enumerate(self.lienzo_niveles.niveles):
            etiqueta = f"E{i} = {energia:g} eV"
            etiquetas.append(etiqueta)
            self.lista_niveles_e.addItem(etiqueta)
        for combo in (self.combo_trans_desde, self.combo_trans_hasta):
            combo.clear()
            combo.addItems(etiquetas)

    def _anadir_nivel_ui(self) -> None:
        self.lienzo_niveles.anadir_nivel(self.spin_nivel_energia.value())
        self._sincronizar_widgets_niveles()

    def _eliminar_nivel_ui(self) -> None:
        fila = self.lista_niveles_e.currentRow()
        if fila < 0 or not self.lienzo_niveles.niveles:
            return
        self.lienzo_niveles.eliminar_nivel(fila)
        self._sincronizar_widgets_niveles()

    def _anadir_transicion_ui(self) -> None:
        try:
            self.lienzo_niveles.anadir_transicion(
                self.combo_trans_desde.currentIndex(), self.combo_trans_hasta.currentIndex())
        except ValueError:
            return  # selección inválida (p. ej. mismo nivel): sin cambios
    # -- Diagramas §9.15.3: cristal y rayos --
    def _cambiar_estructura_cristal(self, *_args) -> None:
        self.lienzo_cristal.fijar_estructura(
            self.combo_estructura_cristal.currentText(),
            int(self.spin_celdas_cristal.value()))

    def _actualizar_rayos(self, *_args) -> None:
        try:
            self.lienzo_rayos.fijar(
                self.spin_dist_objeto.value(),
                self.spin_focal_rayos.value(),
                self.spin_altura_objeto.value())
        except ValueError as exc:
            self.lbl_rayos_imagen.setText(f"Entrada no válida: {exc}")
            return
        img = self.lienzo_rayos.imagen()
        if img is None:
            self.lbl_rayos_imagen.setText("sin imagen: s = f (rayos de salida paralelos)")
        else:
            self.lbl_rayos_imagen.setText(
                f"s' = {img['distancia_imagen_m'] * 100:g} cm, "
                f"aumento = {img['aumento']:.6g}, "
                f"altura imagen = {img['altura_imagen_m'] * 100:g} cm")
    # -- Esquema de circuito sencillo (§9.15.3) --
    def _netlist_circuito_actual(self) -> str:
        return circuito_a_netlist_spice(self.lienzo_circuito.componentes)

    def _exportar_circuito_circuitslab(self) -> None:
        try:
            texto = self._netlist_circuito_actual()
        except ValueError as exc:
            self.lbl_circuito_enlace.setText(str(exc))
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar netlist para CircuitsLab", "circuito.cir", "Netlist SPICE (*.cir)")
        if not ruta:
            self.lbl_circuito_enlace.setText("Exportacion cancelada; el esquema no se ha guardado.")
            return
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        self.lbl_circuito_enlace.setText(
            f"Netlist guardado en {ruta}: cargalo en CircuitsLab con Importar SPICE.")

    def _copiar_circuito_circuitslab(self) -> None:
        try:
            texto = self._netlist_circuito_actual()
        except ValueError as exc:
            self.lbl_circuito_enlace.setText(str(exc))
            return
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText(texto)
        self.lbl_circuito_enlace.setText(
            "Netlist copiado: pegalo en CircuitsLab (Importar SPICE).")

    def _actualizar_circuito(self, *_args) -> None:
        componentes: list[tuple[str, str, float]] = []
        for fila in range(self.tabla_circuito.rowCount()):
            tipo_item = self.tabla_circuito.item(fila, 0)
            valor_item = self.tabla_circuito.item(fila, 1)
            etiqueta_item = self.tabla_circuito.item(fila, 2)
            tipo = tipo_item.text() if tipo_item else ""
            if tipo not in TIPOS_COMPONENTE_CIRCUITO:
                continue
            try:
                valor = float(valor_item.text()) if valor_item else 0.0
            except ValueError:
                continue
            if not math.isfinite(valor):
                continue
            etiqueta = etiqueta_item.text() if etiqueta_item and etiqueta_item.text() else tipo
            componentes.append((tipo, etiqueta, valor))
        self.lienzo_circuito.componentes = componentes
        self.lienzo_circuito.update()

    def _anadir_componente_ui(self) -> None:
        fila = self.tabla_circuito.rowCount()
        self.tabla_circuito.insertRow(fila)
        etiqueta = self.edit_etiqueta_circuito.text().strip() or self.combo_tipo_circuito.currentText()
        self.tabla_circuito.setItem(fila, 0, QTableWidgetItem(self.combo_tipo_circuito.currentText()))
        self.tabla_circuito.setItem(fila, 1, QTableWidgetItem(f"{self.spin_valor_circuito.value():.6g}"))
        self.tabla_circuito.setItem(fila, 2, QTableWidgetItem(etiqueta))
        self._actualizar_circuito()

    def _eliminar_componente_ui(self) -> None:
        fila = self.tabla_circuito.currentRow()
        if fila >= 0:
            self.tabla_circuito.removeRow(fila)
        self._actualizar_circuito()
    # -- Esquema de experimento (§9.15.3) --
    def _anadir_elemento_exp_ui(self) -> None:
        tipo = self.combo_tipo_experimento.currentText()
        etiqueta = self.edit_etiqueta_experimento.text().strip() or tipo
        self.lienzo_experimento.anadir_elemento(tipo, etiqueta)
        self.lista_experimento.addItem(f"{tipo}: {etiqueta}")

    def _eliminar_elemento_exp_ui(self) -> None:
        fila = self.lista_experimento.currentRow()
        if fila < 0:
            return
        self.lista_experimento.takeItem(fila)
        self.lienzo_experimento.eliminar_elemento(fila)
    # -- Diagrama de ciclo p-V (§9.15.3) --
    def _actualizar_instrumento(self, *_args) -> None:
        try:
            self.lienzo_instrumentos.fijar(
                self.combo_instrumento.currentText(),
                modo=self.combo_modo_inst.currentText(),
                tension_V=self.spin_tension_inst.value(),
                corriente_A=self.spin_corriente_inst.value(),
                amplitud_V=self.spin_amplitud_inst.value(),
                frecuencia_Hz=self.spin_frecuencia_inst.value(),
                offset_V=self.spin_offset_inst.value(),
                seebeck_uV_K=self.spin_seebeck_inst.value(),
                temp_medida_C=self.spin_tmed_inst.value(),
                temp_ref_C=self.spin_tref_inst.value(),
            )
        except ValueError as exc:
            self.lbl_instrumento.setText(str(exc))
            return
        mags = self.lienzo_instrumentos.magnitudes()
        self.lbl_instrumento.setText("; ".join(f"{k} = {v:.6g}" for k, v in mags.items()))

    def _actualizar_volumen_control(self, *_args) -> None:
        try:
            entradas: list[tuple[str, float]] = []
            salidas: list[tuple[str, float]] = []
            for fila in range(self.tabla_flujos_vc.rowCount()):
                tipo = self.tabla_flujos_vc.item(fila, 0).text().strip().lower()
                etiqueta = self.tabla_flujos_vc.item(fila, 1).text()
                valor = float(self.tabla_flujos_vc.item(fila, 2).text())
                if tipo == "entrada":
                    entradas.append((etiqueta, valor))
                elif tipo == "salida":
                    salidas.append((etiqueta, valor))
                else:
                    raise ValueError(f"tipo de flujo no valido: {tipo!r} (entrada/salida)")
            self.lienzo_volumen_control.fijar(entradas, salidas,
                                              self.spin_q_vc.value(), self.spin_w_vc.value())
        except (ValueError, AttributeError) as exc:
            self.lbl_balance_vc.setText(str(exc))
            return
        mags = self.lienzo_volumen_control.magnitudes()
        self.lbl_balance_vc.setText("; ".join(f"{k} = {v:.6g}" for k, v in mags.items()))

    def _anadir_flujo_vc_ui(self) -> None:
        fila = self.tabla_flujos_vc.rowCount()
        self.tabla_flujos_vc.insertRow(fila)
        self.tabla_flujos_vc.setItem(fila, 0, QTableWidgetItem(self.combo_tipo_flujo_vc.currentText()))
        self.tabla_flujos_vc.setItem(fila, 1, QTableWidgetItem(self.line_etiqueta_flujo_vc.text() or "flujo"))
        self.tabla_flujos_vc.setItem(fila, 2, QTableWidgetItem(f"{self.spin_valor_flujo_vc.value():g}"))
        self._actualizar_volumen_control()

    def _eliminar_flujo_vc_ui(self) -> None:
        seleccion = self.tabla_flujos_vc.selectedIndexes()
        if seleccion:
            self.tabla_flujos_vc.removeRow(seleccion[0].row())
        elif self.tabla_flujos_vc.rowCount() > 0:
            self.tabla_flujos_vc.removeRow(self.tabla_flujos_vc.rowCount() - 1)
        self._actualizar_volumen_control()

    def _actualizar_esquema_em(self, *_args) -> None:
        try:
            self.lienzo_esquemas_em.fijar(
                self.combo_esquema_em.currentText(),
                tension_V=self.spin_tension_esq.value(),
                separacion_m=self.spin_sep_mm_esq.value() / 1000.0,
                epsilon_r=self.spin_epsilon_esq.value(),
                corriente_A=self.spin_corriente_esq.value(),
                distancia_m=self.spin_radio_mm_esq.value() / 1000.0,
                radio_m=self.spin_radio_mm_esq.value() / 1000.0,
                vueltas_por_metro=self.spin_vueltas_esq.value(),
            )
        except ValueError as exc:
            self.lbl_esquema_em.setText(str(exc))
            return
        mags = self.lienzo_esquemas_em.magnitudes()
        self.lbl_esquema_em.setText("; ".join(f"{k} = {v:.6g}" for k, v in mags.items()))

    def _actualizar_ciclo(self, *_args) -> None:
        estados: list[tuple[str, float, float]] = []
        for fila in range(self.tabla_estados.rowCount()):
            etiqueta_item = self.tabla_estados.item(fila, 0)
            etiqueta = etiqueta_item.text() if etiqueta_item and etiqueta_item.text() else str(fila + 1)
            try:
                presion = float(self.tabla_estados.item(fila, 1).text())
                volumen = float(self.tabla_estados.item(fila, 2).text())
            except (AttributeError, TypeError, ValueError):
                continue
            estados.append((etiqueta, presion, volumen))
        try:
            self.lienzo_ciclo.fijar(
                estados, self.spin_gamma_ciclo.value(), self.chk_cerrar_ciclo.isChecked())
        except ValueError:
            self.lbl_ciclo_procesos.setText(
                "Estados no válidos (se requieren ≥2 con p, V > 0)")
            return
        procesos = self.lienzo_ciclo.procesos()
        self.lbl_ciclo_procesos.setText(
            "Procesos: " + " → ".join(procesos) if procesos else "sin procesos")

    def _anadir_estado_ui(self) -> None:
        fila = self.tabla_estados.rowCount()
        self.tabla_estados.insertRow(fila)
        self.tabla_estados.setItem(fila, 0, QTableWidgetItem(str(fila + 1)))
        self.tabla_estados.setItem(fila, 1, QTableWidgetItem(f"{self.spin_p_estado.value():.6g}"))
        self.tabla_estados.setItem(fila, 2, QTableWidgetItem(f"{self.spin_v_estado.value():.6g}"))
        self._actualizar_ciclo()

    def _eliminar_estado_ui(self) -> None:
        fila = self.tabla_estados.currentRow()
        if fila >= 0:
            self.tabla_estados.removeRow(fila)
        self._actualizar_ciclo()
