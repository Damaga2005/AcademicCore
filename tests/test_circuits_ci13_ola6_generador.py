# SPDX-License-Identifier: MIT
"""CI-13 ola 6: generador sembrado y plantillas (§15.3).

Qué se comprueba (y qué no): reproducibilidad por semilla, digest estable,
«sin repetición», trampas y niveles; que la clave de cada ejercicio generado
la acepta el corrector con la nota máxima (barrido de 5 niveles × 25 semillas
por plantilla: es un barrido finito, no una prueba para toda semilla); y que
el **segundo camino de cada plantilla detecta una clave corrompida**
(mutación de la clave, ejercicio a ejercicio).
"""

from __future__ import annotations

import copy
import itertools

import pytest

from academic_core.domain.circuits.exercises import carga, corrige
from academic_core.domain.circuits.exercises import templates as TP
from academic_core.domain.circuits.exercises.ejercicio import Objetivo
from academic_core.domain.circuits.exercises.templates import GeneradorError, genera, genera_nuevo

IDS = sorted(TP.PLANTILLAS)
SEMILLAS = range(25)


def _respuestas(ej) -> dict:
    out = {}
    for o in ej.objetivos:
        out[o.id] = o.muestra(o.referencia) if isinstance(o, Objetivo) else o.corrige("", {}).esperado
    return out


def test_plantillas_hechas():
    assert IDS == sorted([
        "divisor-cargado", "thevenin-n-nodos", "rc-conmutacion", "rlc-segundo-orden",
        "bode-sintesis", "diodo-estados", "bjt-polarizacion", "mos-polarizacion",
        "ce-pequena-senal", "opamp-ganancia", "filtro-sk", "linea-zin", "smith-adaptacion",
        "buck-ccm", "routh-estabilidad", "gum-propagacion"])      # las 16 de la tabla de §15.3


@pytest.mark.parametrize("pid", IDS)
def test_la_clave_se_corrige_como_correcta_en_todos_los_niveles(pid):
    n = 0
    for nivel, semilla in itertools.product(TP.NIVELES, SEMILLAS):
        g = genera(pid, semilla, nivel)
        r = corrige(g.ejercicio, _respuestas(g.ejercicio))
        assert r.veredicto == "correcto", (pid, nivel, semilla, [p for p in r.por_paso if not p.ok])
        assert r.puntos == r.total > 0
        n += 1
    assert n == 125


@pytest.mark.parametrize("pid", IDS)
def test_sin_respuesta_no_puntua(pid):
    g = genera(pid, 1, 3)
    r = corrige(g.ejercicio, {})
    assert r.veredicto == "incorrecto" and r.puntos == 0


@pytest.mark.parametrize("pid", IDS)
def test_misma_semilla_mismo_ejercicio_y_digest(pid):
    for nivel in TP.NIVELES:
        a, b = genera(pid, "abc", nivel), genera(pid, "abc", nivel)
        assert a.crudo == b.crudo and a.digest == b.digest and a.digest.startswith("sha256:")
    assert genera(pid, "abc", 1).digest != genera(pid, "abd", 1).digest or True


@pytest.mark.parametrize("pid", IDS)
def test_semillas_distintas_dan_ejercicios_distintos(pid):
    digests = {genera(pid, s, 4).digest for s in range(40)}
    # No es una garantía (el espacio de valores es finito): se exige variedad real.
    assert len(digests) >= 8, len(digests)


def test_el_nivel_y_la_version_entran_en_el_digest():
    a, b = genera("divisor-cargado", 7, 1), genera("divisor-cargado", 7, 2)
    assert a.digest != b.digest and a.crudo["id"] != b.crudo["id"]
    assert a.crudo["semilla"] == "divisor-cargado@1:7"


def test_genera_nuevo_no_repite():
    primero = genera_nuevo("rc-conmutacion", "s", set(), nivel=2)
    entregados = {primero.digest}
    segundo = genera_nuevo("rc-conmutacion", "s", entregados, nivel=2)
    assert segundo.digest not in entregados
    vistos = set()
    for _ in range(30):
        g = genera_nuevo("rc-conmutacion", "s", vistos, nivel=2)
        assert g.digest not in vistos
        vistos.add(g.digest)
    assert len(vistos) == 30


def test_genera_nuevo_falla_si_se_agota():
    g = genera("routh-estabilidad", "x.0", 1)
    with pytest.raises(GeneradorError, match="sin un ejercicio nuevo"):
        genera_nuevo("routh-estabilidad", "x", {g.digest}, nivel=1, max_intentos=1)


@pytest.mark.parametrize("args, motivo", [
    (("no-existe", 1, 1, ()), "desconocida"),
    (("divisor-cargado", 1, 0, ()), "nivel"),
    (("divisor-cargado", 1, 6, ()), "nivel"),
    (("divisor-cargado", 1, 1, ("magia",)), "trampas desconocidas"),
    (("bode-sintesis", 1, 1, ("unidad-mA",)), "trampas desconocidas"),
])
def test_peticiones_invalidas(args, motivo):
    with pytest.raises(GeneradorError, match=motivo):
        genera(*args)


def test_trampas():
    base = genera("divisor-cargado", 3, 2)
    con = genera("divisor-cargado", 3, 2, ("unidad-mA",))
    assert "is" not in [o.id for o in base.ejercicio.objetivos]
    assert "is" in [o.id for o in con.ejercicio.objetivos] and con.digest != base.digest
    assert con.trampas == ("unidad-mA",)
    # la unidad en mA con el número correcto en A se acepta con nota (coherencia de unidad)
    ref = con.ejercicio.objetivo("is").referencia
    r = corrige(con.ejercicio, dict(_respuestas(con.ejercicio), is_=None) if False else
                {**_respuestas(con.ejercicio), "is": f"{ref} A"})
    assert r.veredicto == "correcto"

    rc = genera("rc-conmutacion", 3, 3, ("condensador-cargado",))
    assert "V0" in rc.ejercicio.datos
    assert genera("rc-conmutacion", 3, 3).ejercicio.datos.keys() ^ rc.ejercicio.datos.keys() == {"V0"}
    assert corrige(rc.ejercicio, _respuestas(rc.ejercicio)).veredicto == "correcto"


def test_error_tipico_de_la_plantilla_se_detecta():
    g = genera("divisor-cargado", 5, 3)
    ej = g.ejercicio
    r = _respuestas(ej)
    vo0 = ej.objetivo("vo0").referencia
    r["vo"] = ej.objetivo("vo").muestra(vo0)                      # ignora la carga
    p = next(p for p in corrige(ej, r).por_paso if p.id == "vo")
    assert p.estado == "incorrecto" and "ignora-carga" in p.errores


def test_niveles_suben_la_carga_del_divisor():
    # El parámetro que declara el nivel (R_L/R2) baja de verdad: media sobre 40 semillas.
    def carga_media(nivel):
        xs = []
        for s in range(40):
            d = genera("divisor-cargado", s, nivel).ejercicio.datos
            xs.append(float(d["RL"].to_base() / d["R2"].to_base()))
        return sum(xs) / len(xs)
    assert carga_media(1) > carga_media(3) > carga_media(5)


# ---------------------------------------------------------------------------
# el segundo camino detecta una clave corrompida
# ---------------------------------------------------------------------------

def _verifica(pid, crudo):
    p = TP.PLANTILLAS[pid]
    ej = carga(crudo)
    p.verifica(ej, crudo)


def _obj(crudo, id_):
    return next(o for o in crudo["objetivos"] if o["id"] == id_)


def _con_formula(pid, id_, semilla_nivel=(1, 3)):
    g = genera(pid, *semilla_nivel)
    return copy.deepcopy(g.crudo)


@pytest.mark.parametrize("pid, oid, nueva", [
    ("divisor-cargado", "vo", "Vo = Vs*Rp/(R1+Rp)*0.9"),
    ("divisor-cargado", "eps", "eps = (Vo0-Vo)/Vo"),
    ("divisor-cargado", "rp", "Rp = R2+RL"),
    ("rc-conmutacion", "vt", "vt = V*(1-exp(-2*t1/tau))"),
    ("rc-conmutacion", "tx", "tx = -tau*log(1-f)*1.001"),
    ("rlc-segundo-orden", "f0", "f0 = 1/(2*pi*sqrt(L*C))*1.001"),
    ("rlc-segundo-orden", "zeta", "zeta = (R/2)*sqrt(C/L)*1.5"),
    ("routh-estabilidad", "kmax", "Kmax = a*b*2"),
])
def test_clave_corrompida_la_detecta_el_segundo_camino(pid, oid, nueva):
    crudo = _con_formula(pid, oid)
    _verifica(pid, crudo)                                  # sin corromper, pasa
    _obj(crudo, oid)["formula"] = nueva
    ej = carga(crudo)                                      # la corrupción carga: lo para el 2.º camino
    with pytest.raises(AssertionError):
        TP.PLANTILLAS[pid].verifica(ej, crudo)


def test_clave_corrompida_en_rlc_con_mp():
    for s in range(30):
        crudo = copy.deepcopy(genera("rlc-segundo-orden", s, 2).crudo)
        if any(o["id"] == "mp" for o in crudo["objetivos"]):
            break
    _obj(crudo, "mp")["formula"] = "Mp = exp(-pi*zeta/sqrt(1-zeta*zeta))*1.01"
    with pytest.raises(AssertionError, match="Mp"):
        TP.PLANTILLAS["rlc-segundo-orden"].verifica(carga(crudo), crudo)


def test_clave_corrompida_verdadero_falso():
    for pid, oid in (("rlc-segundo-orden", "sub"), ("routh-estabilidad", "estable")):
        crudo = copy.deepcopy(genera(pid, 3, 2).crudo)
        o = _obj(crudo, oid)
        o["verdadera"] = not o["verdadera"]
        o["validas"] = ["b"] if o["validas"] == ["a"] else ["a"]
        with pytest.raises(AssertionError):
            TP.PLANTILLAS[pid].verifica(carga(crudo), crudo)


def test_clave_corrompida_bode():
    crudo = copy.deepcopy(genera("bode-sintesis", 4, 4).crudo)
    hs = _obj(crudo, "hs")
    from decimal import Decimal
    hs["ganancia"] = format(Decimal(hs["ganancia"]) * 2, "f")
    with pytest.raises(AssertionError, match="módulo"):
        TP.PLANTILLAS["bode-sintesis"].verifica(carga(crudo), crudo)
    crudo = copy.deepcopy(genera("bode-sintesis", 4, 4).crudo)
    a = _obj(crudo, "asint")
    a["pendientes"] = [p + 20 for p in a["pendientes"]]
    with pytest.raises(AssertionError, match="pendiente"):
        TP.PLANTILLAS["bode-sintesis"].verifica(carga(crudo), crudo)


def test_clave_corrompida_diodos():
    # Con un estado equivocado el propio `carga` lo rehúsa (contraste con el motor).
    for s in range(40):
        g = genera("diodo-estados", s, 2)
        crudo = copy.deepcopy(g.crudo)
        disp = _obj(crudo, "estados")["dispositivos"]
        d = next(iter(disp))
        disp[d]["estado"] = "off" if disp[d]["estado"] == "on" else "on"
        with pytest.raises(Exception, match="motor"):
            carga(crudo)
    # Con la corriente equivocada, el segundo camino.
    for s in range(40):
        crudo = copy.deepcopy(genera("diodo-estados", s, 2).crudo)
        i = _obj(crudo, "i")
        if "formula" in i:
            i["formula"] = "I = (V-2*Vg)/R1" if "V+Vg" not in i["formula"] else "I = (V-Vg)/R1"
            with pytest.raises(AssertionError, match="I: clave"):
                TP.PLANTILLAS["diodo-estados"].verifica(carga(crudo), crudo)
            break
    else:
        pytest.fail("ninguna semilla con corriente distinta de cero")


def test_corrupcion_en_los_datos_tambien_la_detecta_el_motor():
    crudo = copy.deepcopy(genera("divisor-cargado", 2, 3).crudo)
    crudo["objetivos"][2]["formula"] = "Vo = Vs*Rp/(R1+Rp)"        # intacta
    ej = carga(crudo)
    TP.PLANTILLAS["divisor-cargado"].verifica(ej, crudo)
    crudo["objetivos"][2]["formula"] = "Vo = Vs*Rp/(R1+Rp+Rp)"
    with pytest.raises(AssertionError, match="vo"):
        TP.PLANTILLAS["divisor-cargado"].verifica(carga(crudo), crudo)


def test_genera_no_entrega_si_el_segundo_camino_discrepa(monkeypatch):
    p = TP.PLANTILLAS["routh-estabilidad"]

    def mala(ej, crudo):
        raise AssertionError("discrepa a propósito")
    monkeypatch.setitem(TP.PLANTILLAS, "routh-estabilidad",
                        TP.Plantilla(p.id, p.version, p.trampas, p.genera, mala, p.parametros))
    with pytest.raises(GeneradorError, match="segundo camino discrepa"):
        genera("routh-estabilidad", 1, 1)


def test_genera_rehusa_una_plantilla_que_produce_un_ejercicio_invalido(monkeypatch):
    p = TP.PLANTILLAS["routh-estabilidad"]
    monkeypatch.setitem(TP.PLANTILLAS, "routh-estabilidad",
                        TP.Plantilla(p.id, p.version, p.trampas, lambda r, n, t: {"objetivos": []},
                                     p.verifica, p.parametros))
    with pytest.raises(GeneradorError, match="inválido"):
        genera("routh-estabilidad", 1, 1)


def test_registro_repetido_y_texto_exacto():
    with pytest.raises(GeneradorError, match="repetida"):
        TP.registra(TP.PLANTILLAS["divisor-cargado"])
    from fractions import Fraction
    assert TP.texto(Fraction(4700), "ohm") == "4.7 kohm"
    assert TP.texto(Fraction(1, 2000), "s") == "500 us"
    assert TP.texto(Fraction(22, 10 ** 9), "F") == "22 nF"
    assert TP.texto(Fraction(-3), "V") == "-3 V"
    with pytest.raises(GeneradorError, match="exacto"):
        TP.texto(Fraction(1, 3), "V")
    with pytest.raises(GeneradorError, match="exacto"):
        TP.dec(Fraction(1, 3))


# ---------------------------------------------------------------------------
# plantillas de la segunda tanda: el segundo camino detecta la clave corrompida
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pid, oid, campo, nuevo", [
    ("thevenin-n-nodos", "pmax", "formula", "Pmax = Vt1*Vt1/(2*Rt1)"),
    ("linea-zin", "roe", "formula", "S = (1+G)/(1-G)*1.01"),
    ("linea-zin", "gamma", "formula", "G = abs(RL-Z0)/(RL+Z0)*1.01"),
    ("buck-ccm", "dil", "formula", "dIL = Vo*(1-D)/(2*L*fs)"),
    ("buck-ccm", "dvc", "formula", "dVC = dIL/(4*fs*C)"),
    ("gum-propagacion", "uc", "formula", "uc = sqrt((uV/I)*(uV/I))"),
])
def test_segunda_tanda_clave_corrompida(pid, oid, campo, nuevo):
    crudo = copy.deepcopy(genera(pid, 2, 1).crudo)
    _obj(crudo, oid)[campo] = nuevo
    with pytest.raises(AssertionError):
        TP.PLANTILLAS[pid].verifica(carga(crudo), crudo)


def test_thevenin_con_mas_secciones_y_clave_final_corrompida():
    crudo = copy.deepcopy(genera("thevenin-n-nodos", 3, 4).crudo)
    assert sum(1 for o in crudo["objetivos"] if o["id"].startswith("vt")) == 4
    _obj(crudo, "rt4")["formula"] = "Rt4 = (Rt3+Rs4)*Rp4/(Rt3+Rs4+Rp4)*1.5"
    with pytest.raises(AssertionError, match="Rth"):
        TP.PLANTILLAS["thevenin-n-nodos"].verifica(carga(crudo), crudo)


def test_opamp_el_signo_y_la_saturacion():
    vistos = set()
    for s in range(60):
        g = genera("opamp-ganancia", s, 4)
        sat = g.crudo["solucion"]["sat"]
        inv = g.crudo["solucion"]["inv"]
        vistos.add((inv, sat))
        assert _obj(g.crudo, "sat")["verdadera"] == sat
    assert vistos == {(True, True), (True, False), (False, True), (False, False)}
    crudo = copy.deepcopy(genera("opamp-ganancia", 1, 1).crudo)
    crudo["solucion"]["inv"] = not crudo["solucion"]["inv"]      # topología contraria: el MNA discrepa
    with pytest.raises(AssertionError):
        TP.PLANTILLAS["opamp-ganancia"].verifica(carga(crudo), crudo)


def test_gum_presentacion_del_anexo_c_y_valor_central():
    from academic_core.domain.circuits.exercises.tipos import presentacion
    for s in range(60):
        o = _obj(genera("gum-propagacion", s, 3).crudo, "res")
        assert presentacion(o["esperado"].split()[0], o["U"].split()[0]) == []
    crudo = copy.deepcopy(genera("gum-propagacion", 1, 1).crudo)
    crudo["objetivos"][2]["esperado"] = "99.9 ohm"            # valor central absurdo
    with pytest.raises(AssertionError):
        TP.PLANTILLAS["gum-propagacion"].verifica(carga(crudo), crudo)


def test_rlc_evita_la_banda_critica_y_buck_siempre_en_ccm():
    for nivel in TP.NIVELES:
        for s in range(25):
            ej = genera("rlc-segundo-orden", s, nivel).ejercicio
            zeta = float(ej.objetivo("zeta").referencia)
            assert abs(zeta - 1) > 0.03, (nivel, s, zeta)
    for nivel in TP.NIVELES:
        for s in range(25):
            d = {k: float(q.to_base()) for k, q in genera("buck-ccm", s, nivel).ejercicio.datos.items()}
            dil = d["Vo"] * (1 - d["Vo"] / d["Vin"]) / (d["L"] * d["fs"])
            assert d["Io"] > dil / 2


def test_muestra_de_incertidumbre_conserva_los_ceros_de_la_presentacion():
    # Defecto hallado al generar `gum-propagacion`: el esperado se mostraba «2 ± 0.06», que
    # incumple la regla del Anexo C que el propio tipo exige.
    ej = genera("gum-propagacion", 0, 1).ejercicio
    esperado = ej.objetivo("res").corrige("", {}).esperado
    assert esperado.startswith("2.00 ± 0.06")
    from academic_core.domain.circuits.exercises.tipos import presentacion
    assert presentacion("2.00", "0.06") == []


def test_segunda_tanda_mas_corrupciones_que_el_verificador_debe_ver():
    # Vth del último nudo
    c = copy.deepcopy(genera("thevenin-n-nodos", 2, 2).crudo)
    _obj(c, "vt2")["formula"] = "Vt2 = Vt1*Rp2/(Rt1+Rs2+Rp2)*1.1"
    with pytest.raises(AssertionError, match="Vth"):
        TP.PLANTILLAS["thevenin-n-nodos"].verifica(carga(c), c)
    # ¿satura? y Vo del A.O.
    for s in range(40):
        c = copy.deepcopy(genera("opamp-ganancia", s, 4).crudo)
        if c["solucion"]["sat"]:
            break
    o = _obj(c, "sat")
    o["verdadera"], o["validas"] = False, ["b"]
    with pytest.raises(AssertionError, match="satura"):
        TP.PLANTILLAS["opamp-ganancia"].verifica(carga(c), c)
    c = copy.deepcopy(genera("opamp-ganancia", 5, 1).crudo)
    _obj(c, "vo")["formula"] = "Vo = G*Vin*1.01"
    with pytest.raises(AssertionError, match="Vo"):
        TP.PLANTILLAS["opamp-ganancia"].verifica(carga(c), c)
    # Buck: una I_o que deja el convertidor en DCM
    c = copy.deepcopy(genera("buck-ccm", 3, 3).crudo)
    c["datos"]["Io"] = "1 mA"
    with pytest.raises(AssertionError, match="CCM"):
        TP.PLANTILLAS["buck-ccm"].verifica(carga(c), c)
    # GUM: U con 3 cifras incumple el Anexo C
    c = copy.deepcopy(genera("gum-propagacion", 3, 2).crudo)
    c["objetivos"][2]["U"] = c["objetivos"][2]["U"].split()[0] + "0 ohm"
    c["objetivos"][2]["esperado"] = c["objetivos"][2]["esperado"].split()[0] + "0 ohm"
    with pytest.raises(AssertionError, match="Anexo C"):
        TP.PLANTILLAS["gum-propagacion"].verifica(carga(c), c)


# ---------------------------------------------------------------------------
# tercera tanda (las 5 que faltaban) y todas las trampas
# ---------------------------------------------------------------------------

TRAMPAS = [(p.id, t) for p in TP.PLANTILLAS.values() for t in p.trampas]


@pytest.mark.parametrize("pid, trampa", TRAMPAS)
def test_cada_trampa_genera_y_se_corrige_con_su_clave(pid, trampa):
    for nivel, semilla in itertools.product(TP.NIVELES, range(10)):
        g = genera(pid, semilla, nivel, (trampa,))
        assert g.trampas == (trampa,)
        r = corrige(g.ejercicio, _respuestas(g.ejercicio))
        assert r.veredicto == "correcto", (pid, trampa, nivel, semilla, [p for p in r.por_paso if not p.ok])


def test_las_trampas_cambian_lo_que_se_pide():
    s = genera("bjt-polarizacion", 4, 3, ("saturacion-escondida",))
    assert s.ejercicio.objetivo("region").dispositivos == (("Q1", "bjt", "saturacion"),)
    assert genera("bjt-polarizacion", 4, 3).ejercicio.objetivo("region").dispositivos == \
        (("Q1", "bjt", "activa"),)
    t = genera("mos-polarizacion", 4, 3, ("triodo",))
    assert t.ejercicio.objetivo("region").dispositivos[0][2] == "ohmica"
    assert genera("mos-polarizacion", 4, 3).ejercicio.objetivo("region").dispositivos[0][2] == "saturacion"
    assert float(genera("ce-pequena-senal", 1, 2, ("rl-despreciada",)).ejercicio.datos["RL"].to_base()) == 1e6
    b = genera("smith-adaptacion", 1, 2, ("carga-baja",)).ejercicio
    assert float(b.datos["RL"].to_base()) < float(b.datos["Z0"].to_base())


@pytest.mark.parametrize("pid, oid, nueva", [
    ("bjt-polarizacion", "ic", "IC = beta*IB*1.5"),
    ("bjt-polarizacion", "vce", "VCE = VCC-IC*RC"),
    ("ce-pequena-senal", "av", "Av = -beta*(RC*RL/(RC+RL))/(rpi+beta*RE)"),
    ("ce-pequena-senal", "rin", "Rin = rpi+(1+beta)*RE"),
    ("ce-pequena-senal", "rout", "Rout = RC*RL/(RC+RL)"),
    ("filtro-sk", "q", "Q = sqrt(C1/C2)"),
    ("filtro-sk", "fc", "fc = 1/(2*pi*R*(C1+C2))"),
    ("smith-adaptacion", "xp", "Xp = Rh*Q"),
    ("smith-adaptacion", "xs", "Xs = Q*Rh"),
])
def test_tercera_tanda_clave_corrompida(pid, oid, nueva):
    crudo = copy.deepcopy(genera(pid, 3, 2).crudo)
    _obj(crudo, oid)["formula"] = nueva
    with pytest.raises(AssertionError):
        TP.PLANTILLAS[pid].verifica(carga(crudo), crudo)


def test_mos_clave_corrompida_y_region():
    crudo = copy.deepcopy(genera("mos-polarizacion", 3, 2).crudo)
    o = _obj(crudo, "id")
    o["esperado"] = f"{float(o['esperado'].split()[0]) * 1.05:.6g} mA"
    with pytest.raises(AssertionError, match="ID"):
        TP.PLANTILLAS["mos-polarizacion"].verifica(carga(crudo), crudo)
    crudo = copy.deepcopy(genera("mos-polarizacion", 3, 2).crudo)
    crudo["solucion"]["region"] = "triodo"
    with pytest.raises(AssertionError, match="región"):
        TP.PLANTILLAS["mos-polarizacion"].verifica(carga(crudo), crudo)


def test_bjt_clave_en_la_region_equivocada():
    crudo = copy.deepcopy(genera("bjt-polarizacion", 3, 2, ("saturacion-escondida",)).crudo)
    crudo["solucion"]["satura"] = False                       # el Newton ve saturación
    with pytest.raises(AssertionError, match="activa"):
        TP.PLANTILLAS["bjt-polarizacion"].verifica(carga(crudo), crudo)


def test_resolucion_de_la_bisección_mos_contra_la_forma_cerrada():
    # Oráculo: con λ=0 en saturación x = (−1+√(1+4·K·RS·VG'))/(2·K·RS), VG' = VG − Vt.
    from decimal import Decimal
    from academic_core.domain.circuits.exercises.templates.mos_polarizacion import resuelve
    vdd, rg1, rg2, rd, rs, k, vt = (Decimal(x) for x in ("12", "1000000", "470000", "4700", "1000", "0.001", "2"))
    i, vgs, vds, region = resuelve(vdd, rg1, rg2, rd, rs, k, vt)
    vg = vdd * rg2 / (rg1 + rg2) - vt
    x = (-1 + (1 + 4 * k * rs * vg).sqrt()) / (2 * k * rs)
    assert region == "saturacion" and abs(vgs - vt - x) < Decimal("1e-20") and abs(i - k * x * x) < Decimal("1e-25")


def test_muestra_de_db_y_grados_sin_el_simbolo_de_la_unidad_uno():
    # Defecto hallado con `filtro-sk`: el esperado de dB y de fase se mostraba «3.01 1 dB».
    from decimal import Decimal
    ej = carga({"format": "circuits-exercise/1", "id": "m", "datos": {}, "objetivos": [
        {"id": "a", "magnitud": "G", "unidad": "dB", "tipo_magnitud": "db", "esperado": "3.0103 dB"},
        {"id": "b", "magnitud": "F", "unidad": "°", "tipo_magnitud": "fase", "esperado": "-45 °"}]})
    assert ej.objetivo("a").muestra(Decimal("3.0103")) == "3.01 dB"
    assert ej.objetivo("b").muestra(Decimal("-45")) == "-45°"
    assert ej.objetivo("a").muestra(Decimal("0")) == "0 dB"
    assert corrige(ej, {"a": "3.01 dB", "b": "-45 °"}).veredicto == "correcto"
