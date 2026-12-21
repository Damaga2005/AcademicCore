# SPDX-License-Identifier: MIT
"""DL-13 corte 22: auditoría dinámica de las plantillas.

Con un idioma de prueba que pone **cada** texto del catálogo entre corchetes (``[…]``), se
ejecutan ~1 100 llamadas a las entradas públicas del Lab digital (álgebra, Karnaugh, QM,
síntesis, MSI, generador, bancos de pruebas, DRC, esquema, lectura, «Muéstrame por qué» de
todas las pestañas y calculadoras, informes md/tex/html, demostración paso a paso exportada,
explicación de una transición del analizador, avisos de importación BLIF, ayuda de cada tipo
MSI) y se mira cada texto visible tal como lo escribe la interfaz (``TX.mensaje``/``TX.error``):

* ``con_plantilla_y_palabras_fuera``: un texto con plantilla cuya salida traducida aún lleva
  palabras fuera de los corchetes (una parte que se pegó con ``+``, un f-string, ``.rstrip()``…);
* ``campo_plano_con_palabras``: un campo de texto plano con palabras dentro de una plantilla
  (sale sin traducir aunque la frase sí se traduzca: «por idempotencia», «combinaciones»…);
* ``texto_plano_con_palabras``: un texto sin plantilla con palabras (ni del catálogo).

Las tres tienen que ser 0. Fuera, y contados aparte: los textos que son del catálogo (la
interfaz los traduce con ``TX.tr``) y las excepciones internas de Python que provocan a
propósito las llamadas con argumentos absurdos (``TypeError``…; no son texto del Lab).

Qué no prueba: solo ve las salidas de estas llamadas (no todas las ramas del Lab); no ve los
textos que la interfaz compone por su cuenta; una palabra de un idioma que el patrón no
reconoce (una sola letra, mayúsculas) se le escapa; y no comprueba la calidad de ninguna
traducción (no hay otra que la de prueba).
"""

from __future__ import annotations

import collections
import dataclasses
import random
import re

import pytest

from academic_core.domain.digital import mensajes as MM
from academic_core.ui import textos_digital as TX

PAL = re.compile(r"[a-záéíóúñ]{3,} [a-záéíóúñ]{2,}|[A-ZÁÉÍÓÚ][a-záéíóúñ]{3,}")
#: identificadores, no texto: un nombre de pin MSI y el ``repr`` de ``None``
IDENT = {"Cout", "None", "N"}
#: palabras de código, no texto: la firma Python de un constructor MSI en su ayuda y los
#: nombres de clase de los estímulos del motor F8-Q en la explicación de la captura
CODIGO = {"int", "str", "Componente", "ToggleStimulus", "PatternStimulus", "ClockStimulus",
          "StepStimulus", "N", "k", "n", "m", "w", "s", "t", "e", "r", "a", "b", "c", "d"}
#: campos que son código, no texto: en la ayuda de un tipo MSI, su firma Python, los
#: parámetros JSON de ejemplo y las listas de pines
CAMPOS_CODIGO = {("dd.msi.a.parametros_ejemplo_entradas_salidas", k) for k in ("v", "v2", "v3", "v4")}
FAM = (MM.Mensaje, MM.Compuesto, MM.Capital, MM.Tabla, MM.Lista, MM.Nombre, MM.Cientifico, MM.NombreEnMinusculas)
INTERNAS = (TypeError, AttributeError, KeyError, IndexError, NameError, AssertionError,
            RecursionError, UnboundLocalError)
MALOS = ("con_plantilla_y_palabras_fuera", "campo_plano_con_palabras", "texto_plano_con_palabras")


def _fuera(t: str) -> str:
    """El texto sin lo que va entre corchetes (anidados)."""
    prev = None
    while prev != t:
        prev, t = t, re.sub(r"\[[^\[\]]*\]", "·", t)
    return t


class _Auditor:
    def __init__(self):
        self.totales = collections.Counter()
        self.ejemplos: dict = {}
        self.catalogo = set(TX.ES.values())

    def _anota(self, clase, nombre, texto):
        self.totales[clase] += 1
        self.ejemplos.setdefault((clase, re.sub(r"\d+", "N", texto.strip())[:90]), (nombre, texto[:200]))

    def campos(self, nombre, x):
        if isinstance(x, MM.Compuesto):
            hijos = list(x.partes)
        elif isinstance(x, MM.Capital):
            hijos = [x.texto]
        elif isinstance(x, MM.Mensaje):
            hijos = [v for k, v in x.campos.items() if (x.clave, k) not in CAMPOS_CODIGO]
        else:
            return
        for v in hijos:
            if isinstance(v, FAM):
                self.campos(nombre, v)
            elif isinstance(v, str) and v not in self.catalogo and PAL.search(_fuera(v)) \
                    and not set(re.findall(r"[A-Za-z]+", _fuera(v))) <= IDENT | CODIGO:
                self._anota("campo_plano_con_palabras", nombre, v)

    def mira(self, nombre, x, d=0):
        if d > 8:
            return
        if isinstance(x, str):
            plant = isinstance(x, FAM)
            if not plant and str(x) in self.catalogo:
                self.totales["catalogo_tr"] += 1
                return
            if plant:
                self.campos(nombre, x)
            txt = TX.mensaje(x) if plant else str(x)
            if nombre.startswith("fich."):      # un fichero: fuera el marcado (HTML, LaTeX, Markdown)
                txt = re.sub(r"<[^>]*>|\\[A-Za-z]+\*?|\{[a-z0-9]+\}|`[^`]*`|\[[a-z]+\]", " ", txt)
            for linea, r in zip(txt.splitlines(), _fuera(txt).splitlines()):   # [ ] de varias líneas
                if not linea.strip():
                    continue
                if PAL.search(r) and not set(re.findall(r"[A-Za-z]+", r)) <= IDENT:
                    self._anota("con_plantilla_y_palabras_fuera" if plant else "texto_plano_con_palabras",
                                nombre, linea)
                else:
                    self.totales["ok"] += 1
        elif dataclasses.is_dataclass(x) and not isinstance(x, type):
            for f in dataclasses.fields(x):
                self.mira(nombre, getattr(x, f.name), d + 1)
        elif isinstance(x, dict):
            for v in x.values():
                self.mira(nombre, v, d + 1)
        elif isinstance(x, (list, tuple)):
            for v in x:
                self.mira(nombre, v, d + 1)
        elif hasattr(x, "explicacion") and callable(x.explicacion):
            try:
                self.mira(nombre, x.explicacion(), d + 1)
            except Exception as e:  # noqa: BLE001 - la excepción también se audita
                self.mira(nombre + "!", e, d + 1)
        elif isinstance(x, INTERNAS) or (isinstance(x, ValueError) and type(x).__module__ == "builtins"):
            self.totales["excepcion_interna_de_la_prueba"] += 1
        elif isinstance(x, BaseException):
            self.mira(nombre, MM.detalle(x) if getattr(x, "detalle", None) is not None else TX.error(x), d + 1)

    def run(self, nombre, f):
        try:
            r = f()
        except Exception as e:  # noqa: BLE001 - la excepción también se audita
            r = e
        if hasattr(r, "texto") and hasattr(r, "traza"):
            r = r.texto
        self.mira(nombre, r)


def _casos_dominio(run):
    from academic_core.domain.digital import generador as G
    from academic_core.domain.digital import msi as M
    from academic_core.domain.digital import testbench as TB
    from academic_core.domain.digital.boolean import equiv as EQ
    from academic_core.domain.digital.boolean import hazards as H
    from academic_core.domain.digital.boolean import kmap as K
    from academic_core.domain.digital.boolean import parse as P
    from academic_core.domain.digital.boolean import qm as Q
    from academic_core.domain.digital.boolean import simplify as SI
    from academic_core.domain.digital.boolean import synth as S
    malas = ["A+", "(A", "A)", "A**B", "A ⊕", "", "1A", "A B C +", "A'(", "F = ", "F(A,B) = Σm(1,9)", "Σm(1,2", "A + + B", "A·", "¬", "A ↑", "AB'C + (D", "x y z'", "F(A,B,C)=Πm(0,8)", "A=B", "A & | B"]
    for i, t in enumerate(malas):
        run(f"parse_expr[{i}]", lambda t=t: P.parse_expr(t))
        run(f"parse_function[{i}]", lambda t=t: P.parse_function(t))
    rnd = random.Random(21)
    for i in range(40):
        n = rnd.choice([2, 3, 4, 5])
        u = sorted(rnd.sample(range(2**n), rnd.randint(0, 2**n)))
        rest = [x for x in range(2**n) if x not in u]
        dc = sorted(rnd.sample(rest, rnd.randint(0, min(3, len(rest)))))
        nom = "ABCDE"[:n]
        run(f"kmap[{i}]", lambda n=n, u=u, dc=dc, nom=nom: (lambda m: [K.explicar_solucion(m, Q.quine_mccluskey(n, u, dc)), [K.explicar_grupo(m, imp, j+1) for j, imp in enumerate(Q.primos_de(n, u, dc))]])(K.mapa(nom, u, dc)))  # noqa: PLC3002
        run(f"qm[{i}]", lambda n=n, u=u, dc=dc, nom=nom: Q.quine_mccluskey(n, u, dc))
        for obj in ("and_or", "or_and", "nand", "nor", "aoi", "oai"):
            run(f"synth[{i}][{obj}]", lambda obj=obj, n=n, u=u, dc=dc, nom=nom: S.sintetizar(nom, u, dc, objetivo=obj))
        run(f"simpl[{i}]", lambda n=n, u=u, dc=dc, nom=nom: SI.simplificar_funcion(nom, u, dc))
        run(f"revisar[{i}]", lambda n=n, u=u, dc=dc, nom=nom: K.revisar_grupos(K.mapa(nom, u, dc), [u[:2], u[2:3], [0, 1, 2]]))
    for i, (a, b) in enumerate([("A+B", "B+A"), ("A·B'", "A'B"), ("A⊕B", "AB'+A'B"), ("A+BC", "(A+B)(A+C)"), ("A", "B"), ("A+", "B")]):
        run(f"equiv[{i}]", lambda a=a, b=b: EQ.equivalencia(a, b))
        run(f"riesgos[{i}]", lambda a=a: H.riesgos_estaticos(P.parse_expr(a)))
    for nombre in [n for n in dir(M) if not n.startswith("_") and callable(getattr(M, n))]:
        for args in ((0,), (1,), (2,), (3,), (9,), (2, "x"), (-1,)):
            run(f"msi.{nombre}{args}", lambda nombre=nombre, args=args: getattr(M, nombre)(*args))
    for pl in ["mapa", "simplificar", "tabla", "circuito", "nope", "expresion", "secuencial"]:
        for s in (1, 7):
            run(f"gen[{pl}][{s}]", lambda pl=pl, s=s: G.generar(pl, s))
    run("tb.csv1", lambda: TB.leer_csv("A,B,F\n0,0,1\n0,1,x\n", ["A","B"], ["F"]))
    run("tb.csv2", lambda: TB.leer_csv("A;B\n0;2\n", ["A","B"], ["F"]))
    run("tb.expr", lambda: TB.ejecutar_expr({"F": P.parse_expr("A+B")}, TB.con_referencia(TB.exhaustivo(["A","B"]), {"F": P.parse_expr("AB")})))
    from academic_core.domain.digital import drc as DRC
    from academic_core.domain.digital import esquema as ESQ
    from academic_core.domain.digital import lectura as LEC
    disenos = [
     ({"g1": {"type": "AND", "x": 0, "y": 0}}, []),
     ({"g1": {"type": "AND", "n": 9}}, []),
     ({"g1": {"type": "AND", "n": 2}, "a": {"type": "INPUT"}}, [("a", "g1", 0)]),
     ({"a": {"type": "INPUT"}, "b": {"type": "INPUT"}, "g": {"type": "OR", "n": 2}, "y": {"type": "OUTPUT"}}, [("a", "g", 0), ("a", "g", 1), ("g", "y", 0)]),
     ({"c": {"type": "CONST", "value": 1}}, []),
     ({"a": {"type": "INPUT"}, "y": {"type": "OUTPUT"}}, [("a", "zz", 0), ("q", "y", 0), ("a", "y", 3)]),
     ({"g": {"type": "XOR", "n": 2}, "a": {"type": "INPUT"}, "y": {"type": "OUTPUT"}}, [("a", "g", 0), ("a", "g", 1), ("g", "y", 0)]),
     ({"f": {"type": "DFF", "flanco": "raro"}}, []),
     ({"g": {"type": "NOT", "od": "x"}}, []),
    ]
    for i, (el, w) in enumerate(disenos):
        run(f"drc[{i}]", lambda el=el, w=w: DRC.check_design(el, w))
        run(f"esq[{i}]", lambda el=el, w=w: ESQ.drc_esquema(el, w))
        run(f"aplanar[{i}]", lambda el=el, w=w: ESQ.aplanar(el, w))
    for i, t in enumerate(["F = A + B", "F = AB' + C", "= A", "F = A +", "A'B'+AB", "F(A,B)=Σm(1,2)", "F = A·(B"]):
        for fn in [n for n in dir(LEC) if n.startswith(("leer", "interpretar", "texto_a")) and callable(getattr(LEC, n))]:
            run(f"lec.{fn}[{i}]", lambda fn=fn, t=t: getattr(LEC, fn)(t))


def _casos_por_que(run):
    from academic_core.application import digital_calc as C
    from academic_core.application import digital_lab as L
    from academic_core.application import digital_seq as Q
    exprs = ["A'B + AB'", "F(A,B,C) = Σm(1,3,5,7)", "F(A,B,C,D) = Σm(0,2,5,7,8,10,13,15) + d(1,9)", "A+", "A·B·C + A·B'·C + A'·B·C", "F(A,B) = Πm(0)"]
    for i, t in enumerate(exprs):
        for q in ("tabla", "canonica", "karnaugh", "qm", "algebra"):
            for forma in ("sop", "pos"):
                run(f"lab.{q}.{forma}[{i}]", lambda q=q, t=t, forma=forma: L.por_que(q, t, forma))
        run(f"lab.tabla.fila1[{i}]", lambda t=t: L.por_que("tabla", t, fila=1))
    for i, (a, b) in enumerate([("A+B", "B+A"), ("A·B'", "A'B"), ("A⊕B", "AB'+A'B"), ("A+", "B")]):
        run(f"comp.eq[{i}]", lambda a=a, b=b: L.por_que_comprobacion("equivalencia", a=a, b=b))
        run(f"comp.banco[{i}]", lambda a=a, b=b: L.por_que_comprobacion("banco", a=a, referencia=b))
        run(f"comp.aser[{i}]", lambda a=a, b=b: L.por_que_comprobacion("asercion", texto_asercion=f"{a} -> {b}"))
    FSM = ["moore\nentradas: x\nsalidas: y\ninicial: A\nA 0 A 0\nA 1 B 0\nB 0 A 1\nB 1 B 1\n"]
    for t in FSM + ["x"]:
        for cod in ("binario", "gray", "one-hot"):
            for bie in ("D", "JK", "T"):
                run(f"seq[{cod}][{bie}][{len(t)}]", lambda t=t, cod=cod, bie=bie: Q.por_que(t, cod, bie))
    for c in C.CALCULADORAS:
        vals = {campo[0]: campo[3] for campo in c.campos}
        run(f"calc.{c.id}", lambda c=c, vals=vals: C.por_que(c.id, vals))


def _casos_salidas(run):
    from academic_core.application import digital_galeria as GAL
    from academic_core.application import digital_intercambio as INT
    from academic_core.application import digital_lab as LAB
    from academic_core.application.digital_informe import informe
    from academic_core.application.digital_service import (
        AnalyzerRequest,
        DigitalAnalysisService,
    )
    from academic_core.application.explain_service import (
        ExplainService,
        transition_explanation,
    )
    from academic_core.domain.digital import msi as MSI
    from academic_core.ui import textos_digital as TX
    TXM = TX.mensaje
    for ej in GAL.EJEMPLOS:
        for fmt in ("md", "tex", "html"):
            run(f"fich.informe.{ej.id}.{fmt}", lambda ej=ej, fmt=fmt: informe(GAL.ejemplo(ej.id), fmt, None, TXM))
        for fmt in ("markdown", "latex", "html"):
            run(f"fich.pasos.{ej.id}.{fmt}", lambda ej=ej, fmt=fmt: LAB.exportar_demostracion(
                LAB.preparar_paso_a_paso(GAL.ejemplo(ej.id)), fmt, "paso", TXM))
        run(f"blif.{ej.id}", lambda ej=ej: INT.blif_a_diseno(INT.diseno_a_blif(GAL.ejemplo(ej.id))).avisos)
        run(f"drc.{ej.id}", lambda ej=ej: GAL.ejemplo(ej.id).problems())
    for tipo in MSI.CATALOGO:
        run(f"msi.ayuda.{tipo}", lambda tipo=tipo: MSI.ayuda(tipo))
    svc = DigitalAnalysisService(); ex = ExplainService(None, digital=svc)
    for d in svc.demos():
        circ = svc.new_circuit(d.key)
        probes = tuple(p.probe_id for p in circ.probes())
        for delta in (False, True):
            tr = ex.capture_trace(AnalyzerRequest(d.key, probes, "0", "6"), True, delta)
            for p in probes:
                for i in range(3):
                    run(f"transicion.{d.key}.{p}.{i}.{delta}", lambda tr=tr, p=p, i=i: transition_explanation(tr, p, i))
    run("fich.informe.error", lambda: informe(GAL.ejemplo("mux2"), "pdf"))


@pytest.fixture(scope="module")
def auditoria():
    TX.TEXTOS["prueba"] = {k: f"[{v}]" for k, v in TX.ES.items()}
    TX.usar("prueba")
    try:
        a = _Auditor()
        for casos in (_casos_dominio, _casos_por_que, _casos_salidas):
            casos(a.run)
        yield a
    finally:
        TX.usar("es")
        del TX.TEXTOS["prueba"]


def test_la_auditoria_mira_lo_bastante(auditoria):
    """Que no sea vacía: miles de líneas visibles, también de ficheros y explicaciones."""
    print("\n", dict(auditoria.totales))
    assert auditoria.totales["ok"] > 25_000


@pytest.mark.parametrize("clase", MALOS)
def test_ningun_texto_visible_queda_sin_traducir(auditoria, clase):
    malos = [v for (c, _), v in auditoria.ejemplos.items() if c == clase]
    assert auditoria.totales[clase] == 0, malos[:20]
