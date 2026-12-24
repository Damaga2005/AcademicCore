# SPDX-License-Identifier: MIT
"""Las calculadoras de dispositivos en la pantalla: su tema y un ejemplo realista que se puede calcular tal cual.

Solo hay datos de entrada: el resultado lo da siempre el motor. Los ejemplos son de libro (silicio a 300 K, etapas a
12 V, un 2N2222, un 1N4148…), no los de las pruebas del motor, que a veces buscan esquinas sin sentido físico."""

from __future__ import annotations

GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Semiconductores", ("semiconductor", "dopado-inverso", "portadores", "portadores-fd", "portadores-ionizacion", "exceso-portadores", "potencial-equilibrio",
                         "ni-temperatura", "cristal", "barra", "resistencia-barra", "barra-iluminada-contactos", "fotorresistencia", "arrastre-difusion", "transporte",
                         "hall", "difusion-minoritarios")),
    ("Unión PN", ("pn", "union-pn", "pn-potenciales", "union-perfil", "campo-lineal", "poisson-tramos", "diodo-tramos-polarizado", "ruptura", "corriente-inversa",
                  "capacidad-difusion", "is-diodo", "cv-dopaje", "cv-perfil", "escalado-diodo")),
    ("Diodos", ("diodo", "diodo-ajuste", "zener", "zener-diseno", "zener-tres-estados", "zener-peor-caso", "rectificador", "recortador", "sujetador", "led-serie",
                "diodo-temperatura", "linealizacion")),
    ("BJT", ("bjt-q", "bjt-polarizacion", "bjt-diseno", "bjt-ps", "bjt-modelos", "bjt-desde-gm", "bjt-configuraciones", "bjt-frecuencias", "ec-re-parcial",
             "potenciometro-emisor", "margen-bjt", "estabilidad-termica", "bjt-base-corta", "bjt-componentes", "bjt-gummel", "gbw-etapa")),
    ("MOSFET y JFET", ("mos-q", "mos-q-rs", "mos-diseno", "mos-ps", "mos-gmb", "mos-ron", "mos-subumbral", "mos-lineal", "mos-canal", "umbral-mos", "vt-cuerpo",
                       "mos-estructura", "mos-punto", "mos-vaciamiento", "vfb", "margen-mos", "desacoplo-mos", "etapa-mos", "jfet", "jfet-diseno",
                       "jfet-fuente-corriente")),
    ("Inversores MOS y CMOS", ("inversor-mos", "inversor-cmos-vm", "inversor-cmos-tp", "inversor-energia")),
    ("Parásitas y térmica", ("parasitas", "termica", "red-termica")),
)

EXAMPLES: dict[str, dict[str, str]] = {
    # Semiconductores
    "semiconductor": dict(t="300", nd="1e16", na="0"),
    "dopado-inverso": dict(rho="1", tipo="n", mu_n="1350", mu_p="480", ni="1e10"),
    "portadores": dict(material="Si", t="300", nd="1e16", na="0"),
    "portadores-fd": dict(material="GaAs", t="300", nd="1e18", na="0"),
    "portadores-ionizacion": dict(nd="2e16", na="5e15", ni="1e10", ionizacion="98 %"),
    "exceso-portadores": dict(g="1e20", tau="1 us", t="2 us", nd="1e16", na="0"),
    "potencial-equilibrio": dict(nd="1e16", na="0", ni="1e10"),
    "ni-temperatura": dict(t1="300", t2="400", nd="1e15"),
    "cristal": dict(red="diamante", h="1", k="1", l="1", a="5.431"),
    "barra": dict(v="1", i="25 mA", w="5", t="1", l="20", n="1e18"),
    "resistencia-barra": dict(dopaje="1e16", tipo="n", largo="100", ancho="10", espesor="1"),
    "barra-iluminada-contactos": dict(g="1e20", a="50", tau="1 us", d="10", s="1000", x="0; 25; 50"),
    "fotorresistencia": dict(largo="2 mm", seccion="1 mm2", ni="1e10", mu_n="1400", mu_p="450", tau0="1 us", g="1e20", t_sobre_tau="1"),
    "arrastre-difusion": dict(mu_n="1350", mu_p="480", t="300", n="1e16", p="1e4", e="100", dn_dx="0", dp_dx="0"),
    "transporte": dict(mu="450", p="1e16", dpdx="-1e26"),
    "hall": dict(i="1 mA", b="0.1", t="0.5", vh="3 mV", rho="0.4 ohm·m", w="2"),
    "difusion-minoritarios": dict(d="35", tau="1 us", delta0="1e14", x="0; 20; 60; 120"),
    # Unión PN
    "pn": dict(na="1e17", nd="1e16", v="-5", a="1e-4"),
    "union-pn": dict(na="1e17", nd="1e16", v="-5", area="1e-4"),
    "pn-potenciales": dict(na="1e17", nd="1e16", v_inv="0"),
    "union-perfil": dict(perfil="abrupta", na="1e17", nd="1e16", v="-5", area="1e-4"),
    "campo-lineal": dict(puntos="0:0;1e-7:3e6;5e-7:0"),
    "poisson-tramos": dict(dopado="-1e-6:-1e22;0:-1e22;1e-9:1e22;1e-6:1e22", xp="-0.2", xn="0.2", puntos="-1.5e-7; -5e-8; 0; 5e-8; 1.5e-7"),
    "diodo-tramos-polarizado": dict(dopado="-1e-6:-1e22;0:-1e22;1e-9:1e22;1e-6:1e22", xp="-0.2", xn="0.2"),
    "ruptura": dict(na="1e18", nd="1e16", tensiones="10; 30; 50"),
    "corriente-inversa": dict(i_s="1e-15", na="1e17", nd="1e16", vr="5", area="1e-4", tau0="1 us"),
    "capacidad-difusion": dict(tau_f="10 ns", i_f="1 mA"),
    "is-diodo": dict(dn="25", dp="10", ln="50", lp="30", na="1e17", nd="1e16", area="1e-4"),
    "cv-dopaje": dict(tabla="0.2 V : 303.7 pF; 1 V : 219.5 pF; 2.5 V : 160.4 pF; 4 V : 133.0 pF; 7 V : 104.7 pF", area="1e-6 m2"),
    "cv-perfil": dict(tabla="0.2 V : 28.80 pF; 0.4 V : 26.31 pF; 0.6 V : 24.34 pF; 0.8 V : 22.77 pF; 1.0 V : 21.45 pF; "
                            "1.2 V : 20.37 pF; 1.4 V : 19.44 pF; 1.6 V : 18.60 pF; 1.8 V : 17.88 pF; 2.0 V : 17.22 pF", area="1e-7 m2", ventana="5"),
    "escalado-diodo": dict(rd="25", cd="40 pF", cambio="area", factor="2", a_igual="tension"),
    # Diodos
    "diodo": dict(is_="1e-14", n="1", vcc="5", r="1k"),
    "diodo-ajuste": dict(i1="1 mA", v1="0.62", i2="10 mA", v2="0.74"),
    "zener": dict(vz="5.1", vi="12", rs="330", rl="1k", izmin="5 mA", izmax="50 mA"),
    "zener-diseno": dict(vz="12", iz_min="2 mA", iz_max="50 mA", v="20", il="10 mA"),
    "zener-tres-estados": dict(vs="12", r="1k", rl="2k", vz="5.1"),
    "zener-peor-caso": dict(vz="5.1", rz="10", izmin="5 mA", pzmax="1", vin_min="8", vin_max="12", rl_min="200", rl_max="1k"),
    "rectificador": dict(tipo="puente", vrms="12", f="50", c="4700 uF", i="0.5"),
    "recortador": dict(tipo="positivo", vref="3", vgamma="0.7", r="1k", vp="8", vin="-8; 0; 3; 8"),
    "sujetador": dict(tipo="negativo", vp="5"),
    "led-serie": dict(vs="5", vf="2", i_f="10 mA"),
    "diodo-temperatura": dict(i="1 mA", is_ref="1e-14", t1="300", t2="350"),
    "linealizacion": dict(modelo="diodo", iq="1 mA", tol="0.05"),
    # BJT
    "bjt-q": dict(vcc="12", r1="47k", r2="10k", rc="2.2k", re="1k", beta="100"),
    "bjt-polarizacion": dict(vcc="12", rc="2k", beta="100", rb="400k"),
    "bjt-diseno": dict(vcc="12", ic="2 mA", vce="5", beta="100"),
    "bjt-ps": dict(ic="1 mA", beta="100", va="100", rc="4.7k", r1="47k", r2="10k", rl="10k"),
    "bjt-modelos": dict(ic="1 mA", beta="100", va="100"),
    "bjt-desde-gm": dict(gm="40 mS", beta="100", va="100"),
    "bjt-configuraciones": dict(config="ec", gm="40 mS", beta="100", rc="3k", rs="1k", rl="10k", rb="8.2k"),
    "bjt-frecuencias": dict(gm="40 mS", beta="100", rs="1k", rb="8.2k", rc="3k", re="1k", rl="10k", c1="1 uF", c2="1 uF", ce="100 uF",
                            cpi="20 pF", cmu="2 pF"),
    "ec-re-parcial": dict(beta="100", icq="1 mA", rc="3.3k", rl="10k", re1="100", ra="47k", rb="10k", rs="1k"),
    "potenciometro-emisor": dict(beta="100", icq="1.5 mA", rc="3.3k", rl="10k", re_total="600", gv_objetivo="-10"),
    "margen-bjt": dict(icq="2 mA", vceq="6", rc="3.3k", rl="10k", vcesat="0.2"),
    "estabilidad-termica": dict(beta="100", rb="10k", re="1k", dt="40", icbo1="10 nA", vth="2"),
    "bjt-base-corta": dict(nde="1e18", nab="1e17", ndc="1e16", we="0.5", wb="0.2", de="20", dh="5", vbe="0.6", vbc="0"),
    "bjt-componentes": dict(tipo="npn", ne="1e18", nb="1e16", nc="1e15", we="1", wb="1", wc="5", de="2", db="25", dc="12", le="1", lb="20", lc="30"),
    "bjt-gummel": dict(ic="1 mA", ib="10 uA", vbe="0.75", ae="1e-6", we="0.3", wb="0.4", de="25", dh="8"),
    "gbw-etapa": dict(gm="40 mS", rpi="2.5k", cpi="20 pF", cmu="2 pF", rs="1k", rl="2.3k"),
    # MOSFET y JFET
    "mos-q": dict(vcc="12", r1="1M", r2="470k", rd="2.2k", k="0.5m", vth="1.5"),
    "mos-q-rs": dict(vdd="10", rg1="1M", rg2="1M", rd="1k", rs="5k", k="1m", vt="2"),
    "mos-diseno": dict(idq="0.5 mA", vdd="5", rd="2k", rs="1k", k="1m", vt="1"),
    "mos-ps": dict(id_="1 mA", k="1m", vth="1", lam="0.02", rd="4.7k", rl="10k"),
    "mos-gmb": dict(kp="2m", vgs="2", vsb="1", vt0="0.7", gamma="0.4"),
    "mos-ron": dict(kp="2m", vgs="5", vt="1"),
    "mos-subumbral": dict(i0="100 nA", vgs="0.4", vt="0.6", n="1.4"),
    "mos-lineal": dict(cox="3.45e-7", w="10", l="1", mu="500", vgs="2", vds="0.1", vt="0.7"),
    "mos-canal": dict(cox="3.45e-7", w="10", l="1", mu="500", vgs="2", vds="2", vt="0.7"),
    "umbral-mos": dict(na="1e17", tox="10", vsb="1"),
    "vt-cuerpo": dict(vt0="0.6", gamma="0.5", phi2="0.8", vbs="-2"),
    "mos-estructura": dict(na="1e17", tox="5", phi_g="0.55"),
    "mos-punto": dict(na="1e16", tox="50", phi_s="0.5"),
    "mos-vaciamiento": dict(cox="3.45e-7", gamma="0.5", v="0.5"),
    "vfb": dict(ng="1e20", tipo_g="n", nb="1e17", tipo_b="p"),
    "margen-mos": dict(idq="2 mA", vdsq="6", vgsq="3", vt="1", rd="2k", rl="10k"),
    "desacoplo-mos": dict(gm="5 mS", rd="2k", rs1="100", rs2="400"),
    "etapa-mos": dict(entrada="puerta", salida="fuente", gm="5 mS", rd="1k", rs="500", rg="1M"),
    "jfet": dict(idss="10 mA", vp="4", rs="1k", rd="2.2k", vcc="15"),
    "jfet-diseno": dict(idss="10 mA", vp="4", vdd="15", vd="10", id_="4 mA"),
    "jfet-fuente-corriente": dict(idss="10 mA", vp="4", r="100", rs="500", vds_max="25", p_max="300 mW"),
    # Inversores MOS y CMOS
    "inversor-mos": dict(carga="cmos", vdd="5", kn="0.2m", vtn="1", kp="0.2m", vtp="-1"),
    "inversor-cmos-vm": dict(vdd="5", vm="2.5", vtn="0.7", vtp="-0.8", mu_n="400", mu_p="150"),
    "inversor-cmos-tp": dict(vdd="5", cl="50 fF", tp="100 ps", wp_wn="2.5", vtn="0.7", vtp="-0.8", mu_n="400", mu_p="150", tox="10", eps_ox="3.45e-13", ln="0.5",
                             lp="0.5"),
    "inversor-energia": dict(cl="50 fF", vdd="1.8", f="1 GHz"),
    # Parásitas y térmica
    "parasitas": dict(gm="40 mS", cpi="20p", cmu="2p", av="90"),
    "termica": dict(p="5", ta="25", rth="10", tjmax="150"),
    "red-termica": dict(p="10", ta="25", etapas="unión-cápsula : 1.5; cápsula-disipador : 0.5; disipador-aire : 4", tjmax="150"),
}

#: Lo que cambia del ejemplo al elegir otra opción, para que siga habiendo datos con sentido: ``campo=opción``. Un texto vacío quita el dato.
VARIANTS: dict[str, dict[str, dict[str, str]]] = {
    "transporte": {"portador=n": dict(p="", dpdx="", v="1e6")},
    "difusion-minoritarios": {"modo=corto": dict(ancho="50", x="0; 15; 30; 45")},
    "union-perfil": {"perfil=gradual": dict(a="1e20", na="", nd="")},
    "rectificador": {"tipo=media": dict(c="10000 uF")},
    "recortador": {"tipo=doble": dict(vref_neg="-3")},
    "linealizacion": {"modelo=mos": dict(vov="0.5", iq="")},
    "bjt-polarizacion": {"topologia=divisor": dict(rb="47k", r2="10k", re="1k")},
    "bjt-configuraciones": {"config=cc": dict(re="1k"), "config=bc": dict(re="1k")},
    "bjt-gummel": {"anchuras=metalurgicas": dict(ndc="1e15")},
    "etapa-mos": {"entrada=fuente": dict(salida="drenador")},
    "inversor-mos": {"carga=resistiva": dict(rl="10k", kp="", vtp=""), "carga=saturada": dict(kl="0.05m", vtl="1", kp="", vtp="")},
}

TITLES = {
    "portadores-ionizacion": "Portadores con ionización parcial", "potencial-equilibrio": "Potencial de equilibrio de una región dopada",
    "barra-iluminada-contactos": "Barra iluminada con recombinación en los contactos", "fotorresistencia": "Fotorresistencia: a oscuras, iluminada y tras apagar",
    "union-perfil": "Unión PN abrupta o gradual: W y C_j(V)", "diodo-tramos-polarizado": "Diodo con dopado a tramos: tensión aplicada", "corriente-inversa": "Corriente inversa y generación",
    "cv-perfil": "C–V con ruido: perfil de dopado N(x)", "zener-diseno": "Regulador zéner: diseño de R y márgenes", "bjt-base-corta": "BJT de regiones cortas: minoritarios y β",
    "bjt-componentes": "BJT de anchura finita: γ, α_T, β y corrientes", "bjt-gummel": "BJT: del diagrama de Gummel al dopado", "mos-canal": "MOSFET de canal largo: carga, I_D y velocidad",
    "umbral-mos": "Umbral del MOS: γ y V_T(V_SB)", "jfet-fuente-corriente": "JFET como fuente de corriente: rango de entrada",
}

__all__ = ["EXAMPLES", "GROUPS", "TITLES", "VARIANTS"]
