# SPDX-License-Identifier: MIT
"""DL-12 §15.1: proyectos de Diseño Digital con versiones ligeras, sin Qt.

- **Proyecto**: nombre, asignatura y tema (ids estables validados con
  ``domain.identity``; con el repositorio académico, además, la asignatura tiene que existir
  y el tema ser suyo; vacíos si no se enlaza) y descripción.
- **Diseño**: el JSON del editor (``DigitalDesign.to_json``), revalidado con
  ``DigitalDesign.from_json`` al guardar y al abrir (un contenido que no se puede leer no se
  guarda y, si aparece en la base, abrirlo da ``ValidationError``: falla cerrado). Puede
  llevar un ejercicio ``digital-exercise/1`` asociado (``asocia_ejercicio``) para corregir el
  diseño con ``corrige``.
- **Versiones**: historial con número creciente, etiqueta, nota y sha256 del contenido.
  ``guarda`` crea una versión «manual» solo si el contenido cambió desde la última (o si
  lleva nota). ``autoguarda`` escribe siempre el estado actual (lo que se recupera tras un
  cierre inesperado) y, si cambió y pasó ``intervalo_s`` desde el último autoguardado, una
  versión «autoguardado» (se conservan las ``keep`` últimas de esa etiqueta). Al abrir una
  versión se comprueba el sha256: si no coincide, ``ValidationError``.
- **Borrar** deja antes una versión «antes de borrar»; ``recupera`` vuelve a crear el
  diseño desde su última versión y nunca pisa uno vivo.
- **Duplicar, renombrar, mover**: renombrar y mover llevan consigo todas las versiones;
  duplicar copia solo el estado actual (la copia empieza su propio historial).
- **Comparar** dos versiones (o dos diseños): diferencia estructural (elementos añadidos,
  quitados y cambiados campo a campo; cables añadidos y quitados) y, si los dos son
  combinacionales y tienen las mismas entradas y salidas por nombre, equivalencia funcional
  por tabla completa (hasta ``MAX_ENTRADAS_EQUIV`` entradas) con la primera fila que
  difiere; si alguno es secuencial (reloj ``CLK``), equivalencia de sus FSM desde el
  estado inicial con la secuencia más corta que los distingue (un combinacional es una
  máquina de Mealy de un estado). Si no se puede decidir (nombres distintos, demasiadas
  entradas o bits, DRC, latches, varios relojes) el resultado es ``sin_verificar`` con el motivo, nunca «equivalentes».

- **Otros contenidos** (``guarda_contenido``): expresiones, bancos de pruebas, FSM,
  informes y calculadoras, cada uno validado con el formato de su pestaña (ver
  :data:`TIPOS_CONTENIDO`) y guardado como texto canónico con sha256 (comprobado al abrir:
  falla cerrado). No llevan historial de versiones (solo los diseños lo tienen); se
  renombran y borran con el proyecto. ``prueba`` ejecuta un banco guardado sobre un
  diseño del proyecto (motor F8-Q); ``recalcula`` repite una calculadora guardada;
  ``guarda_informe`` guarda el informe de un diseño del proyecto.

No hace: ramas ni fusión de versiones, sincronización entre equipos, ni la UI.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital import json_seguro
from academic_core.errors import AcademicCoreError, ValidationError

ETIQUETAS = ("manual", "autoguardado", "antes de borrar", "restaurada")
#: tipo → qué es (y con qué se valida)
TIPOS_CONTENIDO = {
    "expresion": "expresiones booleanas, una por línea, «F = …» o sueltas (parser DL-0)",
    "banco_pruebas": "{entradas, salidas, csv}: vectores en CSV (testbench.leer_csv, DL-4)",
    "fsm": "diagrama de estados digital-fsm/1 (pestaña Secuencial, DL-8)",
    "informe": "{formato: md|tex|html, texto} (informes DL-10)",
    "calculadora": "{calculadora, valores}: una calculadora de DL-6 y sus campos",
}
MAX_CONTENIDO = 512 * 1024
MAX_LINEAS_EXPR = 64
_CON_NOMBRE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=(?!>)(.*)$")
MAX_NOMBRE = 120
MAX_NOTA = 2000
MAX_ENTRADAS_EQUIV = 16


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_DIGITAL_PROJECT: {msg}")


def _ahora() -> datetime:
    return datetime.now(UTC)


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _nombre(n, que: str) -> str:
    if not isinstance(n, str) or not n.strip():
        raise _bad(f"{que}: no puede estar vacío")
    n = n.strip()
    if len(n) > MAX_NOMBRE or any(not c.isprintable() for c in n):
        raise _bad(f"{que}: como mucho {MAX_NOMBRE} caracteres imprimibles")
    return n


def _nota(nota) -> str:
    if not isinstance(nota, str) or len(nota) > MAX_NOTA:
        raise _bad(f"la nota es un texto de como mucho {MAX_NOTA} caracteres")
    return nota.strip()


def _id(valor, tipo: str) -> str:
    from academic_core.domain import identity
    if valor in ("", None):
        return ""
    try:
        ok = identity.validate(valor) == tipo
    except (ValueError, TypeError):
        ok = False
    if not ok:
        raise _bad(f"{valor!r} no es un id de {tipo}")
    return valor


def _contenido(diseno) -> str:
    """JSON canónico del diseño (de ``DigitalDesign`` o de su JSON), revalidado."""
    if isinstance(diseno, DigitalDesign):
        texto = diseno.to_json()
    elif isinstance(diseno, (str, bytes)):
        texto = diseno.decode() if isinstance(diseno, bytes) else diseno
    else:
        raise _bad("el diseño es un DigitalDesign o su JSON")
    return DigitalDesign.from_json(texto).to_json()


@dataclass(frozen=True)
class Version:
    version: int
    etiqueta: str
    nota: str
    creado: str
    sha: str


@dataclass(frozen=True)
class Comparacion:
    elementos_anadidos: tuple[str, ...]
    elementos_quitados: tuple[str, ...]
    elementos_cambiados: tuple[tuple[str, tuple[str, ...]], ...]   # (id, campos)
    cables_anadidos: tuple[tuple, ...]
    cables_quitados: tuple[tuple, ...]
    funcional: str                       # "equivalentes" | "distintos" | "sin_verificar"
    motivo: str = ""                     # por qué sin_verificar
    contraejemplo: tuple = ()            # ((entrada, valor)...), ((salida, a, b)...)
    metodo: str = ""                     # cómo se decidió la equivalencia

    @property
    def iguales(self) -> bool:
        return not (self.elementos_anadidos or self.elementos_quitados or
                    self.elementos_cambiados or self.cables_anadidos or self.cables_quitados)


def _funcion(d: DigitalDesign):
    """(nombres de entrada, {salida: expresión}) o ``ValidationError`` con el motivo."""
    from academic_core.domain.digital.circuit_expr import design_to_exprs
    if d.es_secuencial():
        raise _bad("el diseño es secuencial")
    f = design_to_exprs(*d.datos_planos())
    return tuple(v for _i, v in f.variables), {s: f.exprs[s] for s in f.salidas}


def _fsm_de(d: DigitalDesign):
    """FSM de un diseño para compararlo con uno secuencial. Secuencial: ``fsm_de_esquema``
    (simulándolo). Combinacional: una máquina de Mealy de **un solo estado** cuya salida
    en cada paso es la función del diseño (``design_to_exprs``, tabla completa hasta
    ``MAX_ENTRADAS_EQUIV`` entradas). Entradas y salidas por id de elemento, en orden, como
    ``fsm_de_esquema``, para que se emparejen igual."""
    from academic_core.application.digital_seq import fsm_de_esquema
    from academic_core.domain.digital.boolean.expr import evaluate
    from academic_core.domain.digital.circuit_expr import design_to_exprs
    from academic_core.domain.digital.seq import fsm as F
    if d.es_secuencial():
        return fsm_de_esquema(d)
    f = design_to_exprs(*d.datos_planos())
    var = dict(f.variables)                        # id de entrada → variable
    entradas = sorted(var)
    salidas = sorted(f.salidas)
    if len(entradas) > MAX_ENTRADAS_EQUIV:
        raise _bad(f"más de {MAX_ENTRADAS_EQUIV} entradas")
    n = len(entradas)
    filas = []
    for c in range(1 << n):
        env = {var[x]: (c >> (n - 1 - k)) & 1 for k, x in enumerate(entradas)}
        filas.append("".join(str(int(evaluate(f.exprs[s], env))) for s in salidas))
    return F.desde_tabla("mealy", entradas, salidas, ["C"], "C", {"C": ["C"] * (1 << n)},
                         {"C": filas})


def _equivalencia_secuencial(a: DigitalDesign, b: DigitalDesign) -> tuple[str, str, tuple]:
    """Dos esquemas con biestables y reloj ``CLK``: FSM de cada uno simulándolo
    (``fsm_de_esquema``, desde el estado inicial) y secuencia más corta que los distingue
    (``fsm.distinguir``, que comprueba su respuesta). Contraejemplo: la secuencia de
    entradas y las salidas paso a paso de cada diseño."""
    from academic_core.application.digital_ejercicios_seq import _traza
    from academic_core.domain.digital.seq.fsm import distinguir
    try:
        ma, mb = _fsm_de(a), _fsm_de(b)
    except AcademicCoreError as e:          # también INVALID_CYCLE del motor (bucles)
        return "sin_verificar", str(e).split(": ", 1)[-1], ()
    if list(ma.entradas) != list(mb.entradas):
        return "sin_verificar", "las entradas no se llaman igual en los dos diseños", ()
    if list(ma.salidas) != list(mb.salidas):
        return "sin_verificar", "las salidas no se llaman igual en los dos diseños", ()
    seq = distinguir(ma, mb)
    if seq is None:
        return "equivalentes", "", ()
    ne = len(ma.entradas)
    texto = " ".join(format(c, f"0{ne}b") if ne else "·" for c in seq) or "(arranque)"
    mixto = ma.tipo != mb.tipo
    ta = _traza(ma, seq, list(ma.salidas), None, mixto)
    tb = _traza(mb, seq, list(mb.salidas), None, mixto)
    return "distintos", "", ((("secuencia", texto),),
                             (("salidas paso a paso", ",".join(ta), ",".join(tb)),))


def _equivalencia(a: DigitalDesign, b: DigitalDesign) -> tuple[str, str, tuple]:
    from academic_core.domain.digital.boolean.expr import evaluate
    sa, sb = a.es_secuencial(), b.es_secuencial()
    if sa or sb:            # dos secuenciales, o uno secuencial frente a uno combinacional
        return _equivalencia_secuencial(a, b)
    try:
        va, fa = _funcion(a)
        vb, fb = _funcion(b)
    except ValidationError as e:
        return "sin_verificar", str(e).split(": ", 1)[-1], ()
    if set(va) != set(vb) or len(set(va)) != len(va):
        return "sin_verificar", "las entradas no se llaman igual en los dos diseños", ()
    if set(fa) != set(fb):
        return "sin_verificar", "las salidas no se llaman igual en los dos diseños", ()
    if len(va) > MAX_ENTRADAS_EQUIV:
        return "sin_verificar", f"más de {MAX_ENTRADAS_EQUIV} entradas", ()
    nombres = sorted(va)
    n = len(nombres)
    for fila in range(1 << n):
        env = {v: (fila >> (n - 1 - k)) & 1 for k, v in enumerate(nombres)}
        dif = tuple((s, evaluate(fa[s], env), evaluate(fb[s], env)) for s in sorted(fa)
                    if evaluate(fa[s], env) != evaluate(fb[s], env))
        if dif:
            return "distintos", "", (tuple(env.items()), dif)
    return "equivalentes", "", ()


def compara_disenos(a: DigitalDesign, b: DigitalDesign) -> Comparacion:
    ea, eb = a.elements, b.elements
    cambiados = []
    for k in sorted(set(ea) & set(eb)):
        campos = tuple(sorted(c for c in set(ea[k]) | set(eb[k])
                              if ea[k].get(c) != eb[k].get(c)))
        if campos:
            cambiados.append((k, campos))
    wa, wb = {tuple(w) for w in a.wires}, {tuple(w) for w in b.wires}
    funcional, motivo, cx = _equivalencia(a, b)
    metodo = "" if funcional == "sin_verificar" else (
        "FSM desde el estado inicial" if a.es_secuencial() or b.es_secuencial()
        else "tabla completa")
    return Comparacion(tuple(sorted(set(eb) - set(ea))), tuple(sorted(set(ea) - set(eb))),
                       tuple(cambiados), tuple(sorted(wb - wa)), tuple(sorted(wa - wb)),
                       funcional, motivo, cx, metodo)


def _contenido_tipado(tipo: str, valor) -> str:
    """Valida ``valor`` según ``tipo`` y devuelve su texto canónico (falla cerrado)."""
    if tipo not in TIPOS_CONTENIDO:
        raise _bad(f"tipo de contenido desconocido «{tipo}»: {', '.join(TIPOS_CONTENIDO)}")
    if tipo == "expresion":
        from academic_core.domain.digital.boolean.parse import parse_expr
        if not isinstance(valor, str):
            raise _bad("las expresiones van como texto")
        lineas = [x.strip() for x in valor.strip().splitlines() if x.strip()]
        if not lineas or len(lineas) > MAX_LINEAS_EXPR:
            raise _bad(f"de 1 a {MAX_LINEAS_EXPR} expresiones")
        nombres = set()
        for x in lineas:
            m = _CON_NOMBRE.match(x)               # «F = …» («=>» es la implicación)
            nombre, expr = (m.group(1), m.group(2)) if m else ("", x)
            if nombre:
                if nombre in nombres:
                    raise _bad(f"salida repetida: «{nombre}»")
                nombres.add(nombre)
            parse_expr(expr)                       # BoolParseError es ValidationError
        texto = "\n".join(lineas)
    elif tipo == "fsm":
        from academic_core.application.digital_seq import Diagrama
        t = valor.a_json() if hasattr(valor, "a_json") else \
            valor if isinstance(valor, str) else json.dumps(valor)
        texto = Diagrama.desde_json(t).a_json()
    else:
        if not isinstance(valor, dict):
            raise _bad(f"el contenido «{tipo}» es un objeto")
        if tipo == "banco_pruebas":
            from academic_core.domain.digital.testbench import leer_csv
            if set(valor) != {"entradas", "salidas", "csv"}:
                raise _bad("el banco de pruebas es {entradas, salidas, csv}")
            ent, sal, csv = valor["entradas"], valor["salidas"], valor["csv"]
            if not (isinstance(ent, list) and isinstance(sal, list) and isinstance(csv, str)
                    and ent and all(isinstance(x, str) and x for x in ent + sal)
                    and len(set(ent + sal)) == len(ent) + len(sal)):
                raise _bad("entradas y salidas: listas de nombres distintos; csv: texto")
            leer_csv(csv, ent, sal)
            canon = {"entradas": ent, "salidas": sal, "csv": csv.strip()}
        elif tipo == "informe":
            from academic_core.application.digital_informe import FORMATOS
            if set(valor) != {"formato", "texto"} or valor["formato"] not in FORMATOS \
                    or not isinstance(valor["texto"], str) or not valor["texto"].strip():
                raise _bad(f"el informe es {{formato: {'|'.join(FORMATOS)}, texto}}")
            canon = dict(valor)
        else:                                       # calculadora
            from academic_core.application.digital_calc import calculadora
            if set(valor) != {"calculadora", "valores"} or \
                    not isinstance(valor["valores"], dict):
                raise _bad("la calculadora es {calculadora, valores}")
            try:
                c = calculadora(str(valor["calculadora"]))
            except ValueError as e:
                raise _bad(str(e)) from None
            claves = {campo[0] for campo in c.campos}
            for k, v in valor["valores"].items():
                if k not in claves:
                    raise _bad(f"la calculadora {c.id} no tiene el campo «{k}»")
                if not isinstance(v, (str, int, bool)):
                    raise _bad(f"valor no admitido en «{k}»")
            canon = {"calculadora": c.id, "valores": dict(valor["valores"])}
        texto = json.dumps(canon, sort_keys=True, ensure_ascii=False)
    if len(texto) > MAX_CONTENIDO:
        raise _bad(f"el contenido pasa de {MAX_CONTENIDO} caracteres")
    return texto


def _valor_de(tipo: str, texto: str):
    if tipo == "expresion":
        return texto
    if tipo == "fsm":
        from academic_core.application.digital_seq import Diagrama
        return Diagrama.desde_json(texto)
    return json_seguro.cargar(texto)


class DigitalProjectsService:
    def __init__(self, repo, academic=None):
        """``academic``: el ``AcademicRepository`` (opcional). Con él, el enlace exige que la
        asignatura exista y que el tema sea de esa asignatura; sin él solo se valida la
        forma de los ids."""
        self.repo = repo
        self.academic = academic

    def _enlace(self, subject_id, topic_id) -> tuple[str, str]:
        s, t = _id(subject_id, "subject"), _id(topic_id, "topic")
        if t and not s:
            raise _bad("un tema se enlaza junto con su asignatura")
        if self.academic is not None and s:
            if self.academic.get_subject(s) is None:
                raise _bad(f"no existe la asignatura {s}")
            if t and t not in {x.stable_id for x in self.academic.topics_of(s)}:
                raise _bad(f"el tema {t} no es de la asignatura {s}")
        return s, t

    # -- proyectos ------------------------------------------------------------------------
    def crea_proyecto(self, name: str, *, subject_id: str = "", topic_id: str = "",
                      description: str = "") -> str:
        name = _nombre(name, "nombre del proyecto")
        if self.repo.get_project(name) is not None:
            raise _bad(f"el proyecto ya existe: {name}")
        s, tp = self._enlace(subject_id, topic_id)
        self.repo.put_project(name, s, tp, _nota(description), _ahora().isoformat())
        return name

    def proyectos(self) -> list[dict]:
        return self.repo.projects()

    def _proyecto(self, name: str) -> dict:
        p = self.repo.get_project(name)
        if p is None:
            raise _bad(f"no existe el proyecto {name}")
        return p

    def enlaza(self, project: str, *, subject_id: str = "", topic_id: str = "") -> None:
        """Asocia (o desasocia, con "") el proyecto a una asignatura y un tema."""
        p = self._proyecto(project)
        s, tp = self._enlace(subject_id, topic_id)
        self.repo.update_project(project, s, tp, p["description"])

    def renombra_proyecto(self, project: str, new_name: str) -> str:
        new_name = _nombre(new_name, "nombre del proyecto")
        self._proyecto(project)
        if new_name != project:
            if self.repo.get_project(new_name) is not None:
                raise _bad(f"el proyecto ya existe: {new_name}")
            self.repo.rename_project(project, new_name)
        return new_name

    def borra_proyecto(self, project: str) -> None:
        """Solo un proyecto sin diseños vivos (los borrados y su historial se van con él)."""
        self._proyecto(project)
        if self.repo.designs_of(project) or self.repo.items_of(project):
            raise _bad(f"el proyecto {project} tiene diseños o contenidos; bórralos o "
                       "muévelos antes")
        self.repo.delete_project(project)

    def disenos(self, project: str) -> list[str]:
        self._proyecto(project)
        return self.repo.designs_of(project)

    # -- guardar y abrir ------------------------------------------------------------------
    def _fila(self, project: str, name: str) -> dict:
        f = self.repo.get_design(project, name)
        if f is None:
            raise _bad(f"no existe el diseño {name} en {project}")
        return f

    def guarda(self, project: str, name: str, diseno, *, nota: str = "") -> int | None:
        """Guarda el diseño; versión «manual» nueva si cambió o si lleva nota."""
        self._proyecto(project)
        name = _nombre(name, "nombre del diseño")
        texto, nota = _contenido(diseno), _nota(nota)
        previa = self.repo.versions(project, name)
        cambia = not previa or previa[0]["sha"] != _sha(texto)
        fila = self.repo.get_design(project, name)
        ahora = _ahora().isoformat()
        version = {"sha": _sha(texto), "etiqueta": "manual", "nota": nota, "creado": ahora} \
            if cambia or nota else None
        return self.repo.put_design(project, name, texto, fila["ejercicio"] if fila else "",
                                    ahora, version)

    def autoguarda(self, project: str, name: str, diseno, *, ahora: datetime | None = None,
                   intervalo_s: int = 60, keep: int = 20) -> int | None:
        self._proyecto(project)
        name = _nombre(name, "nombre del diseño")
        texto = _contenido(diseno)
        ahora = ahora or _ahora()
        fila = self.repo.get_design(project, name)
        versiones = self.repo.versions(project, name)
        version = None
        if not versiones or versiones[0]["sha"] != _sha(texto):
            autos = [v for v in versiones if v["etiqueta"] == "autoguardado"]
            reciente = False
            if autos:
                try:
                    previa = datetime.fromisoformat(autos[0]["creado"])
                    if previa.tzinfo is None:
                        previa = previa.replace(tzinfo=UTC)
                    reciente = 0 <= (ahora - previa).total_seconds() < intervalo_s
                except ValueError:
                    reciente = False                       # marca rota: se guarda
            if not reciente:
                version = {"sha": _sha(texto), "etiqueta": "autoguardado", "nota": "",
                           "creado": ahora.isoformat()}
        n = self.repo.put_design(project, name, texto, fila["ejercicio"] if fila else "",
                                 ahora.isoformat(), version)
        if n is not None:
            self.repo.prune(project, name, "autoguardado", keep)
        return n

    def abre(self, project: str, name: str) -> DigitalDesign:
        return DigitalDesign.from_json(self._fila(project, name)["contenido"])

    # -- versiones ------------------------------------------------------------------------
    def versiones(self, project: str, name: str) -> list[Version]:
        return [Version(v["version"], v["etiqueta"], v["nota"], v["creado"], v["sha"])
                for v in self.repo.versions(project, name)]

    def _version(self, project: str, name: str, n: int) -> str:
        v = self.repo.version(project, name, n)
        if v is None:
            raise _bad(f"no existe la versión {n} de {name}")
        if _sha(v["contenido"]) != v["sha"]:
            raise _bad(f"la versión {n} de {name} está alterada (sha256 distinto)")
        return v["contenido"]

    def abre_version(self, project: str, name: str, n: int) -> DigitalDesign:
        return DigitalDesign.from_json(self._version(project, name, n))

    def anota(self, project: str, name: str, nota: str) -> int:
        """Versión «manual» del estado actual con una nota (aunque no haya cambios)."""
        texto = self._fila(project, name)["contenido"]
        return self.repo.add_version(project, name, texto, sha=_sha(texto), etiqueta="manual",
                                     nota=_nota(nota), creado=_ahora().isoformat())

    def restaura(self, project: str, name: str, n: int) -> int:
        """El estado actual pasa a ser la versión ``n``; queda como versión nueva
        «restaurada» (el historial no se reescribe)."""
        fila = self._fila(project, name)
        texto = DigitalDesign.from_json(self._version(project, name, n)).to_json()
        return self.repo.put_design(project, name, texto, fila["ejercicio"],
                                    _ahora().isoformat(),
                                    {"sha": _sha(texto), "etiqueta": "restaurada",
                                     "nota": f"desde la versión {n}",
                                     "creado": _ahora().isoformat()})

    def compara(self, project: str, name: str, a: int, b: int | None = None) -> Comparacion:
        """Versión ``a`` frente a la ``b`` (o frente al estado actual si ``b`` es None)."""
        da = self.abre_version(project, name, a)
        db = self.abre(project, name) if b is None else self.abre_version(project, name, b)
        return compara_disenos(da, db)

    # -- borrar y recuperar ---------------------------------------------------------------
    def borra(self, project: str, name: str) -> int:
        texto = self._fila(project, name)["contenido"]
        return self.repo.delete_design(project, name, texto, sha=_sha(texto),
                                       etiqueta="antes de borrar", nota="",
                                       creado=_ahora().isoformat())

    def borrados_recuperables(self, project: str) -> list[str]:
        return self.repo.deleted_with_versions(project)

    def recupera(self, project: str, name: str) -> DigitalDesign:
        if self.repo.get_design(project, name) is not None:
            raise _bad(f"el diseño ya existe: {name}")
        versiones = self.repo.versions(project, name)
        if not versiones:
            raise _bad(f"no hay versiones de {name}")
        texto = self._version(project, name, versiones[0]["version"])
        self.repo.put_design(project, name, texto, "", _ahora().isoformat())
        return DigitalDesign.from_json(texto)

    # -- duplicar, renombrar, mover -------------------------------------------------------
    def duplica(self, project: str, name: str, new_name: str,
                to_project: str | None = None) -> str:
        new_name = _nombre(new_name, "nombre del diseño")
        destino = project if to_project is None else to_project
        fila = self._fila(project, name)
        self._proyecto(destino)
        if self.repo.get_design(destino, new_name) is not None:
            raise _bad(f"el diseño ya existe: {new_name}")
        d = DigitalDesign.from_json(fila["contenido"])
        d.name = new_name[:64]
        texto = d.to_json()
        self.repo.put_design(destino, new_name, texto, fila["ejercicio"], _ahora().isoformat(),
                             {"sha": _sha(texto), "etiqueta": "manual",
                              "nota": f"copia de {project}/{name}",
                              "creado": _ahora().isoformat()})
        return new_name

    def renombra(self, project: str, name: str, new_name: str) -> str:
        new_name = _nombre(new_name, "nombre del diseño")
        self._fila(project, name)
        if new_name != name:
            if self.repo.get_design(project, new_name) is not None or \
                    self.repo.versions(project, new_name):
                raise _bad(f"el nombre {new_name} ya está usado (o tiene historial)")
            self.repo.relocate(project, name, project, new_name)
        return new_name

    def mueve(self, project: str, name: str, to_project: str) -> None:
        self._fila(project, name)
        self._proyecto(to_project)
        if to_project == project:
            return
        if self.repo.get_design(to_project, name) is not None or \
                self.repo.versions(to_project, name):
            raise _bad(f"{to_project} ya tiene un diseño (o historial) llamado {name}")
        self.repo.relocate(project, name, to_project, name)

    # -- ejercicio asociado ---------------------------------------------------------------
    def asocia_ejercicio(self, project: str, name: str, crudo: dict | None) -> None:
        """Asocia al diseño un ejercicio de entrega «circuito» (``digital-exercise/1`` o
        ``digital-seq-exercise/1``, validado); ``None`` lo quita."""
        from academic_core.application.digital_ejercicios import DigitalExercisesService
        fila = self._fila(project, name)
        texto = ""
        if crudo is not None:
            ej = DigitalExercisesService().carga(crudo)      # combinacional o secuencial
            if ej.entrega != "circuito":
                raise _bad("solo se asocian ejercicios que se entregan como circuito")
            texto = json.dumps(crudo, sort_keys=True, ensure_ascii=False)
        self.repo.put_design(project, name, fila["contenido"], texto, fila["modificado"])

    def ejercicio(self, project: str, name: str) -> dict | None:
        t = self._fila(project, name)["ejercicio"]
        return json.loads(t) if t else None

    def corrige(self, project: str, name: str) -> dict:
        from academic_core.application.digital_ejercicios import DigitalExercisesService
        crudo = self.ejercicio(project, name)
        if crudo is None:
            raise _bad(f"el diseño {name} no tiene un ejercicio asociado")
        return DigitalExercisesService().corrige(crudo, self._fila(project, name)["contenido"])

    # -- otros contenidos -----------------------------------------------------------------
    def guarda_contenido(self, project: str, tipo: str, name: str, valor) -> str:
        """Guarda (o sustituye) un contenido; devuelve su sha256."""
        self._proyecto(project)
        name = _nombre(name, "nombre del contenido")
        texto = _contenido_tipado(tipo, valor)
        self.repo.put_item(project, tipo, name, texto, _sha(texto), _ahora().isoformat())
        return _sha(texto)

    def contenidos(self, project: str) -> list[tuple[str, str]]:
        """(tipo, nombre), por tipo y nombre."""
        self._proyecto(project)
        return [(r["tipo"], r["name"]) for r in self.repo.items_of(project)]

    def abre_contenido(self, project: str, tipo: str, name: str):
        """El contenido: texto (expresión), ``Diagrama`` (fsm) o dict (los demás)."""
        f = self.repo.get_item(project, tipo, name)
        if f is None:
            raise _bad(f"no existe el contenido {tipo} «{name}» en {project}")
        if _sha(f["contenido"]) != f["sha"]:
            raise _bad(f"el contenido {tipo} «{name}» está alterado (sha256 distinto)")
        if _contenido_tipado(tipo, _valor_de(tipo, f["contenido"])) != f["contenido"]:
            raise _bad(f"el contenido {tipo} «{name}» no es canónico")
        return _valor_de(tipo, f["contenido"])

    def borra_contenido(self, project: str, tipo: str, name: str) -> None:
        if self.repo.get_item(project, tipo, name) is None:
            raise _bad(f"no existe el contenido {tipo} «{name}» en {project}")
        self.repo.delete_item(project, tipo, name)

    def prueba(self, project: str, banco: str, diseno: str):
        """Ejecuta el banco guardado sobre un diseño del proyecto (motor F8-Q)."""
        from academic_core.domain.digital.testbench import ejecutar_diseno, leer_csv
        b = self.abre_contenido(project, "banco_pruebas", banco)
        d = self.abre(project, diseno)
        return ejecutar_diseno(d.elements, d.wires,
                               leer_csv(b["csv"], b["entradas"], b["salidas"]))

    def recalcula(self, project: str, name: str, diseno: str | None = None):
        """Repite la calculadora guardada (con un diseño del proyecto si la necesita)."""
        from academic_core.application.digital_calc import calculadora, calcular
        c = self.abre_contenido(project, "calculadora", name)
        d = self.abre(project, diseno) if diseno and \
            calculadora(c["calculadora"]).circuito else None
        return calcular(c["calculadora"], c["valores"], d)

    def guarda_informe(self, project: str, diseno: str, formato: str = "md",
                       name: str | None = None) -> str:
        from academic_core.application.digital_informe import informe
        texto = informe(self.abre(project, diseno), formato)
        n = name or f"{diseno}.{formato}"
        self.guarda_contenido(project, "informe", n, {"formato": formato, "texto": texto})
        return n


def servicio(db, academic=None) -> DigitalProjectsService:
    """El servicio con su repositorio SQLite (la UI no importa infraestructura)."""
    from academic_core.infrastructure.digital_store import DigitalProjectsRepository
    return DigitalProjectsService(DigitalProjectsRepository(db), academic)
