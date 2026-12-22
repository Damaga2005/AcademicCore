"""Modelos AE-8/AP-8 de radiaci\u00f3n atrapada: tablas oficiales y su interpolaci\u00f3n.

Las cuatro tablas `.asc` de `data/aep8/` (AE-8/AP-8 en m\u00e1ximo/minimo solar)
son la redistribuci\u00f3n, con su licencia BSD-3 en `LICENSE.radbelt.txt`, del
repositorio `jacobwilliams/radbelt`, cuyos datos proceden del archivo
GSFC/ModelWeb de la NASA (conjunto NSSDC PT-11B, Vette et al.; c\u00f3digo original
presuntamente de dominio p\u00fablico). La interpolaci\u00f3n TRARA1/TRARA2 se
translitera fielmente de `trmfun.f90` de ese repositorio (a su vez basado en
`trmfun.for` de 1987): flujo integral log10 interpolado primero en (L, B/B0)
por submapa de energ\u00eda y despu\u00e9s lineal en energ\u00eda entre mapas, con el
tratamiento especial del Fortran cuando el flujo del mapa superior es cero.
Entrada/salida en float (como el c\u00f3digo de referencia); fuera del rango de
energ\u00eda de la tabla se falla cerrado (UNSUPPORTED), sin extrapolar.
"""

from __future__ import annotations

import math
from decimal import Decimal
from functools import lru_cache
from importlib import resources

from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _f, _fail, _pos

_DATA_DIR = resources.files(__package__) / "data" / "aep8"  # datos del paquete
_FILES = {
    ("electron", "min"): "ae8min.asc",
    ("electron", "max"): "ae8max.asc",
    ("proton", "min"): "ap8min.asc",
    ("proton", "max"): "ap8max.asc",
}


class _Trara2:
    """Transliteraci\u00f3n de trara2 (task1..task7) de trmfun.f90.

    `mapa` es 1-based (dummy en el \u00edndice 0), como en Fortran."""

    def __init__(self, mapa, il, ib, fistep):
        self.map = mapa
        self.il = il
        self.ib = ib
        self.fistep = fistep
        self.result = 0.0
        self.fnl = 0.0
        self.fnb = 0.0
        self.itime = 0
        self.i1 = 0
        self.i2 = 0
        self.j1 = 0
        self.j2 = 0
        self.l1 = 0
        self.l2 = 0
        self.kt = 0
        self.dfl = 0.0
        self.fincr1 = 0.0
        self.fincr2 = 0.0
        self.fkb = 0.0
        self.fkb1 = 0.0
        self.fkb2 = 0.0
        self.fkbj1 = 0.0
        self.fkbj2 = 0.0
        self.fkbm = 0.0
        self.flog = 0.0
        self.flog1 = 0.0
        self.flog2 = 0.0
        self.flogm = 0.0
        self.sl1 = 0.0
        self.sl2 = 0.0

    def run(self):
        self._task1()
        return self.result

    def _task1(self):
        self.fnl = float(self.il)
        self.fnb = float(self.ib)
        self.itime = 0
        self.i2 = 0
        m = self.map
        while True:
            self.l2 = m[self.i2 + 1]
            if m[self.i2 + 2] <= self.il:
                self.i1 = self.i2
                self.l1 = self.l2
                self.i2 = self.i2 + self.l2
            elif self.l1 < 4 and self.l2 < 4:
                self.result = 0.0
                return True
            else:
                if m[self.i2 + 3] <= m[self.i1 + 3]:
                    break
                return self._task3()
        return self._task2()

    def _task2(self):
        self.i1, self.i2 = self.i2, self.i1
        self.l1, self.l2 = self.l2, self.l1
        return self._task3()

    def _task3(self):
        m = self.map
        fll1 = m[self.i1 + 2]
        fll2 = m[self.i2 + 2]
        self.dfl = (self.fnl - fll1) / (fll2 - fll1)
        self.flog1 = float(m[self.i1 + 3])
        self.flog2 = float(m[self.i2 + 3])
        self.fkb1 = 0.0
        self.fkb2 = 0.0
        if self.l1 >= 4:
            check = True
            broke = False
            for j2 in range(4, self.l2 + 1):
                self.j2 = j2
                fincr2 = float(m[self.i2 + j2])
                self.fincr2 = fincr2
                if self.fkb2 + fincr2 > self.fnb:
                    check = False
                    broke = True
                    break
                self.fkb2 += fincr2
                self.flog2 -= self.fistep
            if not broke:
                self.j2 = self.l2 + 1
            if check:
                self.itime += 1
                if self.itime == 1:
                    return self._task2()
                self.result = 0.0
                return True
            if self.itime != 1:
                if self.j2 == 4:
                    return self._task4()
                self.sl2 = self.flog2 / self.fkb2
                check = True
                for j1 in range(4, self.l1 + 1):
                    self.j1 = j1
                    fincr1 = float(m[self.i1 + j1])
                    self.fincr1 = fincr1
                    self.fkb1 += fincr1
                    self.flog1 -= self.fistep
                    self.fkbj1 = ((self.flog1 / self.fistep) * fincr1 + self.fkb1) / ((fincr1 / self.fistep) * self.sl2 + 1.0)
                    if self.fkbj1 <= self.fkb1:
                        check = False
                        break
                if check and self.fkbj1 <= self.fkb2:
                    self.result = 0.0
                    return True
                if self.fkbj1 <= self.fkb2:
                    self.fkbm = self.fkbj1 + (self.fkb2 - self.fkbj1) * self.dfl
                    self.flogm = self.fkbm * self.sl2
                    self.flog2 -= self.fistep
                    self.fkb2 += self.fincr2
                    self.sl1 = self.flog1 / self.fkb1
                    self.sl2 = self.flog2 / self.fkb2
                    return self._task5()
                self.fkb1 = 0.0
            self.fkb2 = 0.0
        self.j2 = 4
        self.fincr2 = float(m[self.i2 + self.j2])
        self.flog2 = float(m[self.i2 + 3])
        self.flog1 = float(m[self.i1 + 3])
        return self._task4()

    def _task4(self):
        m = self.map
        self.flogm = self.flog1 + (self.flog2 - self.flog1) * self.dfl
        self.fkbm = 0.0
        self.fkb2 += self.fincr2
        self.flog2 -= self.fistep
        self.sl2 = self.flog2 / self.fkb2
        if self.l1 < 4:
            self.fincr1 = 0.0
            self.sl1 = -900000.0
            return self._task6()
        self.j1 = 4
        self.fincr1 = float(m[self.i1 + self.j1])
        self.fkb1 += self.fincr1
        self.flog1 -= self.fistep
        self.sl1 = self.flog1 / self.fkb1
        return self._task5()

    def _task5(self):
        m = self.map
        while self.sl1 >= self.sl2:
            self.fkbj2 = ((self.flog2 / self.fistep) * self.fincr2 + self.fkb2) / ((self.fincr2 / self.fistep) * self.sl1 + 1.0)
            self.fkb = self.fkb1 + (self.fkbj2 - self.fkb1) * self.dfl
            self.flog = self.fkb * self.sl1
            if self.fkb >= self.fnb:
                return self._task7()
            self.fkbm = self.fkb
            self.flogm = self.flog
            if self.j1 >= self.l1:
                self.result = 0.0
                return True
            self.j1 += 1
            self.fincr1 = float(m[self.i1 + self.j1])
            self.flog1 -= self.fistep
            self.fkb1 += self.fincr1
            self.sl1 = self.flog1 / self.fkb1
        return self._task6()

    def _task6(self):
        m = self.map
        self.fkbj1 = ((self.flog1 / self.fistep) * self.fincr1 + self.fkb1) / ((self.fincr1 / self.fistep) * self.sl2 + 1.0)
        self.fkb = self.fkbj1 + (self.fkb2 - self.fkbj1) * self.dfl
        self.flog = self.fkb * self.sl2
        if self.fkb < self.fnb:
            self.fkbm = self.fkb
            self.flogm = self.flog
            if self.j2 >= self.l2:
                self.result = 0.0
                return True
            self.j2 += 1
            self.fincr2 = float(m[self.i2 + self.j2])
            self.flog2 -= self.fistep
            self.fkb2 += self.fincr2
            self.sl2 = self.flog2 / self.fkb2
            return self._task5()
        return self._task7()

    def _task7(self):
        if self.fkb < self.fkbm + 1.0e-10:
            self.result = 0.0
        else:
            self.result = self.flogm + (self.flog - self.flogm) * ((self.fnb - self.fkbm) / (self.fkb - self.fkbm))
            self.result = max(self.result, 0.0)
        return True


@lru_cache(maxsize=None)
def _load_table(species, solar):
    path = _DATA_DIR / _FILES[(species, solar)]
    # Formato Fortran (1X,12I6): columnas fijas de 6, sin separadores garantizados
    def _cols(line):
        return [int(line[i:i + 6]) for i in range(1, len(line), 6)
                if line[i:i + 6].strip()]
    file_lines = path.read_text(encoding="utf-8").splitlines()
    descr = [0] + _cols(file_lines[0])
    nmap = descr[8]
    ints = []
    for line in file_lines[1:]:
        ints.extend(_cols(line))
    full = [0] + ints[:nmap]
    escale = descr[4]
    energies = []
    pos = 1
    while pos <= nmap and full[pos] != 0:
        energies.append(full[pos + 1] / escale)
        pos += full[pos]
    return tuple(descr), tuple(full), tuple(energies)


def _trara2_at(full, start1, il, ib, fistep):
    sub = [0] + list(full[start1:])
    return _Trara2(sub, il, ib, fistep).run()


def _log10_integral_flux(descr, full, fl, bb0, e):
    fistep = descr[7] / descr[2]
    escale = descr[4]
    fscale = descr[7]
    xnl = min(15.6, abs(fl))
    nl = int(xnl * descr[5])
    bb = bb0 if bb0 >= 1.0 else 1.0
    nb = int((bb - 1.0) * descr[6])
    i1 = 0
    i2 = full[1]
    i3 = i2 + full[i2 + 1]
    l3 = full[i3 + 1]
    e1 = full[i1 + 2] / escale
    e2 = full[i2 + 2] / escale
    s1 = True
    s2 = True
    s0 = False
    f0 = 0.0
    f_1 = 1.001
    f_2 = 1.002
    i0 = 0
    e0 = 0.0
    while e > e2 and l3 != 0:
        i0 = i1
        i1 = i2
        i2 = i3
        i3 = i3 + l3
        l3 = full[i3 + 1]
        e0 = e1
        e1 = e2
        e2 = full[i2 + 2] / escale
        s0 = s1
        s1 = s2
        s2 = True
        f0 = f_1
        f_1 = f_2
    if s1:
        f_1 = _trara2_at(full, i1 + 3, nl, nb, fistep) / fscale
    if s2:
        f_2 = _trara2_at(full, i2 + 3, nl, nb, fistep) / fscale
    s1 = False
    s2 = False
    f = f_1 + (f_2 - f_1) * (e - e1) / (e2 - e1)
    if f_2 <= 0.0 and i1 != 0:
        if s0:
            f0 = _trara2_at(full, i0 + 3, nl, nb, fistep) / fscale
        s0 = False
        f = min(f, f0 + (f_1 - f0) * (e - e0) / (e1 - e0))
    return max(f, 0.0)


def ap8_ae8_integral_flux_cm2_s(*, species: str, solar: str,
                               energy_mev: object, l_value: object,
                               b_b0: object) -> float:
    """Flujo integral (>E) AE-8/AP-8 en cm^-2 s^-1 (float, como el
    c\u00f3digo de referencia). `species`: 'electron'|'proton'; `solar`:
    'min' (1964) | 'max' (1970). L se acota a 15,6 y B/B0 a >=1 como en
    el Fortran (declarado); energ\u00eda fuera de la tabla o par\u00e1metros
    no finitos: INVALID/UNSUPPORTED cerrado (sin extrapolar)."""
    if species not in ("electron", "proton") or solar not in ("min", "max"):
        raise _fail(ControlStatus.INVALID, "species/solar: electron|proton y min|max")
    e = _f(energy_mev, "energ\u00eda MeV")
    ell = _f(l_value, "L")
    bb0 = _f(b_b0, "B/B0")
    if e <= 0 or ell < 0 or bb0 <= 0:
        raise _fail(ControlStatus.INVALID, "energ\u00eda > 0, L >= 0, B/B0 > 0")
    descr, full, energies = _load_table(species, solar)
    if e < energies[0] or e > energies[-1]:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "energ\u00eda fuera de la tabla AE-8/AP-8 (sin extrapolar)")
    try:
        log_flux = _log10_integral_flux(descr, full, ell, bb0, e)
    except ZeroDivisionError:
        return 0.0
    return 10.0 ** log_flux if log_flux > 0.0 else 0.0


def ap8_ae8_bin_fluences_cm2(*, species: str, solar: str,
                            energy_edges_mev: tuple, l_value: object,
                            b_b0: object) -> tuple:
    """Fluencias por bin (cm^-2) entre bordes de energ\u00eda: F(>E_i) -−
    F(>E_{i+1}) del flujo integral AP8/AE8 en (L, B/B0), como Decimal
    para sumas propias por bin (p. ej. dosis ΣΦ_bin·k). Bordes
    estrictamente crecientes _pos; diferencias negativas por redondeo
    se acotan a 0 (declarado)."""
    edges = [_pos(v, "borde de energ\u00eda") for v in energy_edges_mev]
    if len(edges) < 2 or any(edges[i] >= edges[i + 1]
                             for i in range(len(edges) - 1)):
        raise _fail(ControlStatus.INVALID,
                    "bordes de energ\u00eda: >= 2 estrictamente crecientes")
    fluxes = [ap8_ae8_integral_flux_cm2_s(
        species=species, solar=solar, energy_mev=float(v),
        l_value=l_value, b_b0=b_b0) for v in edges]
    out = []
    for a_, b_ in zip(fluxes, fluxes[1:]):
        out.append(Decimal(str(max(0.0, a_ - b_))))
    return tuple(out)
