# SPDX-License-Identifier: MIT
"""CI-14 (§16.3): lo que un paso de la traza dibuja sobre el esquema, como **capas**.

«Cada paso resalta los componentes y nodos implicados con capas, y muestra sustituciones
(«C₁ → cortocircuito en media banda…»).» Este módulo lee **solo el texto del paso** (no recalcula) y
devuelve:

- ``roles``: ``ref → "focus"`` (el paso lo cita) o ``"removed"`` (el paso lo anula o lo sustituye);
  son los roles que ya pinta la capa L5 del lienzo;
- ``sustituciones``: ``ref → texto`` («→ cortocircuito (0 V)»), que la capa L5 escribe junto a la
  pieza;
- los nodos que el paso nombra (en el campo de nombre heredado del modelo de datos);
- ``hipotesis``: las hipótesis del paso, para la capa L7.

Qué reconoce (frases que escriben los solvers del laboratorio; si un solver lo dice con otras
palabras, **no** se dibuja nada, no se adivina):

- superposición: «``X`` se anula: 0 V es un cortocircuito» / «0 A es un circuito abierto»;
- Thévenin/Norton: «fuentes independientes anuladas» (todas las V y las I independientes);
- pequeña señal: «fuentes DC a tierra AC» (fuentes V independientes) y «condensadores … en
  cortocircuito» (todos los C);
- «``X`` en cortocircuito» / «``X`` en abierto» con la referencia de la pieza delante.

Las fuentes dependientes (E, F, G, H) **nunca** se anulan («dependientes conservadas»).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CORTO_V = "→ cortocircuito (0 V)"
ABIERTO_I = "→ abierto (0 A)"
TIERRA_AC = "→ tierra AC"
CORTO_SENAL = "→ cortocircuito en señal"
CORTO = "→ cortocircuito"
ABIERTO = "→ abierto"
DIODO_ON = "→ conduce (ON)"
DIODO_OFF = "→ corte (OFF)"
IMP_C_S = "→ 1/(s·C)"
IMP_L_S = "→ s·L"
MAX_TEXTO = 20_000


@dataclass(frozen=True)
class CapasPaso:
    roles: dict = field(default_factory=dict)
    sustituciones: dict = field(default_factory=dict)
    nudos: tuple = ()
    hipotesis: tuple = ()

    def como_dict(self) -> dict:
        return {"roles": dict(self.roles), "sustituciones": dict(self.sustituciones),
                "nudos": list(self.nudos), "hipotesis": list(self.hipotesis)}


def _tipo(ref: str, tipos) -> str:
    t = (tipos or {}).get(ref)
    return (t or ref[:1]).upper()


def capas_de_paso(paso, referencias, nudos, tipos=None) -> CapasPaso:
    """Capas del paso ``paso`` (``PasoE``) sobre un esquema con esas ``referencias`` y esos nodos.
    ``tipos``: ``ref → letra SPICE`` (``V``, ``I``, ``C``…); sin él se usa la primera letra de la
    referencia. Solo coincidencias de palabra exactas (``R1`` no encaja con ``R10``)."""
    from academic_core.domain.circuits.tutor.explicable import elementos_citados
    refs = [str(r) for r in referencias]
    texto = " ".join((paso.regla, paso.antes, paso.despues, paso.sustitucion, paso.motivo,
                      paso.comprobacion))[:MAX_TEXTO]
    citados, nets = elementos_citados(paso, refs, nudos)
    subs: dict = {}
    for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9_]*) se anula: 0 V es un cortocircuito", texto):
        if m.group(1) in refs:
            subs[m.group(1)] = CORTO_V
    for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9_]*) se anula: 0 A es un circuito abierto", texto):
        if m.group(1) in refs:
            subs[m.group(1)] = ABIERTO_I
    bajo = texto.lower()
    if "fuentes independientes anuladas" in bajo or "anular fuentes independientes" in bajo or "red pasivada" in bajo:
        for r in refs:
            t = _tipo(r, tipos)
            if t == "V":
                subs.setdefault(r, CORTO_V)
            elif t == "I":
                subs.setdefault(r, ABIERTO_I)
    if "fuentes dc a tierra ac" in bajo:
        for r in refs:
            if _tipo(r, tipos) == "V":
                subs.setdefault(r, TIERRA_AC)
    if re.search(r"condensadores[^.;]{0,60}(en circuito abierto|abiertos?)", bajo):
        for r in refs:
            if _tipo(r, tipos) == "C":
                subs.setdefault(r, ABIERTO)
    if re.search(r"condensadores(?![^.;]{0,80}\bbobinas\b)[^.;]{0,80}en cortocircuito", bajo):
        for r in refs:
            if _tipo(r, tipos) == "C":
                subs.setdefault(r, CORTO_SENAL)
    if re.search(r"bobinas[^.;]{0,60}en cortocircuito", bajo):
        for r in refs:
            if _tipo(r, tipos) == "L":
                subs.setdefault(r, CORTO)
    for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9_]*) en (cortocircuito|abierto|circuito abierto)\b", texto):
        if m.group(1) in refs:
            subs.setdefault(m.group(1), CORTO if m.group(2) == "cortocircuito" else ABIERTO)
    # Estados a tramos de diodos y BJT (OFF/CORTE -> removed; ON/ACTIVA/SATURACION -> focus con etiqueta)
    etiquetas_activas: dict = {}
    for m in re.finditer(r"\b(D[A-Za-z0-9_]*)\b[^.;,]{0,30}?\b(OFF|CORTE|ON|conduce)\b", texto):
        ref = m.group(1)
        est = m.group(2).upper()
        if ref in refs:
            if est in ("OFF", "CORTE"):
                subs.setdefault(ref, DIODO_OFF)
            else:
                etiquetas_activas.setdefault(ref, DIODO_ON)
    for m in re.finditer(r"\b(Q[A-Za-z0-9_]*)\b[^.;,]{0,30}?\b(CORTE|ACTIVA|SATURACION|SATURACIÓN)\b", texto):
        ref = m.group(1)
        est = m.group(2).upper()
        if ref in refs:
            if est == "CORTE":
                subs.setdefault(ref, "→ corte")
            elif est == "ACTIVA":
                etiquetas_activas.setdefault(ref, "→ activa")
            else:
                etiquetas_activas.setdefault(ref, "→ saturación")
    # Impedancias en Laplace (s)
    for m in re.finditer(r"\b(C[A-Za-z0-9_]*)\b\s*→\s*1/\(s", texto):
        if m.group(1) in refs:
            etiquetas_activas.setdefault(m.group(1), IMP_C_S)
    for m in re.finditer(r"\b(L[A-Za-z0-9_]*)\b\s*→\s*s\s*\*?", texto):
        if m.group(1) in refs:
            etiquetas_activas.setdefault(m.group(1), IMP_L_S)
    roles = {r: "focus" for r in citados}
    roles.update({r: "focus" for r in etiquetas_activas})
    roles.update({r: "removed" for r in subs})
    todas_subs = {**etiquetas_activas, **subs}
    marca = {"CONFIRMADA": "✔", "REFUTADA": "✘ ⚠"}
    hip = tuple(f"{marca.get(str(e).upper(), '⚠ supuesta:')} {h}"
                for h, e in getattr(paso, "hipotesis", ()))
    return CapasPaso(roles, todas_subs, tuple(nets), hip)
