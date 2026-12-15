"""Biblioteca NASA-7 embebida de especies nucleo (AE-PRO-001, capa 283).

Coeficientes NASA de 7 coeficientes en la convencion del motor
(`equilibrium`: Cp/R = a1+a2*T+a3*T^2+a4*T^3+a5*T^4, con a6/a7 como
constantes de integracion de H/(RT) y S/R), tomados verbatim de la
base GRI-Mech 3.0 (Frenklach et al., UC Berkeley) tal como la
distribuye Cantera en `data/gri30.yaml` (repo Cantera/cantera,
descargado el 2026-12-15). Solo se embeben las especies nucleo de
combustion H2/O2 e hidrocarburos; el resto sigue entrando como dato.
Verificacion (tests/test_aero_equilibrio.py): Cp/R a 298,15 K y
entalpias de formacion a 298 K reproducen los valores conocidos
(H2 3,468; O2 3,533; H2O 4,04; CO2 4,466; dHf H2O -241,8 kJ/mol;
CO2 -393,5; CH4 -74,6) y continuidad low/high a 1000 K.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital.equilibrium import SpeciesThermo

_ORDER = ['H2', 'H', 'O', 'O2', 'OH', 'H2O', 'CH4', 'CO', 'CO2', 'N2', 'NO']
_ATOMS = {
    'H2': {'H': 2},
    'H': {'H': 1},
    'O': {'O': 1},
    'O2': {'O': 2},
    'OH': {'O': 1, 'H': 1},
    'H2O': {'H': 2, 'O': 1},
    'CH4': {'C': 1, 'H': 4},
    'CO': {'C': 1, 'O': 1},
    'CO2': {'C': 1, 'O': 2},
    'N2': {'N': 2},
    'NO': {'N': 1, 'O': 1},
}
_RANGES = {
    'H2': (200.0, 1000.0, 3500.0),
    'H': (200.0, 1000.0, 3500.0),
    'O': (200.0, 1000.0, 3500.0),
    'O2': (200.0, 1000.0, 3500.0),
    'OH': (200.0, 1000.0, 3500.0),
    'H2O': (200.0, 1000.0, 3500.0),
    'CH4': (200.0, 1000.0, 3500.0),
    'CO': (200.0, 1000.0, 3500.0),
    'CO2': (200.0, 1000.0, 3500.0),
    'N2': (300.0, 1000.0, 5000.0),
    'NO': (200.0, 1000.0, 6000.0),
}
_COEFFS = {
    'H2': {'low': ('2.34433112', '7.98052075e-03', '-1.9478151e-05', '2.01572094e-08', '-7.37611761e-12', '-917.935173', '0.683010238'), 'high': ('3.3372792', '-4.94024731e-05', '4.99456778e-07', '-1.79566394e-10', '2.00255376e-14', '-950.158922', '-3.20502331')},
    'H': {'low': ('2.5', '7.05332819e-13', '-1.99591964e-15', '2.30081632e-18', '-9.27732332e-22', '2.54736599e+04', '-0.446682853'), 'high': ('2.50000001', '-2.30842973e-11', '1.61561948e-14', '-4.73515235e-18', '4.98197357e-22', '2.54736599e+04', '-0.446682914')},
    'O': {'low': ('3.1682671', '-3.27931884e-03', '6.64306396e-06', '-6.12806624e-09', '2.11265971e-12', '2.91222592e+04', '2.05193346'), 'high': ('2.56942078', '-8.59741137e-05', '4.19484589e-08', '-1.00177799e-11', '1.22833691e-15', '2.92175791e+04', '4.78433864')},
    'O2': {'low': ('3.78245636', '-2.99673416e-03', '9.84730201e-06', '-9.68129509e-09', '3.24372837e-12', '-1063.94356', '3.65767573'), 'high': ('3.28253784', '1.48308754e-03', '-7.57966669e-07', '2.09470555e-10', '-2.16717794e-14', '-1088.45772', '5.45323129')},
    'OH': {'low': ('3.99201543', '-2.40131752e-03', '4.61793841e-06', '-3.88113333e-09', '1.3641147e-12', '3615.08056', '-0.103925458'), 'high': ('3.09288767', '5.48429716e-04', '1.26505228e-07', '-8.79461556e-11', '1.17412376e-14', '3858.657', '4.4766961')},
    'H2O': {'low': ('4.19864056', '-2.0364341e-03', '6.52040211e-06', '-5.48797062e-09', '1.77197817e-12', '-3.02937267e+04', '-0.849032208'), 'high': ('3.03399249', '2.17691804e-03', '-1.64072518e-07', '-9.7041987e-11', '1.68200992e-14', '-3.00042971e+04', '4.9667701')},
    'CH4': {'low': ('5.14987613', '-0.0136709788', '4.91800599e-05', '-4.84743026e-08', '1.66693956e-11', '-1.02466476e+04', '-4.64130376'), 'high': ('0.074851495', '0.0133909467', '-5.73285809e-06', '1.22292535e-09', '-1.0181523e-13', '-9468.34459', '18.437318')},
    'CO': {'low': ('3.57953347', '-6.1035368e-04', '1.01681433e-06', '9.07005884e-10', '-9.04424499e-13', '-1.4344086e+04', '3.50840928'), 'high': ('2.71518561', '2.06252743e-03', '-9.98825771e-07', '2.30053008e-10', '-2.03647716e-14', '-1.41518724e+04', '7.81868772')},
    'CO2': {'low': ('2.35677352', '8.98459677e-03', '-7.12356269e-06', '2.45919022e-09', '-1.43699548e-13', '-4.83719697e+04', '9.90105222'), 'high': ('3.85746029', '4.41437026e-03', '-2.21481404e-06', '5.23490188e-10', '-4.72084164e-14', '-4.8759166e+04', '2.27163806')},
    'N2': {'low': ('3.298677', '1.4082404e-03', '-3.963222e-06', '5.641515e-09', '-2.444854e-12', '-1020.8999', '3.950372'), 'high': ('2.92664', '1.4879768e-03', '-5.68476e-07', '1.0097038e-10', '-6.753351e-15', '-922.7977', '5.980528')},
    'NO': {'low': ('4.2184763', '-4.638976e-03', '1.1041022e-05', '-9.3361354e-09', '2.803577e-12', '9844.623', '2.2808464'), 'high': ('3.2606056', '1.1911043e-03', '-4.2917048e-07', '6.9457669e-11', '-4.0336099e-15', '9920.9746', '6.3693027')},
}


def _fail(msg):
    return ControlError(ControlStatus.INVALID, msg)


def nasa7_species(name: str, interval: str = "high") -> SpeciesThermo:
    """Especie embebida en un intervalo ("low" 200-1000 K aprox. o
    "high" de combustion). Nombre o intervalo desconocido: INVALID."""
    if name not in _COEFFS:
        raise _fail(f"especie no embebida: {name!r}")
    if interval not in ("low", "high"):
        raise _fail("intervalo: low o high")
    t0, t1, t2 = _RANGES[name]
    lo, hi = (t0, t1) if interval == "low" else (t1, t2)
    atoms = _ATOMS[name]
    return SpeciesThermo(name=name,
                       atoms=tuple(Decimal(a) for a in atoms.values()),
                       nasa_coeffs=tuple(Decimal(c) for c in _COEFFS[name][interval]),
                       t_min_k=Decimal(str(lo)), t_max_k=Decimal(str(hi)))


def embedded_species(elements, interval: str = "high") -> tuple:
    """Especies embebidas cuyos elementos estan en `elements`, con los
    atomos alineados a esa tupla (orden fijo _ORDER). Intervalo
    "low" o "high"; otro valor: INVALID."""
    els = tuple(elements)
    if interval not in ("low", "high"):
        raise _fail("intervalo: low o high")
    out = []
    for name in _ORDER:
        atoms = _ATOMS[name]
        if not set(atoms) <= set(els):
            continue
        sp = nasa7_species(name, interval)
        aligned = SpeciesThermo(name=name,
                            atoms=tuple(Decimal(atoms.get(e, 0)) for e in els),
                            nasa_coeffs=sp.nasa_coeffs,
                            t_min_k=sp.t_min_k, t_max_k=sp.t_max_k)
        out.append(aligned)
    return tuple(out)
