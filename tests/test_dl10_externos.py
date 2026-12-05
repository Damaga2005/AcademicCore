# SPDX-License-Identifier: MIT
"""DL-10: oráculos externos opcionales (Espresso, ABC, Yosys).

Dos partes:

1. **El envoltorio** (siempre se ejecuta): con el ``PATH`` vacío todo es ``no_disponible``;
   con ejecutables falsos escritos aquí (scripts de Python) se recorre cada camino: respuesta
   reconocida, salida desconocida, código distinto de 0 y tiempo agotado. Ninguno de los
   caminos de error da un éxito.
2. **Las herramientas reales** (solo si están instaladas): ABC ``cec`` sobre el BLIF que
   escribe el motor frente al reimportado, Yosys leyendo nuestros BLIF y Espresso minimizando
   nuestros PLA (la tabla de su salida tiene que ser la nuestra en las filas especificadas).
   Si no están, la prueba se **salta con el motivo**: eso queda «no verificado», no superado.
   En el entorno de desarrollo de esta fase no estaban (y su instalación se denegó).
"""

from __future__ import annotations

import os
import random
import stat
import sys

import pytest
from test_dl10_intercambio import _diseno_aleatorio, _tabla_aleatoria

from academic_core.application.digital_intercambio import blif_a_diseno, diseno_a_blif
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.domain.digital.formatos import externos as X
from academic_core.domain.digital.formatos.pla import escribir_pla

_SIN_SHEBANG = pytest.mark.skipif(sys.platform == "win32",
                                  reason="Windows no ejecuta scripts con shebang")


def _falso(tmp_path, nombre, cuerpo):
    ruta = tmp_path / nombre
    ruta.write_text(f"#!{sys.executable}\nimport sys, time\n{cuerpo}\n", encoding="utf-8")
    ruta.chmod(ruta.stat().st_mode | stat.S_IXUSR)
    return ruta


@pytest.fixture
def sin_herramientas(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path / "vacio"))
    for h in X.NOMBRES:
        monkeypatch.delenv(f"ACADEMICCORE_{h.upper()}", raising=False)


def test_sin_herramientas_nada_se_da_por_comprobado(sin_herramientas):
    assert X.herramientas() == {"espresso": None, "abc": None, "yosys": None}
    for r in (X.espresso_externo(".i 1\n.o 1\n1 1\n"), X.abc_cec("", ""),
              X.yosys_acepta_blif("")):
        assert r.estado == "no_disponible" and not r.comprobado


@_SIN_SHEBANG
@pytest.mark.parametrize("salida, codigo, esperado", [
    ("Networks are equivalent.", 0, "equivalentes"),
    ("Networks are NOT EQUIVALENT.", 0, "distintos"),
    ("algo que no se entiende", 0, "error"),
    ("Networks are equivalent.", 1, "error"),
    ("", 0, "error"),
])
def test_abc_falso(sin_herramientas, monkeypatch, tmp_path, salida, codigo, esperado):
    exe = _falso(tmp_path, "abc", f"print({salida!r}); sys.exit({codigo})")
    monkeypatch.setenv("ACADEMICCORE_ABC", str(exe))
    r = X.abc_cec(".model a\n.end\n", ".model b\n.end\n")
    assert r.estado == esperado


@_SIN_SHEBANG
def test_tiempo_agotado_es_error(sin_herramientas, monkeypatch, tmp_path):
    exe = _falso(tmp_path, "abc", "time.sleep(5); print('Networks are equivalent')")
    monkeypatch.setenv("ACADEMICCORE_ABC", str(exe))
    monkeypatch.setattr(X, "TIEMPO", 1)
    r = X.abc_cec("", "")
    assert r.estado == "error" and "tiempo" in r.detalle


@_SIN_SHEBANG
def test_espresso_falso(sin_herramientas, monkeypatch, tmp_path):
    bueno = _falso(tmp_path, "espresso", "print('.i 2\\n.o 1\\n.p 1\\n1- 1\\n.e')")
    monkeypatch.setenv("ACADEMICCORE_ESPRESSO", str(bueno))
    r = X.espresso_externo(".i 2\n.o 1\n10 1\n11 1\n.e\n")
    assert r.estado == "hecho" and set(r.tabla.minterms(r.tabla.outputs[0])) == {2, 3}
    malo = _falso(tmp_path, "espresso2", "print('basura')")
    monkeypatch.setenv("ACADEMICCORE_ESPRESSO", str(malo))
    assert X.espresso_externo(".i 1\n.o 1\n1 1\n").estado == "error"
    falla = _falso(tmp_path, "espresso3", "sys.exit(3)")
    monkeypatch.setenv("ACADEMICCORE_ESPRESSO", str(falla))
    assert X.espresso_externo(".i 1\n.o 1\n1 1\n").estado == "error"


@_SIN_SHEBANG
def test_yosys_falso(sin_herramientas, monkeypatch, tmp_path):
    for codigo, esperado in ((0, "aceptado"), (1, "rechazado")):
        exe = _falso(tmp_path, f"yosys{codigo}", f"sys.exit({codigo})")
        monkeypatch.setenv("ACADEMICCORE_YOSYS", str(exe))
        assert X.yosys_acepta_blif(".model m\n.end\n").estado == esperado


def test_ruta_propia_que_no_existe(monkeypatch, tmp_path):
    monkeypatch.setenv("ACADEMICCORE_ABC", str(tmp_path / "no-existe"))
    assert X.buscar("abc") is None
    with pytest.raises(ValueError):
        X.buscar("sis")


# --------------------------------------------------------------------- herramientas reales
def _requiere(h):
    """En el pipeline de Linux (``ACADEMICCORE_EXIGIR_EXTERNOS=abc,yosys``) la falta de la
    herramienta es un fallo; en local, un salto con el motivo."""
    exigidas = os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")
    if X.buscar(h) is None and h in exigidas:
        pytest.fail(f"{h} es obligatorio en este entorno y no está instalado")
    if X.buscar(h) is None:
        pytest.skip(f"{h} no está instalado: compatibilidad NO verificada")


def test_abc_reconoce_la_equivalencia_de_la_ida_y_vuelta():
    _requiere("abc")
    rng = random.Random("abc")
    for _ in range(20):
        d = _diseno_aleatorio(rng, rng.randint(1, 5), rng.randint(1, 15), rng.randint(1, 3))
        a = diseno_a_blif(d)
        b = diseno_a_blif(blif_a_diseno(a).diseno)
        assert X.abc_cec(a, b).estado == "equivalentes"


def test_yosys_lee_nuestros_blif():
    _requiere("yosys")
    rng = random.Random("yosys")
    for _ in range(10):
        d = _diseno_aleatorio(rng, rng.randint(1, 5), rng.randint(1, 15), rng.randint(1, 3))
        assert X.yosys_acepta_blif(diseno_a_blif(d)).estado == "aceptado"


def test_espresso_minimiza_igual_en_las_filas_especificadas():
    _requiere("espresso")
    rng = random.Random("esp")
    for _ in range(20):
        t: TruthTable = _tabla_aleatoria(rng, rng.randint(1, 6), rng.randint(1, 3))
        r = X.espresso_externo(escribir_pla(t))
        assert r.estado == "hecho"
        for j, o in enumerate(t.outputs):
            dc = set(t.dont_cares(o))
            assert set(r.tabla.minterms(r.tabla.outputs[j])) - dc == set(t.minterms(o)) - dc


def test_inventario_de_herramientas_en_este_entorno():
    """Deja constancia (en la salida de pytest -rA) de qué herramientas había."""
    inv = X.herramientas()
    print("herramientas externas:", {k: (v or "no") for k, v in inv.items()})
    assert set(inv) == {"espresso", "abc", "yosys"}
    assert all(v is None or os.path.isfile(v) for v in inv.values())


# ------------------------------------------------------- controles negativos de los oráculos
def test_abc_detecta_una_puerta_cambiada():
    """Que ABC no diga «equivalentes» a todo: con una puerta cambiada (AND ↔ OR) en un
    diseño cuya tabla cambia, ``cec`` tiene que dar «distintos»."""
    _requiere("abc")
    from academic_core.application.digital_design import DigitalDesign
    rng = random.Random("abc-neg")
    vistos = 0
    for _ in range(40):
        d = _diseno_aleatorio(rng, rng.randint(2, 5), rng.randint(2, 12), rng.randint(1, 3))
        puertas = [k for k, e in d.elements.items() if e["type"] in ("AND", "OR")]
        if not puertas:
            continue
        m = DigitalDesign.from_json(d.to_json())
        k = rng.choice(puertas)
        m.elements[k]["type"] = "OR" if m.elements[k]["type"] == "AND" else "AND"
        if m.tabla_de_verdad() == d.tabla_de_verdad():
            continue
        vistos += 1
        assert X.abc_cec(diseno_a_blif(d), diseno_a_blif(m)).estado == "distintos"
    assert vistos >= 10


def test_yosys_rechaza_un_blif_roto():
    _requiere("yosys")
    for roto in (".model m\n.inputs a\n.outputs y\n.names a b y\n11 1\n.end\n",   # b sin definir
                 ".model m\n.inputs a\n.outputs y\n.names a y\n1 1\n.names a y\n0 1\n.end\n"):
        assert X.yosys_acepta_blif(roto).estado == "rechazado", roto


# ------------------------------------------- Espresso real con los ejemplos de su distribución
#: rechazos esperados del lector entre los ejemplos (fuera de los de más de 16 entradas, que
#: pasan del límite declarado): ficheros mal formados que espresso(5) no define
_RECHAZO_ESPERADO = {
    "newxcpla1": "«.ob» lleva 23 nombres",          # 15 nombres para 23 salidas
    "test2": "faltan .i y .o",                       # primera línea «test2» suelta
    "test3": "faltan .i y .o",
}


def test_espresso_real_con_los_ejemplos_de_su_distribucion():
    """Los PLA de ``examples/`` y ``hard_examples/`` del Espresso de Berkeley (re-hospedado
    en ``espresso-logic``, commit 85265139). Son entradas sin respuesta publicada: no son
    casos oficiales (regla 11) sino un diferencial. Para cada uno que nuestro lector admite,
    la tabla que leemos del original y la que leemos de la salida de ``espresso`` coinciden
    en las filas especificadas. Si el lector interpretara mal un tipo, un símbolo o ``~``,
    no coincidirían. Los rechazos son todos con motivo: más de 16 entradas (límite declarado)
    o uno de los mal formados de arriba. Necesita ``ACADEMICCORE_ESPRESSO_EJEMPLOS``."""
    from pathlib import Path

    from academic_core.domain.digital.formatos.pla import leer_pla
    from academic_core.errors import ValidationError
    _requiere("espresso")
    raiz = os.environ.get("ACADEMICCORE_ESPRESSO_EJEMPLOS")
    exigida = "espresso" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")
    if not raiz:
        if exigida:
            pytest.fail("falta ACADEMICCORE_ESPRESSO_EJEMPLOS")
        pytest.skip("sin los ejemplos de Espresso: NO verificado")
    ficheros = sorted(p for sub in ("examples", "hard_examples")
                      for p in (Path(raiz) / sub).iterdir() if p.is_file())
    leidos = grandes = 0
    for f in ficheros:
        texto = f.read_text(encoding="latin-1")
        try:
            t = leer_pla(texto).tabla
        except ValidationError as e:
            if "entre 1 y 16" in str(e):
                grandes += 1
                continue
            assert f.name in _RECHAZO_ESPERADO and _RECHAZO_ESPERADO[f.name] in str(e), (
                f.name, str(e))
            continue
        leidos += 1
        r = X.espresso_externo(texto)
        assert r.estado == "hecho", (f.name, r.detalle)
        for j, o in enumerate(t.outputs):
            dc = set(t.dont_cares(o))
            assert set(r.tabla.minterms(r.tabla.outputs[j])) - dc == set(t.minterms(o)) - dc, (
                f.name, o)
    print(f"ejemplos de Espresso: {len(ficheros)}; leídos y coincidentes {leidos}; "
          f"más de 16 entradas {grandes}")
    assert leidos >= 80 and leidos + grandes + len(_RECHAZO_ESPERADO) == len(ficheros)
