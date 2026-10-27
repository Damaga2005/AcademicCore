# SPDX-License-Identifier: MIT
"""Cierre de CI-9: el criterio de «squegging» contra **ngspice 42** (``external``).

El netlist se escribe aquí desde el esquema de libro (no con los
constructores del dominio): Colpitts de emisor común, colector a `VCC` por
`R`, `L` del colector a la base por `CB`, `RB` a masa, emisor con fuente de
corriente y `CE`. ngspice no promedia nada: BJT exponencial (Gummel-Poon
reducido) y transitorio completo. Se mide la amplitud de `v(b)` ciclo a ciclo.

1. **Modo lento** (montaje de la ola 37, `CE` = 100 nF): la envolvente vuelve
   al régimen con la tasa del polo lento del dominio.
2. **Umbral**: `I` = 1 mA, `RB` = 1 kΩ, `CB` = 100 nF. El dominio da
   `CE_crít` ≈ 0,475 µF. ngspice: con 0,4 µF la amplitud se asienta en la
   del dominio; con 0,6 µF la oscilación muere y renace a ráfagas (el umbral
   de ngspice queda dentro de ±25 % del del dominio).
3. **RE**: con RE = 600 Ω el término re/RE desplaza el umbral un ~17 % y
   ngspice lo sigue (`test_re_desplaza_el_umbral`). Con RE = 400 Ω el inicio
   de la silla del dominio queda ~2,3 % por encima del pliegue de ngspice
   (`test_re_400_silla_contra_ngspice`, `test_re_400_pliegue_estatico_contra_ngspice`).
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts

np = pytest.importorskip("numpy")
_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]

_T = 300.15
_TEMP_C = _T - 273.15
L, C1, C2, RC = 10e-6, 1e-9, 4e-9, 1000.0


def _amplitudes(i, ce, cb, rb, ciclos, vcc=15, re=None, vee=-5, corriente=False):
    f0 = 1 / (2 * math.pi * math.sqrt(L * C1 * C2 / (C1 + C2)))
    emisor = f"IE e vee {i}" if re is None else f"RE e vee {re}"
    texto = f"""colpitts
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 {vcc}
R1 vcc c {RC}
C1 c 0 {C1}
C2 b 0 {C2}
L1 c m {L}
CB m b {cb}
RB b 0 {rb}
Q1 c b e qn
{emisor}
VEE vee 0 {vee}
CE e 0 {ce}
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-6 abstol=1e-15 vntol=1e-9
.tran {1 / f0 / 200} {ciclos / f0} 0 {1 / f0 / 200}
.control
run
wrdata @DATOS@ v(b) {"v(c)" if corriente else ""}
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@DATOS@", datos))
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=1800)
        m = np.loadtxt(datos, ndmin=2)
    t, vb = m[:, 0], m[:, 1]
    periodo = 1 / f0
    k = np.floor(t / periodo).astype(int)
    n = k.max()
    a = np.array([(vb[k == j].max() - vb[k == j].min()) / 2 for j in range(n)])
    if corriente:
        # Corriente media de colector en el último 30 % (paso uniforme): la
        # continua solo pasa por R (L va a la base por CB; C1 no la lleva).
        return periodo, a, float((vcc - m[t > 0.7 * t[-1], 3].mean()) / RC)
    return periodo, a


def _dominio(i, ce, cb, rb, re=None):
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        return R.estabilidad_amplitud(osc, str(RC), i, ce, cb=cb, r_base=rb, beta="1e5",
                                      r_emisor=re, temperatura=str(_T))


def _asienta(a, v_base):
    cola = a[int(len(a) * 0.7):]
    return (cola.max() - cola.min()) / cola.mean() < 1e-3 and abs(cola.mean() / v_base - 1) < 0.01


def _converge(a, v_base):
    # Cerca del umbral el modo lento tarda más que la simulación: basta con
    # que la envolvente se estreche (último séptimo frente al anterior) y su
    # media esté en la amplitud del dominio (±2 %).
    w = len(a) // 7
    cola, antes = a[-w:], a[-2 * w:-w]
    return (np.ptp(cola) < 0.5 * np.ptp(antes) or np.ptp(cola) < 1e-3 * cola.mean()) \
        and abs(cola.mean() / v_base - 1) < 0.02


def _rafagas(a, v_base):
    tras = a[int(len(a) * 0.2):]
    return tras.min() < 0.01 * v_base and tras.max() > v_base


@pytest.mark.parametrize("i, cb, rb, ciclos", [("2e-3", "100e-9", "1000", 9000),
                                               ("5e-4", "100e-9", "2200", 30000),
                                               ("1e-3", "1e-6", "1000", 30000)])
def test_umbral_en_otros_puntos_de_diseno(i, cb, rb, ciclos):
    # Barrido con la fuente de corriente: CE = 0,75 y 1,33 veces el umbral
    # del dominio en tres puntos de diseño más que el de la ola 37. Con
    # CB = 1 µF o RB = 2,2 kΩ el modo lento pide 30 000 ciclos (con 9000 la
    # envolvente aún oscila).
    crit = float(_dominio(i, "1e-7", cb, rb).ce_critica)
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        amp = R.amplitud_estabilizada(osc, str(RC), i, r_base=rb, beta="1e5",
                                      temperatura=str(_T))
    v_base = float(amp.v_base)
    assert _dominio(i, str(0.75 * crit), cb, rb).estable is True
    assert _dominio(i, str(1.33 * crit), cb, rb).estable is False
    _p, a = _amplitudes(float(i), 0.75 * crit, float(cb), float(rb), ciclos)
    assert _converge(a, v_base), (crit, a[-5:])
    _p, a = _amplitudes(float(i), 1.33 * crit, float(cb), float(rb), ciclos)
    assert _rafagas(a, v_base), (crit, a.min(), a.max())


def _amplitud_dominio(i, rb):
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        return float(R.amplitud_estabilizada(osc, str(RC), i, r_base=str(rb), beta="1e5",
                                             temperatura=str(_T)).v_base)


def test_umbral_con_re_en_paralelo_con_ce():
    # Divisor (RB a masa, base a 0 V en continua) y RE = 2 kΩ a VEE. La I
    # del dominio es la corriente media de colector que mide ngspice (la
    # rectificación la sube sobre la de continua). Con RE = 500 Ω la
    # rectificación lleva I a 5,6 mA y un polo pasa de ω/10: sin veredicto.
    re, vee, cb, rb = 2000, -2.72, 100e-9, 1000
    ce_prueba = 4e-7
    _p, a, i_media = _amplitudes(None, ce_prueba, cb, rb, 9000, re=re, vee=vee,
                                 corriente=True)
    i = repr(i_media)
    e = _dominio(i, str(ce_prueba), str(cb), str(rb), re=str(re))
    crit = float(e.ce_critica)
    print(f"I media {i_media:.6g} A; CE_crít con RE {crit:.4g} F")
    assert e.estable is True and 0.6 < ce_prueba / crit < 0.9
    v_base = _amplitud_dominio(i, rb)
    assert _converge(a, v_base), a[-5:]
    _p, a = _amplitudes(None, 1.33 * crit, cb, rb, 9000, re=re, vee=vee)
    assert _rafagas(a, v_base), (a.min(), a.max())


def test_re_desplaza_el_umbral():
    # El punto de RE = 2 kΩ no contrasta el término re/RE (desplaza ~1 %).
    # Con RE = 600 Ω e I ≈ 0,51 mA (VEE = −0,83 V) el dominio con RE sube el
    # umbral un ~17 % sobre el de la fuente. En ngspice (exploración del gate
    # MATRIZ-NO-VERIFICADOS-UI) el umbral cae entre 0,975 y 1,00 veces el del
    # dominio con RE; aquí se fija con margen: 0,95 × converge (donde el modelo
    # con fuente ya predice squegging) y 1,05 × da ráfagas.
    re, vee, cb, rb = 600, -0.83, 100e-9, 1000
    _p, _a, i_media = _amplitudes(None, 3e-7, cb, rb, 9000, re=re, vee=vee, corriente=True)
    i = repr(i_media)
    crit_re = float(_dominio(i, "1e-7", str(cb), str(rb), re=str(re)).ce_critica)
    crit_fuente = float(_dominio(i, "1e-7", str(cb), str(rb)).ce_critica)
    print(f"I media {i_media:.6g} A; CE_crít con RE {crit_re:.5g}, con fuente {crit_fuente:.5g}")
    assert crit_re / crit_fuente > 1.15
    ce = 0.95 * crit_re
    assert _dominio(i, str(ce), str(cb), str(rb), re=str(re)).estable is True
    assert _dominio(i, str(ce), str(cb), str(rb)).estable is False
    v_base = _amplitud_dominio(i, rb)
    _p, a = _amplitudes(None, ce, cb, rb, 20000, re=re, vee=vee)
    w = len(a) // 10
    tramos = [np.ptp(a[k * w:(k + 1) * w]) for k in range(4, 10)]
    assert all(b < 0.9 * c for c, b in zip(tramos, tramos[1:])), tramos
    assert abs(a[-w:].mean() / v_base - 1) < 0.02, (a[-w:].mean(), v_base)
    _p, a = _amplitudes(None, 1.05 * crit_re, cb, rb, 20000, re=re, vee=vee)
    assert _rafagas(a, v_base), (a.min(), a.max())


def _corriente_por_decimos(vee, re, ce, ciclos, cb=100e-9, rb=1000, vcc=15):
    """Corriente media de colector en cada décimo de una simulación larga
    (salida cada 1/40 de periodo tras `linearize`: los modos lentos de la
    polarización tardan decenas de ms y la salida densa no cabría)."""
    f0 = 1 / (2 * math.pi * math.sqrt(L * C1 * C2 / (C1 + C2)))
    texto = f"""colpitts
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 {vcc}
R1 vcc c {RC}
C1 c 0 {C1}
C2 b 0 {C2}
L1 c m {L}
CB m b {cb}
RB b 0 {rb}
Q1 c b e qn
RE e vee {re}
VEE vee 0 {vee}
CE e 0 {ce}
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-6 abstol=1e-15 vntol=1e-9
.tran {1 / f0 / 40} {ciclos / f0} 0 {1 / f0 / 200}
.control
run
linearize
wrdata @DATOS@ v(c)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@DATOS@", datos))
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=3600)
        m = np.loadtxt(datos, ndmin=2)
    t, vc = m[:, 0], m[:, 1]
    k = np.minimum((10 * t / t[-1]).astype(int), 9)
    return np.array([(vcc - vc[k == j].mean()) / RC for j in range(10)])


def _inicio_silla_re400():
    lo, hi = 5.0e-4, 6.0e-4
    for _ in range(25):
        mitad = (lo + hi) / 2
        estable = _dominio(repr(mitad), "3e-7", "100e-9", "1000", re="400").estable
        lo, hi = (mitad, hi) if estable is True else (lo, mitad)
    return lo


def test_re_400_silla_contra_ngspice():
    # RE = 400 Ω: el dominio da régimen estable por debajo de I ≈ 0,5585 mA y
    # silla por encima (un polo real lento cruza a positivo: la rectificación
    # sube I más de lo que g(x) la baja). En ngspice el régimen pequeño existe
    # por debajo del pliegue y por encima escapa en ~20 ms al régimen grande
    # (~4,47 mA, 2,1 V en la base). Las simulaciones son largas porque el modo
    # lento cerca del pliegue tiene τ ≈ 15 ms (5 ms no bastan). Dónde está el
    # pliegue lo mide `test_re_400_pliegue_estatico_contra_ngspice`.
    cb, rb, re = "100e-9", "1000", "400"
    inicio = _inicio_silla_re400()
    assert 5.5e-4 < inicio < 5.7e-4, inicio
    assert _dominio(repr(1.01 * inicio), "3e-7", cb, rb, re=re).ce_critica is None
    # VEE = −0,725 V: régimen pequeño, estable, con el dominio diciendo estable
    i = _corriente_por_decimos(-0.725, 400, 3e-7, 110000)
    assert abs(i[-1] / i[-2] - 1) < 2e-3 and i[-1] < 0.8 * inicio, i
    assert _dominio(repr(float(i[-1])), "3e-7", cb, rb, re=re).estable is True
    # VEE = −0,7275 V (por debajo del mínimo de VEE(I)): escapa al régimen grande
    i = _corriente_por_decimos(-0.7275, 400, 3e-7, 220000)
    assert i[-1] > 4e-3 and i[-1] > 7 * inicio, i


def _ve_media(i, ciclos=6000):
    """Continua del emisor con fuente de corriente `i` (CE = 0,3 µF, estable).
    v(e) casi no tiene alterna, así que su media no depende de que la ventana
    abarque un número entero de periodos reales (la de v(b) sí: ~1 mV)."""
    f0 = 1 / (2 * math.pi * math.sqrt(L * C1 * C2 / (C1 + C2)))
    texto = f"""colpitts
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 15
R1 vcc c {RC}
C1 c 0 {C1}
C2 b 0 {C2}
L1 c m {L}
CB m b 100e-9
RB b 0 1000
Q1 c b e qn
IE e vee {i}
VEE vee 0 -5
CE e 0 3e-7
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-7 abstol=1e-16 vntol=1e-10
.tran {1 / f0 / 400} {ciclos / f0} {(ciclos - 50) / f0} {1 / f0 / 400}
.control
run
linearize
wrdata @DATOS@ v(e)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@DATOS@", datos))
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=1800)
        m = np.loadtxt(datos, ndmin=2)
    t, ve = m[:, 0], m[:, 1]
    return float(ve[t >= t[-1] - 40 / f0].mean())


def test_re_400_pliegue_estatico_contra_ngspice():
    # El pliegue es el mínimo de VEE(I) = ve(I) − I·RE/α en equilibrio (donde
    # un autovalor del promediado pasa por cero). Con fuente de corriente no
    # hay silla y ngspice da ve(I) limpio. Medido (gate CI9-44 §2): pliegue de
    # ngspice 0,544–0,547 mA, del dominio 0,558–0,560 mA (≈ su inicio
    # dinámico 0,5585): el dominio queda ~2,3 % alto. Causa: la condición del
    # pliegue cancela términos de ~450 V/A y la amplitud efectiva del dominio
    # crece con I un 0,36 % más despacio que la de ngspice (≈ 85 % por la
    # amplitud del primer armónico, ≈ 15 % por los armónicos de vbe en la
    # rectificación): límites de la función descriptiva. (El «~6 %» de antes
    # salía del paso de 0,2 mV en VEE de las simulaciones con RE.)
    mp = pytest.importorskip("mpmath")
    inicio = _inicio_silla_re400()
    alfa = 1e5 / (1e5 + 1)
    corrientes = [4.5e-4 + 2.5e-5 * k for k in range(9)]       # 0,45 … 0,65 mA
    vee = [_ve_media(i) - i * 400 / alfa for i in corrientes]
    pliegue_ng = _minimo_cubico(corrientes, vee)
    # el mismo pliegue estático con la amplitud y la rectificación del dominio
    vt = 1.380649e-23 * _T / 1.602176634e-19
    vee_dom = [-(i / 1e5) * 1000 - vt * float(mp.log(i / (1e-15 * mp.besseli(0, x))))
               - i * 400 / alfa
               for i, x in ((i, _amplitud_x(i)) for i in corrientes)]
    pliegue_dom = _minimo_cubico(corrientes, vee_dom)
    print(f"pliegue ngspice {pliegue_ng:.5e} A; dominio estático {pliegue_dom:.5e} A; "
          f"inicio dinámico {inicio:.5e} A")
    assert abs(pliegue_dom / inicio - 1) < 5e-3     # estático = dinámico
    assert 0.95 < pliegue_ng / inicio < 0.99        # el dominio queda 1–5 % alto
    assert max(abs(a - b) for a, b in zip(vee, vee_dom)) < 2e-3


def _minimo_cubico(x, y):
    # mínimo de un ajuste cúbico (el cuadrático se sesga ~0,7 % con la ventana
    # asimétrica alrededor del mínimo)
    p = np.polyfit(x, y, 3)
    raices = [r.real for r in np.roots(np.polyder(p))
              if abs(r.imag) < 1e-12 and min(x) < r.real < max(x)
              and np.polyval(np.polyder(p, 2), r.real) > 0]
    assert len(raices) == 1, raices
    return raices[0]


def _amplitud_x(i):
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        return float(R.amplitud_estabilizada(osc, str(RC), repr(i), r_base="1000", beta="1e5",
                                             temperatura=str(_T)).x)


def test_re_pequena_sin_regimen_estable():
    # RE = 200 Ω con I ≈ 1 mA: det(N) < 0, el dominio no da ningún CE
    # estable (la rectificación sube I con la amplitud más de lo que g(x)
    # la baja). ngspice: la amplitud no se asienta en la del dominio.
    re, vee, cb, rb = 200, -0.92, 100e-9, 1000
    _p, a, i_media = _amplitudes(None, 4e-7, cb, rb, 9000, re=re, vee=vee,
                                 corriente=True)
    i = repr(i_media)
    for ce in ("1e-8", "4e-7", "1e-5"):
        e = _dominio(i, ce, str(cb), str(rb), re=str(re))
        assert e.ce_critica is None and e.estable is not True, ce
    assert not _asienta(a, _amplitud_dominio(i, rb))


def test_modo_lento_contra_la_envolvente_de_ngspice():
    e = _dominio("3e-4", "100e-9", "1e-6", "1e7")
    assert e.estable is True
    lento = sorted((p.re for p in e.polos), reverse=True)
    # El primero (≈ −0,1 1/s) es la base por RB·(CB + C2): no se ve en 1 ms.
    tasa_dominio = float(lento[1])
    periodo, a = _amplitudes(3e-4, 100e-9, 1e-6, 1e7, 1500, vcc=10)
    a_inf = a[-20:].mean()
    ciclos = np.arange(100, 300)
    y = np.log(a[ciclos] - a_inf)
    tasa = np.polyfit(ciclos * periodo, y, 1)[0]
    print(f"tasa ngspice {tasa:.5g} 1/s; dominio {tasa_dominio:.5g} 1/s")
    assert abs(tasa / tasa_dominio - 1) < 0.03


def test_umbral_de_squegging_contra_ngspice():
    estable = _dominio("1e-3", "4e-7", "100e-9", "1000")
    squeg = _dominio("1e-3", "6e-7", "100e-9", "1000")
    assert estable.estable is True and squeg.estable is False
    assert 4e-7 < float(estable.ce_critica) < 6e-7
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        amp = R.amplitud_estabilizada(osc, str(RC), "1e-3", r_base="1000", beta="1e5",
                                      temperatura=str(_T))
    _p, a = _amplitudes(1e-3, 4e-7, 100e-9, 1000, 9000)
    cola = a[int(len(a) * 0.7):]
    assert (cola.max() - cola.min()) / cola.mean() < 1e-3
    assert abs(cola.mean() / float(amp.v_base) - 1) < 0.01
    _p, a = _amplitudes(1e-3, 6e-7, 100e-9, 1000, 9000)
    tras = a[int(len(a) * 0.2):]
    # Ráfagas: la oscilación se apaga (< 1 % del régimen) y vuelve a crecer
    # por encima del régimen.
    assert tras.min() < 0.01 * float(amp.v_base)
    assert tras.max() > float(amp.v_base)


def _onda_vbe_ic(i, cb, ciclos=6000):
    """vbe e ic (por una fuente de 0 V en el colector) en los últimos ~60 periodos."""
    f0 = 1 / (2 * math.pi * math.sqrt(L * C1 * C2 / (C1 + C2)))
    texto = f"""colpitts
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 15
R1 vcc c {RC}
C1 c 0 {C1}
C2 b 0 {C2}
L1 c m {L}
CB m b {cb}
RB b 0 1000
VM c cq 0
Q1 cq b e qn
IE e vee {i}
VEE vee 0 -5
CE e 0 3e-7
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-8 abstol=1e-17 vntol=1e-11
.tran {1 / f0 / 2000} {ciclos / f0} {(ciclos - 60) / f0} {1 / f0 / 2000}
.control
run
linearize
wrdata @DATOS@ v(b) v(e) i(VM)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@DATOS@", datos))
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=1800)
        m = np.loadtxt(datos, ndmin=2)
    return m[:, 0], m[:, 1] - m[:, 3], m[:, 5]


def _det_red(mp, g, w, cb, ce):
    """det de la red lineal del Colpitts (nudos c, m, b, e) con la transconductancia
    compleja `g` (ic = g·vbe, fasores e^{jωt}); escrita aquí, sin el dominio."""
    s = 1j * w
    nudos = {"c": 0, "m": 1, "b": 2, "e": 3}
    y = mp.zeros(4)

    def adm(a, b, v):
        for p, q, sg in ((a, a, 1), (b, b, 1), (a, b, -1), (b, a, -1)):
            if p in nudos and q in nudos:
                y[nudos[p], nudos[q]] += sg * v
    adm("c", "0", 1 / mp.mpf(RC)); adm("c", "0", s * C1); adm("b", "0", s * C2)
    adm("b", "0", mp.mpf(1) / 1000); adm("c", "m", 1 / (s * L)); adm("m", "b", s * cb)
    adm("b", "e", g / mp.mpf("1e5")); adm("e", "0", s * ce)
    for fila, sg in (("c", 1), ("e", -1)):
        y[nudos[fila], nudos["b"]] += sg * g
        y[nudos[fila], nudos["e"]] -= sg * g
    return mp.det(y)


def test_causa_del_desfase_de_amplitud_groszkowski():
    # La amplitud de la función descriptiva sale un ~0,2 % baja frente a ngspice
    # (gate CI9-46). Causa: los armónicos de vbe (h2 ≈ 1 %) dan a la fundamental
    # de ic una componente en cuadratura (B/G ≈ 2 % a 0,55 mA) que baja la
    # frecuencia (efecto Groszkowski); fuera del cruce lineal la red pide menos
    # G en fase y la amplitud sube. Con la G compleja medida, la red lineal
    # reproduce la frecuencia de ngspice y no pide escalar G.
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    i, cb, ce = 5.5e-4, 10e-6, 3e-7          # CB grande: su efecto en f no enmascara
    t, vbe, ic = _onda_vbe_ic(i, cb)
    y = vbe - vbe.mean()
    k = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]
    tc = t[k] - y[k] * (t[k + 1] - t[k]) / (y[k + 1] - y[k])
    sel = (t >= tc[1]) & (t < tc[-1])
    w = 2 * math.pi * (len(tc) - 2) / (tc[-1] - tc[1])
    tt, v, c = t[sel], vbe[sel] - vbe[sel].mean(), ic[sel]
    a1, b1 = 2 * np.mean(v * np.cos(w * tt)), 2 * np.mean(v * np.sin(w * tt))
    ca, cb_ = 2 * np.mean(c * np.cos(w * tt)), 2 * np.mean(c * np.sin(w * tt))
    v1 = a1 * a1 + b1 * b1
    g_fase, g_cuad = (ca * a1 + cb_ * b1) / v1, (ca * b1 - cb_ * a1) / v1
    assert -0.03 < g_cuad / g_fase < -0.01, g_cuad / g_fase
    # la cuadratura sale de la exponencial con la vbe real, no con su fundamental
    vt = 1.380649e-23 * _T / 1.602176634e-19
    e = np.exp(v / vt)
    ea, eb = 2 * np.mean(e * np.cos(w * tt)), 2 * np.mean(e * np.sin(w * tt))
    cuad_onda = c.mean() * (ea * b1 - eb * a1) / (np.mean(e) * v1)
    assert abs(cuad_onda / g_cuad - 1) < 1e-3
    # la red lineal con g = g_fase + j·g_cuad: escala k y frecuencia
    gc = mp.mpc(g_fase, g_cuad)
    k_, w_ = mp.findroot(lambda kk, ww: [mp.re(_det_red(mp, kk * gc, ww, cb, ce)),
                                         mp.im(_det_red(mp, kk * gc, ww, cb, ce))],
                         (mp.mpf(1), mp.mpf(w)))
    assert abs(k_ - 1) < 1e-5 and abs(w_ / w - 1) < 1e-5, (k_, w_ / w)
    # sin la cuadratura la red pide la gm crítica del dominio (CE solo añade ~0,014 %)
    g0, _w0 = mp.findroot(lambda gg, ww: [mp.re(_det_red(mp, gg, ww, cb, ce)),
                                          mp.im(_det_red(mp, gg, ww, cb, ce))],
                          (mp.mpf(g_fase), mp.mpf(w)))
    with con_precision():
        osc = disena_colpitts(str(L), str(C1), str(C2))
        gm_c = float(R.amplitud_estabilizada(osc, str(RC), repr(i), r_base="1000", beta="1e5",
                                             temperatura=str(_T)).gm_critica)
    assert abs(float(g0) / gm_c - 1) < 3e-4
    assert -0.003 < g_fase / gm_c - 1 < -0.001        # ngspice opera con ~0,2 % menos G en fase
