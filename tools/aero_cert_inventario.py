# SPDX-License-Identifier: MIT
"""Inventario canónico de certificación de A-01, A-02 y A-03 (AerospaceLab).

Cada ítem: (id, familia, alcance, estado, evidencia).

Estados:

* ``OFICIAL``: examen, libro de texto, clave de respuestas o norma (UIT/IAU) con solución impresa,
  resuelto por el motor y coincidente (regla 11). Es lo único que certifica.
* ``PUBLICADA``: ejemplo resuelto publicado que no es examen/libro/norma (Braeunig, apuntes web,
  fuente secundaria). No certifica.
* ``ORACULO``: solo evidencia independiente (float, scipy, RK4, identidades, otra biblioteca).
* ``PARCIAL``: el test hace parte del trabajo o solo parte del alcance tiene caso.
* ``HUECO``: no implementado.
* ``NA``: no es un cálculo validable por la regla 11 (arquitectura, interfaz, unidades, traza E0,
  ejercicios propios); se prueba con tests de dominio. Lleva motivo.

La puerta (``tools/aero_cert_gate.py``) falla mientras haya ítems que no sean OFICIAL o NA.
Este fichero solo se cambia con evidencia: un ítem sube a OFICIAL cuando su test de validación
oficial existe y pasa (la puerta comprueba que el fichero citado exista).
"""

from __future__ import annotations

ESTADOS = ("OFICIAL", "PUBLICADA", "ORACULO", "PARCIAL", "HUECO", "NA")

TD = "tests/test_aero_validacion_oficial_tudelft.py"
TDX = "tests/test_aero_validacion_oficial_tudelft_examenes.py"
BR = "tests/test_aero_validacion_oficial_braeunig.py"
OMS = "tests/test_aero_validacion_publicada_orbital_mechanics_space.py"
NPG = "tests/test_aero_geometria_nptel.py"
US = "tests/test_aero_atmosfera_superior.py"

ITEMS = [
    # ---------------------------------------------------------------- A-01 transferencias
    ("AT-01", "A-01", "Datos de enunciado con unidad", "NA", "infraestructura del parser; tests de dominio"),
    ("AT-02", "A-01", "Hohmann alrededor de un cuerpo", "OFICIAL", TD),
    ("AT-03", "A-01", "Hohmann interplanetaria (V∞, Δv)", "OFICIAL", TD),
    ("AT-04", "A-01", "Periodo circular y sinódico", "OFICIAL", TD),
    ("AT-05", "A-01", "Épocas de salida y llegada (fechas)", "OFICIAL", TD),
    ("AT-06", "A-01", "Ida y vuelta, estancia", "OFICIAL", TD),
    ("AT-07", "A-01", "Asistencia gravitatoria simétrica", "OFICIAL", TD),
    ("AT-10", "A-01", "Transferencia tangente en el perihelio, canónicas: Hohmann y parábola con llegada no tangente "
     "(ΔV2 por cosenos), TOF y fase de lanzamiento", "OFICIAL", "tests/test_aero_validacion_oficial_vt_transferencias.py"),
    ("AT-10e", "A-01", "Transferencia tangente en el perihelio con elipse dada por a (llegada no tangente)", "ORACULO",
     "tests de dominio (Simpson y vectores en float); sin caso oficial"),
    ("AT-11", "A-01", "Ida y vuelta canónica con diario: esperas, posiciones y ángulos de fase", "OFICIAL",
     "tests/test_aero_validacion_oficial_vt_transferencias.py"),
    ("AT-08", "A-01", "Segundo camino y fallo cerrado", "NA", "propiedad de arquitectura"),
    ("AT-09", "A-01", "Arquitectura y determinismo", "NA", "propiedad de arquitectura"),
    # ---------------------------------------------------------------- A-01 maniobras
    ("AM-01", "A-01", "Unidades nuevas de enunciado", "NA", "infraestructura del parser"),
    ("AM-02", "A-01", "Órbita circular: v, T, v_esc, radio por periodo", "OFICIAL", TDX),
    ("AM-03", "A-01", "Hohmann alrededor de la Tierra", "OFICIAL", TD),
    ("AM-04", "A-01", "Cambio de plano simple", "OFICIAL", "tests/test_aero_validacion_oficial_ucsd_maniobras.py"),
    ("AM-04b", "A-01", "Cambio de plano combinado de i y Ω en órbita circular (Δv), unidades canónicas", "OFICIAL",
     "tests/test_aero_validacion_oficial_asu_plano.py"),
    ("AM-05", "A-01", "Maniobra combinada (cosenos)", "PUBLICADA", BR),
    ("AM-06", "A-01", "Ángulo entre planos desde (i, Ω)", "OFICIAL", "tests/test_aero_validacion_oficial_asu_plano.py"),
    ("AM-07", "A-01", "Hohmann con cambio de plano combinado", "PUBLICADA", BR),
    ("AM-08", "A-01", "Un impulso tangente", "PUBLICADA", BR),
    ("AM-08b", "A-01", "Impulso tangencial en un ápside (órbita resultante)", "OFICIAL",
     "tests/test_aero_validacion_oficial_vt_impulso.py"),
    ("AM-09", "A-01", "Bielíptica", "PARCIAL", "tests/test_aero_validacion_bieliptica_publicada.py"),
    ("AM-10", "A-01", "Exceso hiperbólico desde el apagado", "OFICIAL", "tests/test_aero_validacion_oficial_vt_energia.py"),
    ("AM-11", "A-01", "Esfera de influencia", "OFICIAL", TDX),
    ("AM-12", "A-01", "Empuje e impulso específico", "PUBLICADA", BR),
    ("AM-13", "A-01", "Ecuación del cohete", "OFICIAL", "tests/test_aero_validacion_oficial_vt_cohete.py"),
    ("AM-14", "A-01", "Cohete por etapas (distintas)", "PUBLICADA", BR),
    ("AM-14b", "A-01", "Etapas idénticas", "OFICIAL", TDX),
    ("AM-16", "A-01", "Reparto óptimo del cambio de plano", "ORACULO", "tests de dominio"),
    ("AM-17", "A-01", "Presupuesto de Δv de lanzamiento", "ORACULO", "tests de dominio"),
    ("AM-18", "A-01", "Traza E0", "NA", "presentación"),
    ("AM-19", "A-01", "Interfaz «Transferencia»", "NA", "interfaz"),
    ("AM-20", "A-01", "Ejercicios propios", "NA", "contenido didáctico propio"),
    ("AM-15", "A-01", "Fallo cerrado, arquitectura", "NA", "propiedad de arquitectura"),
    ("AM-21", "A-01", "Estrategias de cambio de plano (exámenes)", "OFICIAL", TDX),
    ("AM-22", "A-01", "Fase coorbital", "OFICIAL", TDX),
    ("AM-23", "A-01", "Salida tangente con V∞", "OFICIAL", TDX),
    # ---------------------------------------------------------------- A-01 estado, Kepler, perturbaciones
    ("AS-01", "A-01", "Elipse por ápsides, perigeo o (a, e)", "PUBLICADA", OMS),
    ("AS-32", "A-01", "Ecuación de la energía: v en otro radio, altura máxima vertical", "OFICIAL",
     "tests/test_aero_validacion_oficial_vt_energia.py"),
    ("AS-02", "A-01", "Órbita desde el apagado", "OFICIAL", "tests/test_aero_validacion_oficial_vt_apagado.py"),
    ("AS-03", "A-01", "Fecha juliana, GMST y tiempo sidéreo local", "OFICIAL",
     "tests/test_aero_validacion_oficial_vt_sidereo.py"),
    ("AS-03b", "A-01", "Fecha de calendario de t0 + Δt", "OFICIAL", TD),
    ("AS-04", "A-01", "Orientación del lanzamiento (i, ω, Ω)", "PUBLICADA", BR),
    ("AS-05", "A-01", "Kepler en el tiempo (elipse)", "PUBLICADA", OMS),
    ("AS-06", "A-01", "Estado en una anomalía", "PUBLICADA", BR),
    ("AS-07", "A-01", "Hipérbola desde (r, v, φ), tiempo hiperbólico", "PUBLICADA", OMS),
    ("AS-08", "A-01", "Nodos de intersección", "PUBLICADA", BR),
    ("AS-08b", "A-01", "Argumento de latitud del nodo de intersección (punto del encendido)", "OFICIAL",
     "tests/test_aero_validacion_oficial_asu_plano.py"),
    ("AS-09", "A-01", "Tasas J2 seculares y lunisolares", "PUBLICADA", BR),
    ("AS-10", "A-01", "Arrastre por vuelta y vida", "PARCIAL", BR),
    ("AS-11", "A-01", "Elementos desde (r, v)", "PUBLICADA", OMS),
    ("AS-11b", "A-01", "Elementos desde (r, v), elipse ecuatorial (ϖ; Ω y ω indefinidos)", "OFICIAL",
     "tests/test_aero_validacion_oficial_vt_elementos.py"),
    ("AS-11c", "A-01", "Elementos desde (r, v), circular (u, l)", "ORACULO", "tests de dominio"),
    ("AS-12", "A-01", "Lambert", "PUBLICADA", BR),
    ("AS-13", "A-01", "Salida/aproximación hiperbólica, sobrevuelo", "PUBLICADA", BR),
    ("AS-13b", "A-01", "Misión por cónicas empalmadas en canónicas (salida, captura, sobrevuelo)", "OFICIAL",
     "tests/test_aero_validacion_oficial_vt_mision.py"),
    ("AS-14", "A-01", "Tobera", "PARCIAL", BR),
    ("AS-15", "A-01", "Cámara de combustión", "PARCIAL", BR),
    ("AS-16", "A-01", "Sólidos y densidad de mezcla", "PARCIAL", BR),
    ("AS-17", "A-01", "Atmósfera 1976 hasta 86 km", "ORACULO", "tests de dominio"),
    ("AS-17b", "A-01", "Atmósfera 1976 de 86 a 1000 km", "OFICIAL", US),
    ("AS-18", "A-01", "Barrowman", "PUBLICADA", BR),
    ("AS-20", "A-01", "Elementos → (r, v)", "PUBLICADA", OMS),
    ("AS-21", "A-01", "Propagación de (r, v)", "PUBLICADA", OMS),
    ("AS-21b", "A-01", "Estado tras Δν con f y g desde (r0, v0) y tiempo de vuelo (caso oficial hiperbólico)",
     "OFICIAL", "tests/test_aero_validacion_oficial_vt_kepler.py"),
    ("AS-22", "A-01", "Inclinación sol-síncrona", "OFICIAL", "tests/test_aero_validacion_oficial_vt_j2.py"),
    ("AS-22b", "A-01", "Repetición sol-síncrona y repetición con J2", "OFICIAL", TDX),
    ("AS-23", "A-01", "Diseño Molniya (a, e, ápsides desde T y perigeo)", "ORACULO", "tests de dominio; la fuente VT cap. 14 da e, i, T sin solución"),
    ("AS-23c", "A-01", "Inclinación crítica", "OFICIAL", "tests/test_aero_validacion_oficial_vt_j2.py"),
    ("AS-24", "A-01", "E0 de los motores de estado", "NA", "presentación"),
    ("AS-25", "A-01", "Pérdidas de lanzamiento calculadas (giro gravitatorio)", "ORACULO", "tests de dominio"),
    ("AS-25g", "A-01", "Guiado de tangente lineal y re-guiado (25b-25f)", "ORACULO", "tests de dominio"),
    ("AS-19", "A-01", "Fallo cerrado, regresión copy_abs", "NA", "propiedad de arquitectura"),
    ("AS-26", "A-01", "Kepler hiperbólico en el tiempo", "PUBLICADA", OMS),
    ("AS-27", "A-01", "Cónica desde (r, v, ν) y χ", "PUBLICADA", OMS),
    ("AS-28", "A-01", "Sombra con la línea de ápsides al Sol", "PUBLICADA", OMS),
    ("AS-29", "A-01", "Trayectoria parabólica (Barker)", "OFICIAL",
     "tests/test_aero_validacion_oficial_vt_parabola.py"),
    ("AS-30", "A-01", "J2 y J2,2 (aceleraciones y equilibrios)", "OFICIAL", TDX),
    ("AS-31", "A-01", "Tercer cuerpo y armónico radial Jn,m", "OFICIAL", TDX),
    # ---------------------------------------------------------------- A-02 tierra y visibilidad
    ("TV-01", "A-02", "Posición aparente del Sol", "PARCIAL", "Meeus 25.a por fuente secundaria; α xfail"),
    ("TV-02", "A-02", "Estación en el elipsoide e inversa", "ORACULO", "tests de dominio"),
    ("TV-03", "A-02", "Huella (subpunto)", "ORACULO", "tests de dominio"),
    ("TV-04", "A-02", "Ángulos de observación y ρ̇ (órbita general)", "ORACULO", "tests de dominio"),
    ("TV-04b", "A-02", "El/Az/distancia y Doppler a un GEO (NPTEL)", "OFICIAL", NPG),
    ("TV-05", "A-02", "Doppler (órbita general)", "ORACULO", "tests de dominio"),
    ("TV-06", "A-02", "Ventanas de visibilidad", "ORACULO", "tests de dominio"),
    ("TV-07", "A-02", "Cobertura", "ORACULO", "tests de dominio"),
    ("TV-08", "A-02", "Eclipse cilíndrico: fracción", "OFICIAL", TDX),
    ("TV-11", "A-02", "Sombra cónica", "ORACULO", "tests de dominio"),
    ("TV-09", "A-02", "E0", "NA", "presentación"),
    ("TV-12", "A-02", "Nutación IAU 1980 y oblicuidad", "PUBLICADA", "Meeus 22.a por fuente secundaria"),
    ("TV-13", "A-02", "Precesión IAU 1976", "ORACULO", "tests de dominio"),
    ("TV-14", "A-02", "Refracción atmosférica", "ORACULO", "tests de dominio"),
    ("TV-15", "A-02", "Ventanas con J2 secular", "ORACULO", "tests de dominio"),
    ("TV-16", "A-02", "Ángulos desde el sidéreo local", "OFICIAL", "tests/test_aero_validacion_oficial_vt_angulos.py"),
    ("TV-17", "A-02", "Ángulos aparentes (J2000 → fecha, GAST)", "ORACULO", "tests de dominio"),
    ("TV-18", "A-02", "Vista de la huella", "NA", "interfaz"),
    ("TV-19", "A-02", "Eclipse máximo con datos de enunciado", "PARCIAL", TDX),
    ("TV-20", "A-02", "Propagación numérica J2 y ventanas", "ORACULO", "tests de dominio"),
    ("TV-21", "A-02", "Lugar aparente de una estrella", "PUBLICADA", "Meeus por fuente secundaria"),
    ("TV-22", "A-02", "Cobertura frente a ejemplo publicado", "PARCIAL", "patente US 10,951,305"),
    ("TV-10", "A-02", "Fallo cerrado y arquitectura", "NA", "propiedad de arquitectura"),
    ("TV-23", "A-02", "Geometría GEO/traza NPTEL S1 (9 ejercicios)", "OFICIAL", NPG),
    ("TV-24", "A-02", "GCRS → ITRS IAU 1976/1980/1982/1994 (TT, UT1, NPB, GAST, polo)", "OFICIAL",
     "tests/test_aero_validacion_oficial_sofa.py"),
    # ---------------------------------------------------------------- A-03 propagación (UIT)
    ("UP-01", "A-03", "Lluvia P.838-3 + P.618 §2.2.1.1", "OFICIAL", "tests/test_aero_propagacion_lluvia.py"),
    ("UP-02", "A-03", "Gases P.676 Anexo 1/2 (específica, oblicuo, estadístico, Weibull, capas)", "OFICIAL",
     "tests/test_aero_propagacion_gases.py"),
    ("UP-03", "A-03", "Nubes P.840 (y mapas)", "OFICIAL", "tests/test_aero_propagacion_nubes.py"),
    ("UP-04", "A-03", "Centelleo §2.4.1 y profundo §2.4.2", "OFICIAL", "tests/test_aero_propagacion_centelleo.py"),
    ("UP-05", "A-03", "Atenuación total §2.5 desde lat/lon", "OFICIAL", "tests/test_aero_propagacion_total_desde_lat_lon.py"),
    ("UP-06", "A-03", "XPD por lluvia §4.1", "OFICIAL", "tests/test_aero_propagacion_xpd.py"),
    ("UP-07", "A-03", "Diversidad de emplazamiento §2.2.4", "OFICIAL", "tests/test_aero_propagacion_diversidad.py"),
    ("UP-08", "A-03", "Mapas P.837, P.1510, P.839, P.1511, P.836, P.453, P.2145 (casos de la hoja)", "OFICIAL",
     "tests/test_aero_propagacion_lluvia_mapas.py"),
    ("UP-09", "A-03", "Escalado de lluvia en frecuencia §2.2.1.3.1", "OFICIAL",
     "tests/test_aero_propagacion_escalado_frecuencia.py"),
    ("UP-10", "A-03", "P.618 §8 no GSO (un satélite)", "OFICIAL", "tests/test_aero_propagacion_non_gso.py"),
    ("UP-11", "A-03", "Envolvente S.580", "ORACULO", "texto contrastado, sin caso numérico"),
    ("UP-12", "A-03", "P.2145: 8 meses sin caso en la hoja", "ORACULO", "comprobaciones internas"),
    ("UP-13", "A-03", "Diversidad de trayecto entre satélites no GSO", "ORACULO", "identidades"),
    ("UP-14", "A-03", "P.1511 ecs. (3)-(4) elipsoide ↔ geoide", "ORACULO", "ida y vuelta"),
    ("UP-15", "A-03", "Gases: ángulo negativo §2.2.2 y reciprocidad §2.2.3", "ORACULO", "Snell, integral"),
    ("UP-16", "A-03", "Atmósferas estacionales P.835", "ORACULO", "itur 0.4.0, float"),
    ("UP-17", "A-03", "Exceso de camino (ec. 23)", "ORACULO", "sin caso"),
    ("UP-18", "A-03", "Vapor método 2 (V medido)", "ORACULO", "sin caso propio"),
    ("UP-19", "A-03", "XPD escalado §4.3", "ORACULO", "sin caso"),
    ("UP-20", "A-03", "XPD estadística conjunta §4.2", "ORACULO", "NormalDist, Monte Carlo; sin caso oficial"),
    ("UP-21", "A-03", "Nwet desde t y H (P.453)", "ORACULO", "Buck 1981 e identidades; sin caso oficial"),
    ("UP-22", "A-03", "Centelleo poco profundo §2.4.3", "OFICIAL",
     "tests/test_aero_propagacion_centelleo_emplazamiento.py"),
    ("UP-26", "A-03", "P.834 §4 ángulo aparente (ecs. 9-14)", "OFICIAL",
     "tests/test_aero_propagacion_centelleo_emplazamiento.py"),
    ("UP-23", "A-03", "Lluvia §2.2.1.3.2 (ecs. 24-26)", "ORACULO", "identidades y límites"),
    ("UP-24", "A-03", "Diagrama de referencia S.465-6 (φ ≥ φmin, Notas 4-5)", "ORACULO",
     "tests/test_aero_antena_s465.py; sin caso oficial"),
    ("UP-27", "A-03", "Lóbulo principal (RR Ap. 8)", "HUECO", "no implementado"),
    ("UP-25", "A-03", "P.1511 §3 ángulos de visión", "PARCIAL", "radio GSO adoptado tras ajustar"),
]
