# SPDX-License-Identifier: MIT
"""Esquemas: que se dibujen con los números del resultado y que la geometría diga lo mismo que el cálculo."""

import copy
import math
import re
import xml.etree.ElementTree as ET

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.esquemas import ESQUEMAS, esquema
from academic_core.domain.circuits.physics.esquemas_calculo import grafo, mapa
from academic_core.domain.circuits.physics.esquemas_dependencias import dependencias
from academic_core.domain.circuits.physics.esquemas_lienzo import ALTO, ANCHO
from academic_core.domain.circuits.physics.esquemas_variacion import puntos, variacion
from academic_core.domain.circuits.physics.muestras import MUESTRAS

SVG = "{http://www.w3.org/2000/svg}"


def _resultado(op, **cambios):
    entrada = copy.deepcopy(MUESTRAS[op])
    entrada.update(cambios)
    return calcular({"operacion": op, "entrada": entrada})


def _dibujo(op, **cambios):
    r = _resultado(op, **cambios)
    s = esquema(r)
    assert s is not None
    return r, s, ET.fromstring(s.svg)


def _lineas(raiz, nombre):
    return [tuple(float(e.get(k)) for k in ("x1", "y1", "x2", "y2"))
            for e in raiz.iter(SVG + "line") if e.get("data-nombre") == nombre]


@pytest.mark.parametrize("op", sorted(ESQUEMAS))
def test_cada_esquema_es_svg_valido_y_cabe_en_el_lienzo(op):
    _, s, raiz = _dibujo(op)
    assert s.titulo and len(s.descripcion) > 20
    assert not re.search(r"(?<![^\W\d_])(nan|inf)(?![^\W\d_])", s.svg)  # palabra suelta: no «ganancia»
    for e in raiz.iter():
        for clave, tope in (("x", ANCHO), ("x1", ANCHO), ("x2", ANCHO), ("cx", ANCHO),
                            ("y", ALTO), ("y1", ALTO), ("y2", ALTO), ("cy", ALTO)):
            if e.get(clave) is not None:
                assert -1 <= float(e.get(clave)) <= tope + 1, (op, e.tag, clave, e.get(clave))


def test_el_angulo_refractado_dibujado_es_el_calculado():
    r, _, raiz = _dibujo("calculadora_snell_reflexio_total")
    x1, y1, x2, y2 = _lineas(raiz, "refractado")[0]
    assert math.degrees(math.atan2(x2 - x1, y2 - y1)) == pytest.approx(r.valores["angulo_refraccion_deg"], abs=0.05)


def test_con_reflexion_total_no_hay_rayo_refractado():
    _, s, raiz = _dibujo("calculadora_snell_reflexio_total", angulo_incidencia_deg=60.0)
    assert not _lineas(raiz, "refractado") and "total" in s.descripcion


@pytest.mark.parametrize("f, s_obj", [(0.2, -0.3), (0.2, -0.1), (-0.2, -0.3)])
def test_los_dos_rayos_de_la_lente_se_cortan_en_la_imagen(f, s_obj):
    _, _, raiz = _dibujo("calculadora_lents_primes_i_dioptres", distancia_focal_f_m=f, posicion_objeto_s_m=s_obj)
    punta = _lineas(raiz, "imagen")[0][2:]
    for i in (0, 1):
        real = not _lineas(raiz, f"prolongado{i}")
        x1, y1, x2, y2 = _lineas(raiz, f"saliente{i}" if real else f"prolongado{i}")[0]
        # distancia de la punta de la imagen a la recta del rayo, en píxeles
        d = abs((x2 - x1) * (y1 - punta[1]) - (x1 - punta[0]) * (y2 - y1)) / math.hypot(x2 - x1, y2 - y1)
        assert d < 0.6


@pytest.mark.parametrize("op", ["cuna_sin_rozamiento", "rodadura_plano_inclinado",
                                "calculadora_dinamica_newton_general"])
def test_en_el_plano_la_normal_es_perpendicular_y_el_peso_vertical(op):
    r, _, raiz = _dibujo(op)
    theta = math.radians(r.entrada.get("alpha_grados", r.entrada.get("theta_grados", r.entrada.get("angulo_plano_deg"))))
    x1, y1, x2, y2 = _lineas(raiz, "N")[0]
    assert (x2 - x1) * math.cos(theta) - (y2 - y1) * math.sin(theta) == pytest.approx(0.0, abs=0.05) and y2 < y1
    x1, y1, x2, y2 = _lineas(raiz, "P")[0]
    assert x2 == pytest.approx(x1) and y2 > y1


def test_el_rozamiento_va_contra_el_movimiento_y_cambia_con_la_fuerza():
    def sube(**cambios):
        _, _, raiz = _dibujo("calculadora_dinamica_newton_general", **cambios)
        x1, _, x2, _ = _lineas(raiz, "Fr")[0]
        return x2 > x1  # hacia la derecha es plano arriba

    assert sube() is True
    assert sube(fuerza_externa_paralela_N=200.0) is False


def test_las_flechas_de_un_choque_siguen_el_signo_de_la_velocidad():
    r, _, raiz = _dibujo("calculadora_sistemes_particules_colisions_general")
    for nombre, v in (("v1_Antes", r.entrada["v1_inicial_m_s"]), ("v1_Después", r.valores["v1_final_m_s"])):
        x1, _, x2, _ = _lineas(raiz, nombre)[0]
        assert (x2 - x1) * v > 0


def test_una_operacion_sin_esquema_o_un_modo_que_no_lo_admite_no_dibuja():
    assert esquema(_resultado("propagacion_errores")) is None
    assert esquema(_resultado("calculadora_schrodinger_pou_i_tunel", nivel_n=40)) is None


def test_la_pestana_dibuja_y_exporta(qtbot, tmp_path):
    from academic_core.ui.physics_lab import PhysicsLabPanel

    panel = PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel._mostrar_resultado(_resultado("ciclo_otto"))
    pestana = panel.panel_esquema
    assert pestana.actual is not None and "Otto" in pestana.actual.titulo
    for formato, firma in (("svg", b"<svg"), ("pdf", b"%PDF"), ("png", b"\x89PNG")):
        ruta = tmp_path / f"e.{formato}"
        assert pestana.exportar(str(ruta), formato)
        assert ruta.read_bytes().startswith(firma)
    pestana.selector.setCurrentIndex(1)
    assert pestana.actual.titulo == "Cómo se calcula"
    panel._mostrar_resultado(_resultado("propagacion_errores"))
    assert [n for n, _ in pestana.vistas] == ["Mapa del cálculo", "Cómo varía"]
    pestana.selector.setCurrentIndex(1)
    assert pestana.actual.titulo.startswith("Cómo varía")
    pestana.mostrar(None)
    assert pestana.actual is None and not pestana.exportar(str(tmp_path / "no.svg"), "svg")


def test_las_flechas_del_mapa_son_los_nombres_de_las_formulas():
    nodos, aristas, _ = grafo(_resultado("ciclo_carnot"))
    entran = {b: {nodos[a][1] for a, x in aristas if x == b} for _, b in aristas}
    assert entran["eta_carnot"] == {"TC", "TH"}
    assert [rotulo for col, rotulo, _ in nodos.values() if col == 0].count("TH") == 1


@pytest.mark.parametrize("parte", range(8))  # en trozos, para repartirlo entre procesos
def test_hay_mapa_para_todas_las_operaciones(parte):
    for op in sorted(MUESTRAS)[parte::8]:
        dibujo = mapa(_resultado(op))
        assert dibujo is not None, op
        ET.fromstring(dibujo.svg)


def test_un_rotulo_no_se_monta_sobre_otro_con_datos_de_ejemplo():
    for op in ESQUEMAS:
        cajas = []
        for e in ET.fromstring(esquema(_resultado(op)).svg).iter(SVG + "text"):
            if e.text in ("+", "−"):
                continue
            tam, x, y = float(e.get("font-size")), float(e.get("x")), float(e.get("y"))
            ancho = 0.54 * tam * len(e.text)
            x -= {"end": ancho, "middle": ancho / 2, "start": 0}[e.get("text-anchor")]
            for otra in cajas:
                assert min(x + ancho, otra[2]) - max(x, otra[0]) <= 3 or min(y, otra[3]) - max(y - tam, otra[1]) <= 3, (op, e.text)
            cajas.append((x, y - tam, x + ancho, y))


def _flecha(op, nombre, **cambios):
    """(dx, dy) en pantalla de la línea con ese nombre."""
    entrada = copy.deepcopy(MUESTRAS[op]) | cambios
    svg = esquema(calcular({"operacion": op, "entrada": entrada})).svg
    linea = next(e for e in ET.fromstring(svg).iter(SVG + "line") if e.get("data-nombre") == nombre)
    return float(linea.get("x2")) - float(linea.get("x1")), float(linea.get("y2")) - float(linea.get("y1"))


def test_en_el_selector_la_fuerza_electrica_se_opone_a_la_magnetica():
    # B sale del papel y la partícula va a la derecha: v×B baja, luego E debe subir
    assert _flecha("selector_velocitats_wien", "salida")[0] > 0
    assert _flecha("selector_velocitats_wien", "E")[1] < 0


def test_hohmann_acelera_al_subir_y_frena_al_bajar():
    dentro, fuera = 6.8e6, 4.2164e7
    subir = _flecha("calculadora_maniobres_hohmann", "impulso Δv1", r_inicial_m=dentro, r_final_m=fuera)
    bajar = _flecha("calculadora_maniobres_hohmann", "impulso Δv1", r_inicial_m=fuera, r_final_m=dentro)
    assert subir[1] < 0 < bajar[1]


def test_el_liquido_ligero_flota_en_la_rama_donde_el_denso_esta_mas_bajo():
    svg = esquema(_resultado("vasos_comunicantes_estratificados")).svg
    cajas = {e.get("data-nombre"): {k: float(e.get(k)) for k in ("x", "y", "height")}
             for e in ET.fromstring(svg).iter(SVG + "rect") if e.get("data-nombre")}
    bajo = max(("denso 1", "denso 2"), key=lambda n: cajas[n]["y"])
    assert cajas["ligero"]["x"] == cajas[bajo]["x"]
    assert cajas["ligero"]["y"] + cajas["ligero"]["height"] == pytest.approx(cajas[bajo]["y"], abs=0.1)


def test_las_dependencias_por_perturbacion_dicen_que_dato_mueve_cada_resultado():
    # oráculo: el rendimiento de Carnot solo depende de las temperaturas; el trabajo, además, del gas
    deps = dependencias("ciclo_carnot", copy.deepcopy(MUESTRAS["ciclo_carnot"]))
    assert deps["rendimiento_carnot"] == {"T_H", "T_C"}
    assert deps["trabajo_util_J"] >= {"T_H", "T_C", "n", "razon_expansion"}


def test_la_curva_pasa_por_el_punto_calculado_y_coincide_con_el_motor():
    r = _resultado("ciclo_carnot")
    serie = dict(puntos(r, "T_H", "rendimiento_carnot"))
    assert serie[r.entrada["T_H"]] == pytest.approx(r.valores["rendimiento_carnot"])
    for x, y in serie.items():  # oráculo independiente: 1 − TC/TH
        if y is not None:
            assert y == pytest.approx(1 - r.entrada["T_C"] / x, rel=1e-9)
    assert any(y is None for y in serie.values())  # TH <= TC: el motor lo rechaza y la curva se corta
    assert variacion(r, "T_H", "rendimiento_carnot") is not None


def test_la_barrera_de_la_union_pn_crece_con_la_tension_inversa():
    def salto(v):
        _, _, raiz = _dibujo("union_pn_canonica", V_aplicada_V=v)
        curva = next(e for e in raiz.iter() if e.get("data-nombre") == "banda de conducción")
        ys = [float(n) for n in re.findall(r"[ML] *[-\d.]+[ ,]([-\d.]+)", curva.get("d") or "")]
        ys = ys or [float(p.split(",")[1]) for p in curva.get("points").split()]
        return (max(ys) - min(ys)) / (max(ys) if max(ys) else 1)

    assert salto(2.0) > salto(0.0) > 0


@pytest.mark.parametrize("h, sentido", [(0.02, 1), (0.0, -1)])
def test_en_el_billar_el_rozamiento_sigue_el_signo_del_motor(h, sentido):
    assert _flecha("rodadura_billar", "rozamiento", h=h)[0] * sentido > 0


def test_no_se_dibuja_un_caso_que_el_dibujo_no_representa():
    assert esquema(_resultado("rodadura_billar")).svg.count("sin rozamiento") == 1
    lupa = calcular({"operacion": "instrumentos_opticos_aumentos",
                     "entrada": {"modo": "lupa", "focal_m": 0.05, "distancia_observacion_m": 0.25}})
    assert esquema(lupa) is None


# ---------------------------------------------------------------- sentido y signo


def _puntos(raiz, nombre):
    for e in raiz.iter(SVG + "polyline"):
        if e.get("data-nombre") == nombre:
            return [tuple(map(float, p.split(","))) for p in e.get("points").split()]
    raise AssertionError(nombre)


def test_el_selector_desvia_segun_la_velocidad_y_el_signo_de_la_carga():
    def final(v, q):
        _, _, raiz = _dibujo("selector_velocitats_wien", v_particula=v, q=q)
        return _puntos(raiz, "trayectoria")[-1][1] - 215.0  # +: hacia abajo

    q = 1.602176634e-19
    assert final(9e5, q) > 1 and final(9e5, -q) < -1  # rápida: manda qvB, hacia abajo si q > 0
    assert final(4e5, q) < -1 and final(4e5, -q) > 1
    _, _, raiz = _dibujo("selector_velocitats_wien")
    assert abs(_puntos(raiz, "trayectoria")[-1][1] - 215.0) < 1e-6  # a v = E/B pasa recta


def test_la_onda_plana_se_dibuja_en_la_direccion_del_problema():
    def punta(direccion):
        _, _, raiz = _dibujo("ona_plana_1d_harmonico_medi", direccion=direccion, dir_H=[0.0, 1.0, 0.0]
                             if direccion[1] != "y" else [1.0, 0.0, 0.0])
        x1, y1, x2, y2 = _lineas(raiz, "k")[0]
        return x2 - x1, y2 - y1

    for eje in "xyz":
        mas, menos = punta("+" + eje), punta("-" + eje)
        assert mas == pytest.approx((-menos[0], -menos[1]))
    assert punta("+z")[1] < 0 and punta("+y")[0] > 0


def test_la_fuerza_sobre_la_espira_cambia_de_sentido_con_la_corriente():
    def sentido(I2):
        _, _, raiz = _dibujo("fil_indefinit_espira_rectangular_forca_i_fem", I2=I2)
        x1, _, x2, _ = _lineas(raiz, "fuerza")[0]
        return x2 - x1

    assert sentido(2.0) < 0 < sentido(-2.0)  # corrientes paralelas se atraen (el hilo está a la izquierda)


def test_el_campo_del_dipolo_en_el_eje_y_en_el_ecuador():
    def vertical(punto):
        _, _, raiz = _dibujo("dipol_electric_eixos", punto=punto)
        _, y1, _, y2 = _lineas(raiz, "E")[0]
        return y2 - y1

    assert vertical([0.0, 0.0, 0.5]) < 0 < vertical([0.3, 0.0, 0.0])  # paralelo a p en el eje, opuesto fuera


def test_los_niveles_que_calcula_el_dibujo_son_los_del_motor():
    """El dibujo rellena los niveles vecinos: cada uno se contrasta pidiéndoselo al motor."""
    casos = [("niveles_atomicos_hidrogenoides", "n = {}", lambda n: {"n1": n, "n2": n + 1}, "E_n1_eV", range(1, 5)),
             ("oscilador_cuantico_armonico", "n = {}", lambda n: {"n": n}, "energia_nivel_J", range(5)),
             ("rotor_rigido_energetico", "l = {} ", lambda l: {"l": l}, "energia_J", range(4))]
    for op, rotulo, cambios, clave, niveles in casos:
        _, _, raiz = _dibujo(op)
        textos = [t.text for t in raiz.iter(SVG + "text")]
        for n in niveles:
            i = next(i for i, t in enumerate(textos) if (t + " ").startswith(rotulo.format(n)))
            escrito = float(textos[i + 1].split()[0].replace(",", "."))
            assert escrito == pytest.approx(_resultado(op, **cambios(n)).valores[clave], rel=1e-3, abs=1e-30)


def test_el_mapa_no_imprime_codigo_y_se_puede_seguir_un_resultado():
    from academic_core.domain.circuits.physics.esquemas_calculo import destinos, foco_inicial

    for op in ("presupuesto_tolerancias_correlacionado", "estadistica_experimental", "calculadora_snell_reflexio_total"):
        assert not re.search(r"\.get\(|\['|sum\(|radians\(| for ", mapa(_resultado(op)).svg), op
    r = _resultado("decaimiento_cascada_tres_cuerpos")
    g = grafo(r)
    foco = foco_inicial(g)
    cajas = lambda s: len(list(ET.fromstring(s.svg).iter(SVG + "rect")))  # noqa: E731
    assert foco in dict(destinos(g)) and cajas(mapa(r, foco, g)) < cajas(mapa(r, None, g)) / 2


def test_explorar_recalcula_con_el_motor_y_dice_lo_que_cambia():
    from academic_core.domain.circuits.physics import esquemas_exploracion as X

    r = _resultado("ciclo_carnot")
    assert X.valor_en(600.0, X.CENTRO) == 600.0 and X.valor_en(600.0, X.PASOS) == pytest.approx(1800.0)
    assert X.valor_en(2, 0) == 0 and X.valor_en(0.0, X.PASOS) == 1.0
    nuevo, motivo = X.explorar(r, "T_H", 150)  # T_H = 1200 K con T_C = 300 K
    assert not motivo and nuevo.valores["rendimiento_carnot"] == pytest.approx(1 - 300 / 1200)
    assert "era 0,5" in " ".join(X.lectura(r, nuevo))
    assert X.explorar(r, "T_H", 0)[0] is None  # 120 K: foco caliente más frío que el frío


def test_mover_el_control_redibuja_y_volver_restaura(qtbot):
    from academic_core.ui.physics_esquema import PanelEsquema

    panel = PanelEsquema()
    qtbot.addWidget(panel)
    panel.mostrar(_resultado("selector_velocitats_wien"))
    panel.combo_mover.setCurrentIndex(panel.combo_mover.findData("v_particula"))
    original = panel.actual.svg
    panel.deslizador.setValue(180)
    assert panel.actual.svg != original and "se desvía" in panel.actual.descripcion and panel.valor.text()
    panel._reiniciar()
    assert panel.actual.svg == original
    panel.animar.setChecked(True)
    panel._paso()
    assert panel.reloj.isActive() and panel.deslizador.value() != 100
    panel.mostrar(_resultado("ciclo_carnot"))  # al cambiar de problema la animación se para
    assert not panel.reloj.isActive() and not panel.animar.isChecked()


def test_una_letra_final_no_es_unidad_si_el_nombre_dice_que_es_un_cociente():
    from academic_core.domain.circuits.physics.unidades_declaradas import sin_unidad, unidad_por_nombre

    assert unidad_por_nombre("transmitancia_T") == unidad_por_nombre("fraccion_rozamiento_Fr_sobre_F") == "1"
    assert unidad_por_nombre("campo_magnetico_T") == "T"  # aquí sí son teslas
    assert sin_unidad("velocitat_selector_m_s", "m/s") == "velocitat_selector"
    assert sin_unidad("transmitancia_T", "1") == "transmitancia_T"
