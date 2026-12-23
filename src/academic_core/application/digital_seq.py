# SPDX-License-Identifier: MIT
"""Pestaña «Secuencial» del laboratorio digital (DL-8, §8): servicio puro, sin Qt.

- **Diagrama** (:class:`Diagrama`): estados con posición y salida Moore, arcos con
  condición (patrón 0/1/- sobre las entradas) y salida Mealy. Se guarda como JSON
  (``digital-fsm/1``). :func:`fsm_de_diagrama` lo valida con ``seq.fsm.diagnosticar`` (falla
  cerrado: un diagrama mal formado no da máquina) y :func:`diagrama_de_fsm` dibuja una
  máquina (estados en círculo; las combinaciones de cada arco se agrupan en cubos).
- **Tabla**: el texto de ``seq.texto`` (editable) es la fuente para minimizar, sintetizar,
  simular, comparar y explicar.
- **Circuito dibujado** (:func:`circuito_dibujado`): biestables y puertas del editor DL-3 a
  partir de la síntesis; :func:`fsm_de_esquema` hace el camino contrario sobre cualquier
  esquema con biestables (simulando cada estado y combinación en el motor ampliado), y así
  se comprueba la equivalencia FSM ↔ circuito dibujado por un camino que no usa las
  ecuaciones.
- **Bloques**: contadores asíncronos, registros, memorias, metaestabilidad y biestables.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.digital import json_seguro
from academic_core.domain.digital.mensajes import (
    Compuesto,
    Tabla,
    campo,
    cientifico,
    con_detalle,
    detalle,
    junto,
    lineas,
    lista,
    registrar,
)
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.digital.seq import asincrono as A
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import memorias as MEM
from academic_core.domain.digital.seq import metaestabilidad as META
from academic_core.domain.digital.seq import plantillas as P
from academic_core.domain.digital.seq import sintesis as S
from academic_core.domain.digital.seq import sta as STA
from academic_core.domain.digital.seq import temporizacion as T
from academic_core.domain.digital.seq.texto import a_texto, desde_texto
from academic_core.errors import ValidationError

#: textos de los informes de temporización, la metaestabilidad y los sincronizadores
#: (DL-13 corte 20); el resto de este módulo (máquinas de estados, contador, memorias...)
#: sigue sin plantilla
TEXTOS = {
    "app.seq.t.resultado_traza": "Resultado: {r}",
    "app.seq.t.linea": "línea {n}: {msg}",
    "app.seq.t.e.conexion": "la conexión es «ORIGEN -> DESTINO»",
    "app.seq.t.e.no_se_entiende_red": "no se entiende «{lin}» (usa entradas:, salidas:, reg, "
                                      "comb o ORIGEN -> DESTINO)",
    "app.seq.t.e.no_se_entiende": "no se entiende «{lin}»",
    "app.seq.t.e.clave_valor": "«{kv}» tiene que ser clave=valor",
    "app.seq.t.e.necesita": "{n} necesita {lista}",
    "app.seq.t.e.necesita_reg": "{n} necesita {lista} (y opcionalmente reloj)",
    "app.seq.t.e.necesita_opc": "{n} necesita {lista} (y opcionalmente {opc})",
    "app.seq.t.e.sin_componentes": "la red no tiene componentes",
    "app.seq.t.e.incert_forma": "la incertidumbre es «incertidumbre VALOR»",
    "app.seq.t.e.incert_dos": "la incertidumbre aparece dos veces",
    "app.seq.t.e.usa_ff": "con relojes con nombre usa «ff» (biestable con su reloj y flanco) "
                          "en vez de «reg»",
    "app.seq.t.e.meta_dos": "la metaestabilidad aparece dos veces",
    "app.seq.t.e.meta_forma": "la metaestabilidad es «metaestabilidad tau=.. t0=.. intervalo=..»",
    "app.seq.t.e.periodo_numero": "periodo: un número",
    "app.seq.t.e.periodo_positivo": "periodo: un número positivo",
    "app.seq.t.e.tcd_un_reloj": "el tcd mínimo solo está para la red de un reloj (reg/comb)",
    # esquema del lienzo
    "app.seq.t.e.tres_estados": "{n}: tres estados, drenador abierto, pull-up o bus: el análisis "
                                "de temporización no los admite",
    "app.seq.t.e.sin_biestables": "el esquema no tiene biestables",
    "app.seq.t.e.clk_generado": "{n}: su CLK no sale directamente de una entrada (reloj generado "
                                "o con puertas: no se analiza)",
    "app.seq.t.e.asincrona": "{n}: {pin} no está atada a una constante (las asíncronas no se "
                             "analizan)",
    "app.seq.t.que.periodo": "periodo",
    "app.seq.t.que.retardo": "retardo",
    "app.seq.t.ninguna": "ninguna",
    "app.seq.t.e.fases_forma": "fases: «{x}» tiene que ser NOMBRE=subida/bajada[@periodo]",
    "app.seq.t.e.fases_reloj": "fases: «{x}» no es una entrada de reloj del esquema ({lista})",
    "app.seq.t.externas": "externas: {msg}",
    "app.seq.t.e.ext_reloj": "«{x}» no es una entrada de reloj del esquema ({lista})",
    "app.seq.t.e.ext_entrada": "la entrada {n} necesita min= y max=",
    "app.seq.t.e.ext_salida": "la salida {n} necesita max= (y opcionalmente min=)",
    "app.seq.t.e.ext_sin_conectar": "la salida {n} está sin conectar",
    "app.seq.t.e.ext_no_es": "«{n}» no es una entrada de dato ni una salida del esquema",
    "app.seq.t.e.ext_forma": "«{x}» tiene que ser NOMBRE: RELOJ min=.. max=..",
    "app.seq.t.e.ext_kv": "«{x}» tiene que ser clave=valor o «bajada»",
    "app.seq.t.e.ext_dos": "«{n}» aparece dos veces",
    "app.seq.t.e.pines": "{n}: hay pines sin conectar",
    "app.seq.t.e.pin": "{n}: el pin {pin} está sin conectar",
    "app.seq.t.e.reloj_dato": "{d}: la entrada de reloj «{o}» también se usa como dato (no se "
                              "analiza)",
    # informe con fases
    "app.seq.t.periodo": "Periodo T = {t}",
    "app.seq.t.periodo_ref": "Periodo T = {t} (el del reloj {r}, de referencia; los demás "
                             "escalan con él)",
    "app.seq.t.escaladas": " (fases escaladas como fracciones del periodo)",
    "app.seq.t.reloj": "  {n}: sube en {s}, baja en {b}",
    "app.seq.t.reloj_periodo": "  {n}: periodo {t}, sube en {s}, baja en {b}",
    "app.seq.t.incert": "Incertidumbre de reloj u = {u}: cada holgura de setup y de hold entre "
                        "elementos distintos pierde u (de un elemento a sí mismo, no).",
    "app.seq.t.hiper": "Hiperperiodo (mínimo común múltiplo de los periodos) = {t}: se miran "
                       "todas las ventanas de cada elemento dentro de él y se da la peor.",
    "app.seq.t.mal": "✘ {msg}",
    "app.seq.t.peor_captura": " (peor ventana: lanza en {l}, captura en {c})",
    "app.seq.t.peor_cierre": " (peor ventana: lanza en {l}, cierre anterior en {c})",
    "app.seq.t.falla_ventanas": "; falla en {m} de {n} ventanas",
    "app.seq.t.ent_subida": "  Entrada externa {n}: cambia entre {a} y {b} tras la subida de {r}",
    "app.seq.t.ent_bajada": "  Entrada externa {n}: cambia entre {a} y {b} tras la bajada de {r}",
    "app.seq.t.sal_subida": "  Salida externa {n}: el dato {a} antes de la subida de {r}, estable "
                            "hasta {b} antes",
    "app.seq.t.sal_bajada": "  Salida externa {n}: el dato {a} antes de la bajada de {r}, estable "
                            "hasta {b} antes",
    "app.seq.t.setup_cab": "Setup (holgura = cierre de la ventana que captura − ts − llegada):",
    "app.seq.t.holgura_ok": "  {o}→{d}: holgura {h} ✔",
    "app.seq.t.holgura_mal": "  {o}→{d}: holgura {h} ✘",
    "app.seq.t.captura_despues": " (captura {k} periodo(s) después)",
    "app.seq.t.captura_mismo": " (captura en el mismo periodo)",
    "app.seq.t.captura_antes": " (captura {k} periodo(s) antes)",
    "app.seq.t.hold_cab": "Hold (holgura = salida más temprana − cierre anterior − th):",
    "app.seq.t.prestamo": "Latch {n}: préstamo de tiempo {t}",
    "app.seq.t.prestamo_varios": "Latch {n}: préstamo de tiempo {t} (el mayor de sus ventanas)",
    "app.seq.t.cumple": "Cumple.",
    "app.seq.t.no_cumple": "No cumple: {msg}",
    "app.seq.t.meta_sinc": "⚠ Posible metaestabilidad en {n}: captura {lista} sin restricción "
                           "(el análisis no garantiza su setup/hold; si cambia de forma "
                           "asíncrona, es la primera etapa de un sincronizador de dos: estima "
                           "su MTBF)",
    "app.seq.t.meta_pon": "⚠ Posible metaestabilidad en {n}: captura {lista} sin restricción "
                          "(el análisis no garantiza su setup/hold; si cambia de forma "
                          "asíncrona, pon un sincronizador y estima su MTBF)",
    "app.seq.t.meta_sin_sinc": "Metaestabilidad: no hay ningún sincronizador de dos etapas al "
                               "que aplicar τ y T0 (sin tiempo de resolución no se estima el "
                               "MTBF).",
    "app.seq.t.tr": "  {n}: tiempo de resolución disponible t_r = T − tpd − ts de la 2.ª etapa "
                    "= {t}",
    "app.seq.t.tr_u": "  {n}: tiempo de resolución disponible t_r = T − tpd − ts de la 2.ª "
                      "etapa − u = {t}",
    "app.seq.t.sin_estimacion": "  {n}: sin estimación ({msg})",
    "app.seq.t.mtbf": "  {n}: con τ = {tau}, T0 = {t0} y un cambio cada {i}: P(un cambio no se "
                      "resuelve a tiempo) = (T0/T)·e^(−t_r/τ) = {p}; MTBF = {m} (unidades de la "
                      "red; modelo estadístico)",
    "app.seq.t.del_reloj": " del reloj {r}",
    "app.seq.t.min_no_hay": "Periodo mínimo{q}: no hay (ningún periodo cumple)",
    "app.seq.t.min": "Periodo mínimo{q} (fases como fracciones del periodo, exacto): {t}",
    "app.seq.t.min_cero": "Periodo mínimo{q} (fases como fracciones del periodo, exacto): 0 "
                          "(cualquier periodo positivo vale por abajo)",
    "app.seq.t.max": "Periodo máximo{q}: {t} (por encima falla: la viabilidad no es monótona "
                     "en esta red)",
    "app.seq.t.exacto": "  Exacto en el modelo: cumple si y solo si el periodo está en "
                        "[mínimo, máximo]; extremos comprobados con el análisis.",
    "app.seq.t.solo_setup_no": "Solo por el setup{q}: ningún periodo cumple",
    "app.seq.t.solo_setup": "Solo por el setup{q} (sin mirar el hold): periodo mínimo {t}",
    "app.seq.t.solo_setup_max": "Solo por el setup{q} (sin mirar el hold): periodo mínimo {t}, "
                                "máximo {m}",
    "app.seq.t.lienzo": "Red leída del lienzo: {lista}",
    "app.seq.t.elemento": "{n} ({tipo})",
    # informe de un reloj
    "app.seq.t.r.min": "Periodo mínimo: {t} ({msg})",
    "app.seq.t.r.min_no_hay": "Periodo mínimo: no hay ({msg})",
    "app.seq.t.r.setup_cab": "Setup registro → registro (T ≥ reloj_o + tpd_o + L + ts_d − "
                             "reloj_d):",
    "app.seq.t.r.setup": "  {o}→{d}: T ≥ {v}  [{det}]",
    "app.seq.t.r.hold_cab": "Hold registro → registro (holgura = reloj_o + tcd_o + S − th_d − "
                            "reloj_d):",
    "app.seq.t.r.con_t_ok": "Con T = {t}: setup se cumple (holgura {h})",
    "app.seq.t.r.con_t_mal": "Con T = {t}: setup falla (holgura {h})",
    "app.seq.t.r.entradas": "Entradas: setup {s}, hold {h} (respecto al flanco nominal)",
    "app.seq.t.r.salida": "Salida {o}: tpd {tpd}, tcd {tcd} desde el flanco",
    "app.seq.t.r.camino": "Camino combinacional {e}→{o}: tcd {tcd}, tpd {tpd}",
    "app.seq.t.r.desfase": "Desfase de reloj tolerable (peor caso, cualquier registro antes o "
                           "después que otro): {d} (hold {h}, setup {s})",
    "app.seq.t.r.desfase_hold": "Desfase de reloj tolerable (peor caso, cualquier registro antes "
                                "o después que otro): {d} (hold {h})",
    "app.seq.t.r.desfase_sin_t": "Desfase de reloj tolerable (peor caso, cualquier registro "
                                 "antes o después que otro): {d} (hold {h}; sin periodo solo "
                                 "cuenta el hold)",
    "app.seq.t.r.negativo": "  Negativo: ni sin desfase se cumple.",
    "app.seq.t.r.sin_desfase": "Desfase tolerable: no se calcula porque algún registro ya tiene "
                               "desfase (reloj ≠ 0).",
    "app.seq.t.r.tcd": "tcd mínimo de {n} para cumplir todos los hold: {t}",
    "app.seq.t.r.tcd_ninguno": "tcd mínimo de {n} para cumplir todos los hold: ninguno basta "
                               "(falla un hold que no pasa por él)",
    # metaestabilidad y sincronizadores (pestaña «Bloques»)
    "app.seq.m.tr": "Tiempo de resolución: t_r = (N − 1)·(T_clk − tpd − t_setup) = {t} s",
    "app.seq.m.exponente": "t_r/τ = {e}; tasa de capturas T_w·f_clk·f_dato = {c} /s",
    "app.seq.m.mtbf": "MTBF = e^(t_r/τ)/(T_w·f_clk·f_dato) = {s} s ≈ {a} años",
    "app.seq.m.modelo": "Modelo estadístico de un orden de magnitud: depende de τ y T_w de la "
                        "hoja de datos.",
    "app.seq.m.e.objetivo": "objetivo en años: «{x}» no es un número",
    "app.seq.m.etapas": "Etapas para un MTBF ≥ {o} años: {n}",
    "app.seq.m.etapas_mas": "Etapas para un MTBF ≥ {o} años: más de 8 (o el periodo no deja "
                            "tiempo de resolución)",
    "app.seq.m.tr_necesario": "Tiempo de resolución necesario para ese MTBF: t_r = "
                              "τ·ln(MTBF·T_w·f_clk·f_dato) = {t} s",
    "app.seq.m.e.enteros": "valor inicial y flancos: números enteros",
    # «. La» y no «; la»: con coma decimal la lista va separada con «; » (DL-13 corte 20)
    "app.seq.m.c.flancos": "Flancos en {lista}. La 2.ª etapa necesita la 1.ª resuelta en "
                           "T − tcq − ts = {d}",
    "app.seq.m.c.modelo": "Modelo propio, sin caso oficial: t_res = τ·ln(T0/(2|Δ|)) si "
                          "|Δ| < T0/2 (Δ = cambio − flanco); resuelve al valor nuevo si Δ < 0 "
                          "y al viejo si Δ > 0.",
    "app.seq.m.c.fuera": "  Flanco {k}: Δ = {d}, fuera de la ventana",
    "app.seq.m.c.nunca": "nunca (Δ = 0)",
    "app.seq.m.c.a_tiempo": "  Flanco {k}: Δ = {d}, metaestable, t_res = {t}, resuelve a {v} "
                            "✔ a tiempo",
    "app.seq.m.c.tarde": "  Flanco {k}: Δ = {d}, metaestable, t_res = {t}, resuelve a {v} "
                         "✘ no llega a tiempo",
    "app.seq.m.c.ruido": "    con ruido σ = {s}: P(resuelve al nuevo) = {p}, P(sin resolver a "
                         "tiempo) = {q}",
    "app.seq.m.c.primera": "1.ª etapa tras cada flanco: {b}",
    "app.seq.m.c.salida": "2.ª etapa (salida) tras cada flanco: {b}",
    "app.seq.m.c.salida_x": "2.ª etapa (salida) tras cada flanco: {b}  (X: muestreó la 1.ª sin "
                            "resolver)",
    "app.seq.m.c.probabilidad": "Probabilidad por cambio uniforme en el periodo de no "
                                "resolverse a tiempo: (T0/T)·e^(−(T − tcq − ts)/τ) = {p}",
    "app.seq.m.e.entero": "{que}: un número entero",
    "app.seq.m.que.inicial": "valor inicial del dato",
    "app.seq.m.que.flancos": "flancos",
    "app.seq.m.que.etapas": "etapas",
    "app.seq.m.s.flancos": "Flancos en {lista}",
    "app.seq.m.s.ideal": "Dato justo antes de cada flanco (biestable ideal): {b}",
    "app.seq.m.s.violaciones": "Cambios dentro de la ventana de setup/hold en los flancos: "
                               "{lista}",
    "app.seq.m.s.sin_violaciones": "Ningún cambio cae en la ventana de setup/hold.",
    "app.seq.m.s.salidas": "Salidas posibles de la última etapa ({n}):",
    "app.seq.m.s.trayectoria": "  {b}",
    "app.seq.m.s.metaestable": "Con una sola etapa la salida puede leerse metaestable en los "
                               "flancos {lista}",
    "app.seq.m.s.supuesto": "Supuesto: la 1.ª etapa se resuelve (al valor viejo o al nuevo) "
                            "antes de que la siguiente la muestree; la probabilidad de que no "
                            "ocurra la da el MTBF. Todas las etapas empiezan a 0.",
    # -- máquinas de estados: diagrama, minimización, síntesis, simulación (corte 20) --
    "app.seq.f.e.json": "JSON no válido: {msg}",
    "app.seq.f.e.esquema": "se esperaba {s}",
    "app.seq.f.e.incompleto": "diagrama incompleto: {msg}",
    "app.seq.f.e.max_estados": "como mucho {n} estados en el diagrama",
    "app.seq.f.e.no_existe": "no existe el estado {e}",
    "app.seq.f.e.ya_existe": "ya existe el estado {e}",
    "app.seq.f.e.condicion": "la condición es un patrón de {n} símbolos 0, 1 o -",
    "app.seq.f.e.salida_mealy": "la salida Mealy es una cadena de {n} bits",
    "app.seq.f.d.bien": "✔ Diagrama bien formado: cada estado tiene exactamente un arco por "
                        "combinación.",
    "app.seq.f.d.avisos": "✔ Bien formado, con avisos:",
    "app.seq.f.d.mal": "✘ Mal formado:",
    "app.seq.f.d.punto": "  · {m}",
    "app.seq.f.e.plantilla": "plantilla desconocida «{n}»",
    "app.seq.f.min.particiones": "Particiones (Moore 1956):",
    "app.seq.f.min.implicacion": "Tabla de implicación (otro método):",
    "app.seq.f.min.pares": "Tabla de pares (X = distinguibles; ✓ = equivalentes):",
    "app.seq.f.min.grande": "  (más de 16 estados: no se dibuja)",
    "app.seq.f.min.clases": "{marca} Los dos métodos dan las mismas clases: {c}",
    "app.seq.f.min.reducida_ok": "✔ La reducida es equivalente a la original (búsqueda en anchura)",
    "app.seq.f.min.reducida_no": "✘ La reducida difiere con la secuencia {cx}",
    "app.seq.f.sin.tabla": "Tabla de transición codificada:",
    "app.seq.f.sin.ecuaciones": "Ecuaciones (mínimo de Quine-McCluskey):",
    "app.seq.f.sin.verif_ok": "✔ Ecuaciones evaluadas con la característica de cada biestable = "
                              "tabla de la FSM",
    "app.seq.f.sin.verif_no": "✘ Ecuaciones evaluadas con la característica de cada biestable = "
                              "tabla de la FSM: {d}",
    "app.seq.f.sin.equiv_ok": "✔ Circuito de las ecuaciones equivalente a la FSM",
    "app.seq.f.sin.equiv_no": "✘ Circuito de las ecuaciones equivalente a la FSM (contraejemplo {cx})",
    "app.seq.f.sin.no_usados": "Códigos no usados:",
    "app.seq.f.sin.atrapado": "  {c}: ⚠ se queda atrapado en códigos no usados",
    "app.seq.f.sin.recupera": "  {c}: acaba siempre en un código usado",
    "app.seq.f.sin.dibujo_ok": "✔ Circuito dibujado (biestables y puertas), simulado en el motor "
                               "ampliado estado a estado, equivalente a la FSM",
    "app.seq.f.sin.dibujo_no": "✘ El circuito dibujado difiere de la FSM con la secuencia {cx}",
    "app.seq.f.sin.dibujo_nada": "· Circuito dibujado no generado: {msg}",
    "app.seq.f.e.ciclos_rango": "entre 0 y {n} ciclos",
    "app.seq.f.e.ciclos_max": "como mucho {n} ciclos",
    # columnas de las tablas: cada cabecera aparte, para medir las columnas en otro idioma
    "app.seq.col.ciclo": "ciclo",
    "app.seq.col.estado": "estado",
    "app.seq.col.entrada": "entrada",
    "app.seq.col.salida": "salida",
    "app.seq.col.siguiente": "siguiente",
    "app.seq.col.codigo": "código",
    "app.seq.col.a": "A: estado/salida",
    "app.seq.col.b": "B: estado/salida",
    "app.seq.col.flanco": "flanco",
    "app.seq.col.operacion": "operación",
    "app.seq.col.sale": "sale",
    "app.seq.col.cuenta": "cuenta",
    "app.seq.col.llena": "llena",
    "app.seq.col.vacia": "vacía",
    "app.seq.col.contenido": "contenido",
    "app.seq.col.inst": "inst",
    "app.seq.col.flanco_bajada": "flanco↓",
    "app.seq.f.sim.final": "Estado final: {e}",
    "app.seq.f.sim.final_moore": "Estado final: {e} (salida {s})",
    "app.seq.f.eq.error": "✘ {msg}",
    "app.seq.f.eq.si": "✔ Equivalentes: ninguna secuencia de entradas da salidas distintas desde "
                       "los iniciales (búsqueda en anchura de la máquina producto).",
    "app.seq.f.eq.no": "✘ Distintas. Secuencia más corta que las distingue: {s}",
    "app.seq.f.eq.moore": "(en Moore la diferencia está en la salida del estado al que se llega)",
    # -- circuito dibujado ⇄ FSM --
    "app.seq.c.e.nombres": "los nombres de entradas, bits y CLK tienen que ser distintos",
    "app.seq.c.e.operador": "operador no admitido en el circuito dibujado: {t}",
    "app.seq.c.e.ecuacion": "falta la ecuación de {pin} de {b}",
    "app.seq.c.e.reloj": "no hay una entrada «{r}» que haga de reloj",
    "app.seq.c.e.latch": "{lista}: latch por nivel; una FSM por flanco no lo modela (usa la "
                         "temporización con latches o el motor de eventos)",
    "app.seq.c.e.flancos": "biestables con flancos distintos: no es una FSM de un solo flanco",
    "app.seq.c.e.asincrona": "{f}: {nom} no está atada a 1 constante (asíncrona usada: el "
                             "comportamiento no es el de una FSM síncrona)",
    "app.seq.c.e.dominio": "{f}: su reloj no es «{r}» (un solo dominio de reloj)",
    "app.seq.c.e.max_bits": "biestables + entradas ≤ {n} para enumerarlos",
    "app.seq.c.e.valor": "{que} vale {v}: el esquema no da un valor 0/1 (¿pines al aire, bucle?)",
    "app.seq.c.que.desde": "{f} (desde {b})",
    "app.seq.c.que.en": "{o} (en {b})",
    "app.seq.c.e.inicial_x": "algún biestable empieza en X (desconocido): sin estado inicial no "
                             "hay FSM que comparar; ponle un valor inicial o un reset",
    "app.seq.c.e.entradas": "entradas distintas: esquema {c}, FSM {m}",
    "app.seq.c.e.salidas": "salidas distintas: esquema {c}, FSM {m}",
    # -- bloques: contador asíncrono, memorias, FIFO, biestables, maestro-esclavo --
    "app.seq.t.ejemplo_dos_fases": "# dos fases sin solapamiento y dos latches (préstamo de "
                                   "tiempo)",
    "app.seq.b.c.asc": "ascendente",
    "app.seq.b.c.desc": "descendente",
    "app.seq.b.c.titulo": "Contador asíncrono de {n} bits ({sentido}), tpd = {tpd}",
    "app.seq.b.c.titulo_mod": "Contador asíncrono de {n} bits ({sentido}, módulo {m} con puesta "
                              "a cero asíncrona), tpd = {tpd}",
    "app.seq.b.c.asentados": "Estados asentados (antes de cada flanco de subida de CLK): {l}",
    "app.seq.b.c.transitorios": "Estados transitorios (duran menos de medio periodo): {n}",
    "app.seq.b.c.transitorio": "  t = {t}: {c} ({v}) durante {d}",
    "app.seq.b.c.rizado": "⚠ {n} muestras tomadas en mitad del rizado (n·tpd ≥ periodo/2): esos "
                          "«asentados» son estados intermedios. Primeras: {l}",
    "app.seq.b.c.muestra": "t = {t}: {c}",
    "app.seq.b.c.estrechos": "⚠ {n} pulsos más estrechos que el mínimo (el resultado real no "
                             "está garantizado):",
    "app.seq.b.c.violacion": "  {v}",
    "app.seq.b.c.conservadora": "Lectura conservadora (X = no garantizado tras un pulso "
                                "estrecho): {l}",
    "app.seq.b.c.enumerada": "Lectura enumerada (cada pulso estrecho actúa del todo o no actúa; "
                             "{n} secuencias posibles): {l}",
    "app.seq.b.c.enumerada_no": "Lectura enumerada: no ({msg})",
    "app.seq.b.c.cambios": "Cambios: {l}",
    "app.seq.b.c.cambio": "t={t} {n}={v}",
    "app.seq.b.mem.org": "Memoria {o}: {p} palabras de {a} bits = {b} bits; {d} líneas de "
                         "dirección y {a} de datos",
    "app.seq.b.mem.cuadrado": "Chip cuadrado: {c} columnas (decodificador {lc} a {c}), {pc} "
                              "palabras por columna ({mx} multiplexores de {pc} a 1); dirección = "
                              "{lc} bits de columna + {ld} de desplazamiento",
    "app.seq.b.mem.cuadrado_no": "Chip cuadrado: no ({msg})",
    "app.seq.b.mem.chips": "Con chips {ch}: {par} por banco (ancho), {b} bancos, {n} chips; "
                           "líneas comunes {l0}–{l1}; decodificador {dec} con {ld}",
    "app.seq.b.mem.chips_sin": "Con chips {ch}: {par} por banco (ancho), {b} bancos, {n} chips; "
                               "líneas comunes {l0}–{l1}; sin decodificador",
    "app.seq.b.mem.multiplexado": "Con {n} patillas de dirección: {b} bits en {v} veces ({l})",
    "app.seq.b.fifo.sin_dato": "«{t}»: push necesita un dato",
    "app.seq.b.fifo.op": "«{t}»: usa push N o pop",
    "app.seq.b.fifo.error": "{k}  ✘ {msg}",
    "app.seq.b.si": "sí",
    "app.seq.b.no": "no",
    "app.seq.b.bie.titulo": "Biestable {t}",
    "app.seq.b.bie.caracteristica": "Tabla característica:",
    "app.seq.b.bie.excitacion": "Tabla de excitación:",
    "app.seq.b.bie.prohibido": "prohibido",
    "app.seq.b.me.e.retardo": "«{kv}»: escribe PUERTA=retardo ({lista})",
    "app.seq.b.me.titulo": "D maestro-esclavo de puertas (inv, invd, g1–g4 maestro, g5–g8 "
                           "esclavo), flanco de subida, en el motor de eventos:",
    "app.seq.b.me.ge": "≥ {t}",
    "app.seq.b.me.gt": "> {t}",
    "app.seq.b.me.setup": "Setup necesario: s {l} (cota suficiente: {c})",
    "app.seq.b.me.hold": "Hold necesario: h {l} (cota suficiente: {c})",
    "app.seq.b.me.exacto": "Exacto en este modelo: 4 contextos (Q y D anteriores), un cambio de "
                           "D, rejilla de paso {p} hasta {m} (el resultado solo cambia en "
                           "múltiplos de {q}); «>» quiere decir que en el valor exacto depende del "
                           "orden de sucesos simultáneos. Sin metaestabilidad ni anchura mínima de "
                           "pulso aparte del retardo inercial.",
    "app.seq.b.me.e.d": "D y CLK son cadenas de bits de la misma longitud",
    "app.seq.b.me.nota_d": "(maestro transparente con CLK = 0, esclavo con CLK = 1)",
    "app.seq.b.me.coincide": "{marca} Coincide con el biestable D de flanco ascendente (modelo de "
                             "comportamiento)",
    "app.seq.b.me.e.jk": "J, K y CLK son cadenas de bits de la misma longitud",
    "app.seq.b.me.nota_jk": "(maestro con CLK = 1, esclavo con CLK = 0)",
    "app.seq.b.me.captura": "  ← captura de unos",
    "app.seq.b.me.difiere": "El de puertas difiere del de flanco: un pulso de J (o K) durante "
                            "CLK = 1 queda capturado en el maestro aunque desaparezca antes de "
                            "bajar el reloj.",
    "app.seq.b.me.igual": "Con estas entradas el de puertas y el de flanco de bajada coinciden.",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.seq.a.traza_e0_verificacion_reproduccion": "Traza E0 {operation} · {v}… · verificación {value} · reproducción "
                                                    "{rep}",
    # añadidas con el convertidor (DL-13 corte 21)
}
registrar(TEXTOS)

SCHEMA = "digital-fsm/1"
MAX_ESTADOS_DIAGRAMA = 64
MAX_PASOS_SIM = 512
MAX_BITS_ESQUEMA = 10           # biestables + entradas para extraer la FSM de un esquema
BIESTABLE_EDITOR = {"D": "DFF", "T": "TFF", "JK": "JKFF", "SR": "SRFF"}


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_SEQ: {msg}"), msg)


def _linea(n: int, msg) -> str:
    """«línea N: …» de los lectores de texto."""
    return _m("app.seq.t.linea", n=n, msg=msg)


def _tt(v: Fraction):
    """Un tiempo exacto de ``seq.sta`` como campo (su texto si el número no da el mismo)."""
    return campo(v, STA.texto)


# -- diagrama -----------------------------------------------------------------------------
@dataclass
class Diagrama:
    tipo: str = "moore"
    entradas: list = field(default_factory=lambda: ["X"])
    salidas: list = field(default_factory=lambda: ["Y"])
    inicial: str = ""
    estados: dict = field(default_factory=dict)     # nombre → {"x", "y", "salida"}
    arcos: list = field(default_factory=list)       # {"origen","destino","condicion","salida"}

    def a_json(self) -> str:
        return json.dumps({"schema": SCHEMA, "tipo": self.tipo, "entradas": self.entradas,
                           "salidas": self.salidas, "inicial": self.inicial,
                           "estados": self.estados, "arcos": self.arcos},
                          ensure_ascii=False, indent=1)

    @classmethod
    def desde_json(cls, texto: str) -> Diagrama:
        try:
            d = json_seguro.cargar(texto)
        except (TypeError, ValueError) as exc:
            raise _bad(_m("app.seq.f.e.json", msg=_campo(exc))) from None
        if not isinstance(d, dict) or d.get("schema") != SCHEMA:
            raise _bad(_m("app.seq.f.e.esquema", s=SCHEMA))
        try:
            g = cls(str(d["tipo"]), [str(x) for x in d["entradas"]],
                    [str(x) for x in d["salidas"]], str(d["inicial"]),
                    {str(k): {"x": int(v["x"]), "y": int(v["y"]), "salida": str(v.get("salida", ""))}
                     for k, v in d["estados"].items()},
                    [{"origen": str(a["origen"]), "destino": str(a["destino"]),
                      "condicion": str(a.get("condicion", "")),
                      "salida": None if a.get("salida") is None else str(a["salida"])}
                     for a in d["arcos"]])
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise _bad(_m("app.seq.f.e.incompleto", msg=_campo(exc))) from None
        if len(g.estados) > MAX_ESTADOS_DIAGRAMA:
            raise _bad(_m("app.seq.f.e.max_estados", n=MAX_ESTADOS_DIAGRAMA))
        return g

    # edición (la vista llama a estas; cada una valida lo que puede sin la máquina entera)
    def nuevo_estado(self, x: int, y: int, nombre: str | None = None) -> str:
        if len(self.estados) >= MAX_ESTADOS_DIAGRAMA:
            raise _bad(_m("app.seq.f.e.max_estados", n=MAX_ESTADOS_DIAGRAMA))
        k = len(self.estados)
        while nombre is None or nombre in self.estados:
            nombre = f"S{k}"
            k += 1
        F._nombre(nombre, _m("fsm.que.estado"))
        self.estados[nombre] = {"x": int(x), "y": int(y),
                                "salida": "0" * len(self.salidas) if self.tipo == "moore" else ""}
        if not self.inicial:
            self.inicial = nombre
        return nombre

    def renombrar(self, viejo: str, nuevo: str) -> None:
        F._nombre(nuevo, _m("fsm.que.estado"))
        if viejo not in self.estados:
            raise _bad(_m("app.seq.f.e.no_existe", e=_campo(viejo)))
        if nuevo != viejo and nuevo in self.estados:
            raise _bad(_m("app.seq.f.e.ya_existe", e=_campo(nuevo)))
        self.estados = {(nuevo if k == viejo else k): v for k, v in self.estados.items()}
        for a in self.arcos:
            a["origen"] = nuevo if a["origen"] == viejo else a["origen"]
            a["destino"] = nuevo if a["destino"] == viejo else a["destino"]
        if self.inicial == viejo:
            self.inicial = nuevo

    def borrar_estado(self, nombre: str) -> None:
        self.estados.pop(nombre, None)
        self.arcos = [a for a in self.arcos if nombre not in (a["origen"], a["destino"])]
        if self.inicial == nombre:
            self.inicial = next(iter(self.estados), "")

    def nuevo_arco(self, origen: str, destino: str, condicion: str, salida: str | None = None) -> None:
        for e in (origen, destino):
            if e not in self.estados:
                raise _bad(_m("app.seq.f.e.no_existe", e=_campo(e)))
        cond = str(condicion).replace(" ", "")
        if len(cond) != len(self.entradas) or set(cond) - set("01-"):
            raise _bad(_m("app.seq.f.e.condicion", n=len(self.entradas)))
        if self.tipo == "mealy":
            sal = str(salida or "").replace(" ", "")
            if len(sal) != len(self.salidas) or set(sal) - {"0", "1"}:
                raise _bad(_m("app.seq.f.e.salida_mealy", n=len(self.salidas)))
        else:
            sal = None
        self.arcos.append({"origen": origen, "destino": destino, "condicion": cond, "salida": sal})


def _cubos(combos: set[int], n: int) -> list[str]:
    """Cubos (patrones 0/1/-) que cubren exactamente ``combos``: primos por fusión y
    cobertura voraz. No se certifica mínimo; la exactitud la comprueba ``diagnosticar``."""
    if n == 0:
        return [""] if combos else []
    actuales = {format(c, f"0{n}b") for c in combos}
    primos: set[str] = set()
    while actuales:
        siguientes, usados = set(), set()
        lista = sorted(actuales)
        for i, a in enumerate(lista):
            for b in lista[i + 1:]:
                dif = [k for k in range(n) if a[k] != b[k]]
                if len(dif) == 1 and "-" not in (a[dif[0]], b[dif[0]]):
                    siguientes.add(a[:dif[0]] + "-" + a[dif[0] + 1:])
                    usados.update((a, b))
        primos |= actuales - usados
        actuales = siguientes

    def cubre(p: str) -> set[int]:
        return {c for c in combos if all(ch in ("-", b) for ch, b in zip(p, format(c, f"0{n}b")))}

    falta, out = set(combos), []
    for p in sorted(primos, key=lambda p: (-len(cubre(p)), p)):
        if cubre(p) & falta:
            out.append(p)
            falta -= cubre(p)
    return out


def diagrama_de_fsm(m: F.FSM, radio: int = 180) -> Diagrama:
    n = len(m.estados)
    est = {}
    for i, e in enumerate(m.estados):
        ang = 2 * math.pi * i / max(n, 1) - math.pi / 2
        est[e] = {"x": int(round(radio * (1 + math.cos(ang)))) + 60,
                  "y": int(round(radio * (1 + math.sin(ang)))) + 60,
                  "salida": m.salida[e] if m.tipo == "moore" else ""}
    arcos = []
    for e in m.estados:
        grupos: dict = {}
        for c in range(m.n_comb):
            clave = (m.siguiente[(e, c)], m.salida[(e, c)] if m.tipo == "mealy" else None)
            grupos.setdefault(clave, set()).add(c)
        for (dst, sal), combos in grupos.items():
            for p in _cubos(combos, len(m.entradas)):
                arcos.append({"origen": e, "destino": dst, "condicion": p, "salida": sal})
    return Diagrama(m.tipo, list(m.entradas), list(m.salidas), m.inicial, est, arcos)


def fsm_de_diagrama(d: Diagrama) -> tuple[F.FSM | None, F.Diagnostico]:
    estados = list(d.estados)
    arcos = [F.Arco(a["origen"], a["condicion"], a["destino"], a.get("salida")) for a in d.arcos]
    sm = {e: v.get("salida", "") for e, v in d.estados.items()} if d.tipo == "moore" else None
    diag = F.diagnosticar(d.tipo, d.entradas, d.salidas, estados, d.inicial, arcos, sm)
    if not diag.bien_formada:
        return None, diag
    return F.desde_arcos(d.tipo, d.entradas, d.salidas, estados, d.inicial, arcos, sm), diag


#: cabeceras del diagnóstico de un diagrama (la interfaz pasa las de su catálogo, DL-13 corte 16);
#: los mensajes de ``fsm.diagnosticar`` van tal cual
TEXTOS_DIAGNOSTICO: dict[str, str] = {
    "bien": _m("app.seq.f.d.bien"),
    "avisos": _m("app.seq.f.d.avisos"),
    "mal": _m("app.seq.f.d.mal"),
}


def diagnostico_texto(diag: F.Diagnostico, textos: Mapping[str, str] = TEXTOS_DIAGNOSTICO) -> str:
    if diag.bien_formada and not diag.mensajes:
        return textos["bien"]
    cab = textos["avisos"] if diag.bien_formada else textos["mal"]
    return lineas([cab] + [_m("app.seq.f.d.punto", m=m) for m in diag.mensajes])


def plantillas() -> list[str]:
    return list(P.PLANTILLAS)


def plantilla(nombre: str) -> F.FSM:
    if nombre not in P.PLANTILLAS:
        raise _bad(_m("app.seq.f.e.plantilla", n=_campo(nombre)))
    return P.PLANTILLAS[nombre]()


# -- minimización, síntesis, simulación, equivalencia ------------------------------------
def minimizacion(texto: str) -> tuple[str, str]:
    """(explicación, tabla reducida en texto)."""
    m = desde_texto(texto)
    mi = F.minimizar(m)
    ti = F.tabla_implicacion(m)
    lin = [_m("app.seq.f.min.particiones")] + [junto("  ", p) for p in mi.pasos]
    lin += ['', _m("app.seq.f.min.implicacion")] + [junto('  ', p) for p in ti.pasos]
    lin += ['', _m("app.seq.f.min.pares")]
    est = list(m.estados)
    if len(est) <= 16:
        for i in range(1, len(est)):
            celdas = []
            for j in range(i):
                par = (est[j], est[i])
                celdas.append("X" if par in ti.marcados else "✓")
            lin.append(f"  {est[i]:>6} " + " ".join(f"{c:^4}" for c in celdas))
        lin.append("         " + " ".join(f"{e:^4}" for e in est[:-1]))
    else:
        lin.append(_m("app.seq.f.min.grande"))
    clases_t = sorted(tuple(c) for c in F.clases_desde_pares(m.estados, ti.equivalentes))
    coinciden = clases_t == sorted(tuple(c) for c in mi.clases)
    lin += ['', _m("app.seq.f.min.clases", marca='✔' if coinciden else '✘',
                   c=' '.join('{' + ', '.join(c) + '}' for c in mi.clases))]
    cx = F.distinguir(m, mi.reducida)
    lin.append(_m("app.seq.f.min.reducida_ok") if cx is None
               else _m("app.seq.f.min.reducida_no", cx=_campo(cx)))
    return lineas(lin), a_texto(mi.reducida)


@dataclass(frozen=True)
class SintesisVista:
    texto: str
    ecuaciones: dict
    diseno: object | None      # DigitalDesign con biestables y puertas
    ok: bool


def sintesis(texto: str, codificacion: str = "binario", biestable: str = "D",
             no_usados: str = "indiferente", minimizar: bool = False) -> SintesisVista:
    m = desde_texto(texto)
    if minimizar:
        m = F.minimizar(m).reducida
    if codificacion not in S.METODOS:
        cod = {}
        for parte in codificacion.replace(";", ",").split(","):
            if "=" in parte:
                k, v = parte.split("=", 1)
                cod[k.strip()] = v.strip()
        codificacion = cod
    s = S.sintetizar(m, codificacion, biestable, no_usados)
    v = S.verificar(s)
    lin = list(s.pasos) + [""]
    lin.append(_m("app.seq.f.sin.tabla"))
    funcs = [f for f in s.ecuaciones if f not in m.salidas]
    cab = [_col("codigo"), _col("entrada"), "→", _col("siguiente"), _col("salida"), "|",
           " ".join(funcs)]
    viejo, celdas = ["  " + " ".join(cab)], []
    for fila in s.filas[:256]:
        exc = " ".join("X" if fila.excitacion[f] is None else str(fila.excitacion[f]) for f in funcs)
        viejo.append(f"  {fila.codigo:>6} {m.texto_comb(fila.comb):>7} → {fila.siguiente:>8} "
                     f"{fila.salida or '—':>6} | {exc}")
        celdas.append((fila.codigo, m.texto_comb(fila.comb), "→", fila.siguiente,
                       fila.salida or "—", "|", exc))
    lin.append(Tabla(cab, celdas, ">>><><<", "\n".join(viejo), sep=" ", sangria="  "))
    lin += ['', _m("app.seq.f.sin.ecuaciones")]
    ecs = {f: S.ecuacion_texto(e) for f, e in s.ecuaciones.items()}
    lin += [f"  {f} = {t}" for f, t in ecs.items()]
    lin += ['', _m("app.seq.f.sin.verif_ok") if v.ok else _m("app.seq.f.sin.verif_no", d=_campo(v.discrepancias[:3])),
            _m("app.seq.f.sin.equiv_ok") if v.equivalente else _m("app.seq.f.sin.equiv_no",
                                                                                                                                                                             cx=_campo(v.contraejemplo))]
    rec = S.recuperacion(s)
    if rec:
        lin.append("")
        lin.append(_m("app.seq.f.sin.no_usados"))
        for r in rec:
            lin.append(_m("app.seq.f.sin.atrapado" if r.sin_salida else "app.seq.f.sin.recupera",
                          c=r.codigo))
    diseno, ok_dib = None, False
    try:
        diseno = circuito_dibujado(s)
        cx = distinguir_esquema(diseno, m)
        ok_dib = cx is None
        lin.append(_m("app.seq.f.sin.dibujo_ok") if ok_dib
                   else _m("app.seq.f.sin.dibujo_no", cx=_campo(cx)))
    except ValidationError as exc:
        lin.append(_m("app.seq.f.sin.dibujo_nada", msg=detalle(exc)))
    return SintesisVista(lineas(lin), ecs, diseno, v.ok and v.equivalente and (ok_dib or diseno is None))


@dataclass(frozen=True)
class SimulacionVista:
    pasos: list            # PasoSim
    final: str
    texto: str
    senales: list          # (nombre, [valor por ciclo]) para el cronograma


def _secuencia(m: F.FSM, texto: str) -> list[int]:
    partes = texto.replace(",", " ").split()
    if not m.entradas:
        n = int(partes[0]) if partes else 8
        if not 0 <= n <= MAX_PASOS_SIM:
            raise _bad(_m("app.seq.f.e.ciclos_rango", n=MAX_PASOS_SIM))
        return [0] * n
    if len(partes) == 1 and len(m.entradas) == 1:
        partes = list(partes[0])
    if len(partes) > MAX_PASOS_SIM:
        raise _bad(_m("app.seq.f.e.ciclos_max", n=MAX_PASOS_SIM))
    return [m.combinacion(p) for p in partes]


def simulacion(texto: str, secuencia: str) -> SimulacionVista:
    m = desde_texto(texto)
    seq = _secuencia(m, secuencia)
    pasos, fin = F.simular(m, seq)
    cab = [_col(c) for c in ("ciclo", "estado", "entrada", "salida", "siguiente")]
    viejo, celdas = ["  ".join(cab)], []
    for p in pasos:
        viejo.append(f"{p.ciclo:>5}  {p.estado:>6}  {m.texto_comb(p.entrada):>7}  "
                     f"{p.salida or '—':>6}  {p.siguiente}")
        celdas.append((p.ciclo, p.estado, m.texto_comb(p.entrada), p.salida or "—", p.siguiente))
    lin = [Tabla(cab, celdas, ">>>><", "\n".join(viejo))]
    lin.append(_m("app.seq.f.sim.final_moore", e=fin, s=m.salida[fin]) if m.tipo == "moore"
               else _m("app.seq.f.sim.final", e=fin))
    senales = [("estado", [p.estado for p in pasos])]
    for k, x in enumerate(m.entradas):
        senales.append((x, [(p.entrada >> (len(m.entradas) - 1 - k)) & 1 for p in pasos]))
    for k, y in enumerate(m.salidas):
        senales.append((y, [int(p.salida[k]) for p in pasos]))
    return SimulacionVista(pasos, fin, lineas(lin), senales)


def equivalencia(texto_a: str, texto_b: str) -> str:
    a, b = desde_texto(texto_a), desde_texto(texto_b)
    try:
        cx = F.distinguir(a, b)
    except ValidationError as exc:
        return _m("app.seq.f.eq.error", msg=detalle(exc))
    if cx is None:
        return _m("app.seq.f.eq.si")
    pa, _ = F.simular(a, cx)
    pb, _ = F.simular(b, cx)
    cab = [_col("ciclo"), _col("a"), _col("b")]
    viejo, celdas = [f"{cab[0]}  {cab[1]}   {cab[2]}"], []
    for k, (x, y) in enumerate(zip(pa, pb)):
        viejo.append(f"{k:>5}  {x.estado:>8}/{x.salida or '—':<6}  {y.estado:>8}/{y.salida or '—'}")
        celdas.append((k, f"{x.estado:>8}/{x.salida or '—':<6}", f"{y.estado:>8}/{y.salida or '—'}"))
    lin = [_m("app.seq.f.eq.no", s=" ".join(a.texto_comb(c) for c in cx)),
           Tabla(cab, celdas, "><<", "\n".join(viejo))]
    if a.tipo == "moore" and b.tipo == "moore" and pa and pb and pa[-1].salida == pb[-1].salida:
        lin.append(_m("app.seq.f.eq.moore"))
    return lineas(lin)


def por_que(texto: str, codificacion: str = "binario", biestable: str = "D",
            no_usados: str = "indiferente", minimizar: bool = True):
    """«Muéstrame por qué» de la síntesis: traza E0 ``digital.fsm-synthesis``."""
    from academic_core.application.digital_lab import PorQueVista
    from academic_core.domain.execution import digital_fsm as D
    from academic_core.domain.execution import replay
    tr = D.explicar_sintesis(texto, codificacion, biestable, no_usados, minimizar)
    rep = replay(tr, D.reproducir).status
    lin = []
    for e in tr.events:
        k = e.kind.value
        if k in ("STEP", "WARNING"):
            lin.append(junto("⚠ " if k == "WARNING" else "", e.title))
            if e.why:
                lin.append(junto("    ", e.why))
        elif k == "RESULT":
            lin.append(_m("app.seq.t.resultado_traza", r=e.title))
        elif k == "ERROR":
            lin.append(junto("✘ ", e.error.message))
    for e in tr.checks():
        marca = {"PASS": "✔", "FAIL": "✘"}.get(e.check.status.value, "·")
        lin.append(junto(marca, " ", e.check.what, *((" (", e.check.detail, ")") if e.check.detail else ())))
    lin.append(_m("app.seq.a.traza_e0_verificacion_reproduccion", operation=_v(tr.operation), v=_v(tr.digest()[:16]),
                  value=_v(tr.verification.status.value), rep=_v(rep)))
    return PorQueVista(tr, lineas(lin), rep)


# -- circuito dibujado ⇄ FSM --------------------------------------------------------------
def circuito_dibujado(s: S.SintesisFSM, nombre: str = "fsm"):
    """``DigitalDesign`` con un biestable por bit (id = nombre del bit, reloj común ``CLK``),
    una entrada por entrada de la FSM, las puertas de cada ecuación (subexpresiones
    compartidas) y una salida por salida de la FSM (``out_<nombre>``)."""
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.boolean.expr import And, Const, Not, Or, Var, Xor
    from academic_core.domain.digital.drc import pines_biestable
    m = s.fsm
    d = DigitalDesign(nombre)
    ids = set(m.entradas) | set(s.bits) | {"CLK"}
    if len(ids) != len(m.entradas) + len(s.bits) + 1:
        raise _bad(_m("app.seq.c.e.nombres"))

    def entrada(eid: str, y: int, modo: dict | None = None):
        d.elements[eid] = {"type": "INPUT", "x": 1, "y": y, "mode": "const", "initial": "LOW",
                           "first": "HIGH", "start": "0.5", "period": "1", "count": 8,
                           "step": "1", "states": "HLH", **(modo or {})}

    entrada("CLK", 1, {"mode": "toggle", "start": "5", "period": "5", "count": 32})
    for k, x in enumerate(m.entradas):
        entrada(x, 4 + 3 * k)
    tipo_ff = BIESTABLE_EDITOR[s.biestable]
    ini = s.codigos[m.inicial]
    for k, b in enumerate(s.bits):
        d.elements[b] = {"type": tipo_ff, "x": 60, "y": 2 + 6 * k, "flanco": "asc",
                         "inicial": int(ini[k])}
    cache: dict = {}
    contador = {"n": 0}
    columnas: dict = {}

    def puerta(tipo: str, hijos: list[str], prof: int) -> str:
        contador["n"] += 1
        gid = f"g{contador['n']}"
        fila = columnas.get(prof, 0)
        columnas[prof] = fila + 1
        d.elements[gid] = {"type": tipo, "x": 10 + 9 * prof, "y": 1 + 4 * fila, "n": len(hijos)}
        for p, h in enumerate(hijos):
            d.wires.append((h, gid, p))
        return gid

    def red(e, prof=0) -> tuple[str, int]:
        if e in cache:
            return cache[e]
        if isinstance(e, Var):
            r = (e.name, 0)
        elif isinstance(e, Const):
            cid = f"k{e.value}"
            if cid not in d.elements:
                d.elements[cid] = {"type": f"CONST{e.value}", "x": 4, "y": 60 + 3 * e.value}
            r = (cid, 0)
        elif isinstance(e, Not):
            h, ph = red(e.arg)
            r = (puerta("NOT", [h], ph + 1), ph + 1)
        elif isinstance(e, (And, Or, Xor)):
            tipo = {And: "AND", Or: "OR", Xor: "XOR"}[type(e)]
            hs = [red(a) for a in e.args]
            while len(hs) > 8:                      # árbol de puertas de como mucho 8 entradas
                grupo, hs = hs[:8], hs[8:]
                pp = max(p for _, p in grupo) + 1
                hs.insert(0, (puerta(tipo, [h for h, _ in grupo], pp), pp))
            pp = max(p for _, p in hs) + 1
            r = (puerta(tipo, [h for h, _ in hs], pp), pp)
        else:
            raise _bad(_m("app.seq.c.e.operador", t=type(e).__name__))
        cache[e] = r
        return r

    for k, b in enumerate(s.bits):
        el = d.elements[b]
        for p, pin in enumerate(pines_biestable(el)):
            if pin == "CLK":
                d.wires.append(("CLK", b, p))
                continue
            f = f"{pin}{b[1:]}" if b.startswith("Q") and b[1:].isdigit() and f"{pin}{b[1:]}" in s.ecuaciones \
                else f"{pin}_{b}"
            if f not in s.ecuaciones:
                raise _bad(_m("app.seq.c.e.ecuacion", pin=pin, b=b))
            d.wires.append((red(s.ecuaciones[f])[0], b, p))
    for k, y in enumerate(m.salidas):
        oid = f"out_{y}"
        d.elements[oid] = {"type": "OUTPUT", "x": 72, "y": 2 + 4 * k}
        d.wires.append((red(s.ecuaciones[y])[0], oid, 0))
    d._revalidar(list(d.elements))
    return d


def fsm_de_esquema(diseno, reloj: str = "CLK", solo_alcanzables: bool = True) -> F.FSM:
    """FSM de un esquema con biestables, **simulándolo** en el motor ampliado: para cada
    código de los biestables (todos) y cada combinación de las demás entradas, se arranca
    con ese código, se leen las salidas antes del flanco y los biestables tras un flanco de
    ``reloj``. Con ``solo_alcanzables`` (por defecto) solo se recorren los códigos a los que
    se llega desde el inicial (búsqueda en anchura simulando): un código no usado en el que,
    p. ej., un SR recibe S = R = 1 no cuenta, porque no afecta al comportamiento desde el
    arranque. Todos los biestables tienen que ser del mismo flanco (de subida o de bajada) de
    ``reloj``; las asíncronas se admiten solo si PRE' y CLR' están atadas a 1 constante
    (inactivas). Falla cerrado si no, si algún biestable empieza en X, si alguna salida o
    biestable queda en X/U/Z en un código recorrido, o si hay demasiados bits. Los estados
    se llaman por el código (bits en el orden de los ids de los biestables)."""
    import copy

    from academic_core.domain.digital.drc import pines_biestable, secuenciales
    els, wires = diseno.datos_planos()
    ffs = secuenciales(els)
    if not ffs:
        raise _bad(_m("app.seq.t.e.sin_biestables"))
    if reloj not in els or els[reloj]["type"] != "INPUT":
        raise _bad(_m("app.seq.c.e.reloj", r=_campo(reloj)))
    src = {(dd, p): ss for ss, dd, p in wires}
    latches = [f for f in ffs if els[f]["type"] == "DLATCH"]
    if latches:
        raise _bad(_m("app.seq.c.e.latch", lista=", ".join(latches)))
    flancos = {els[f].get("flanco", "asc") for f in ffs}
    if len(flancos) > 1:
        raise _bad(_m("app.seq.c.e.flancos"))
    activo = flancos.pop()
    for f in ffs:
        e = els[f]
        pins = pines_biestable(e)
        if e.get("asincronas"):
            for nom in ("PRE'", "CLR'"):
                s_ = src.get((f, pins.index(nom)))
                if s_ is None or els[s_]["type"] != "CONST1":
                    raise _bad(_m("app.seq.c.e.asincrona", f=f, nom=nom))
        if src.get((f, pins.index("CLK"))) != reloj:
            raise _bad(_m("app.seq.c.e.dominio", f=f, r=_campo(reloj)))
    reposo, pulso = (0, 1) if activo == "asc" else (1, 0)
    entradas = sorted(k for k, e in els.items() if e["type"] == "INPUT" and k != reloj)
    salidas = sorted(k for k, e in els.items() if e["type"] == "OUTPUT")
    if len(ffs) + len(entradas) > MAX_BITS_ESQUEMA:
        raise _bad(_m("app.seq.c.e.max_bits", n=MAX_BITS_ESQUEMA))
    origen = diseno.plano().origen
    nombres = {k: origen.get(k, k) for k in entradas}
    nf, ne = len(ffs), len(entradas)
    sig, sal = {}, {}

    def leer(v, que):
        if v not in ("0", "1"):
            raise _bad(_m("app.seq.c.e.valor", que=que, v=_campo(v)))
        return v

    ini = "".join(str(els[f].get("inicial", 0)) for f in ffs)
    if "X" in ini:
        raise _bad(_m("app.seq.c.e.inicial_x"))
    todos = [format(c, f"0{nf}b") for c in range(1 << nf)]
    pendientes = [ini] if solo_alcanzables else list(todos)
    vistos = set(pendientes)
    while pendientes:
        bits = pendientes.pop()
        d2 = copy.deepcopy(diseno)
        for f, b in zip(ffs, bits):
            fid = origen.get(f, f)
            d2.elements[fid]["inicial"] = int(b)
        for comb in range(1 << ne):
            h0 = {nombres[x]: (comb >> (ne - 1 - k)) & 1 for k, x in enumerate(entradas)}
            h0[reloj] = reposo
            v0 = d2.evaluar_secuencial([h0])
            v1 = d2.evaluar_secuencial([h0, {**h0, reloj: pulso}])
            nuevo = _Compuesto((leer(v1[f], _m("app.seq.c.que.desde", f=f, b=bits)) for f in ffs), "")
            sig[(bits, comb)] = nuevo
            sal[(bits, comb)] = _Compuesto((leer(v0[o], _m("app.seq.c.que.en", o=o, b=bits)) for o in salidas), "")
            if nuevo not in vistos:
                vistos.add(nuevo)
                pendientes.append(nuevo)
    estados = [e for e in todos if e in vistos]
    moore = all(len({sal[(e, c)] for c in range(1 << ne)}) == 1 for e in estados)
    tabla_sig = {e: [sig[(e, c)] for c in range(1 << ne)] for e in estados}
    if moore:
        return F.desde_tabla("moore", entradas, salidas, estados, ini, tabla_sig,
                             {e: sal[(e, 0)] for e in estados})
    return F.desde_tabla("mealy", entradas, salidas, estados, ini, tabla_sig,
                         {e: [sal[(e, c)] for c in range(1 << ne)] for e in estados})


def distinguir_esquema(diseno, m: F.FSM, reloj: str = "CLK") -> list | None:
    """Secuencia que distingue el esquema de la FSM (``None`` = equivalentes desde los
    iniciales). Entradas y salidas se emparejan por nombre (salida ``out_Y`` ↔ ``Y``)."""
    c = fsm_de_esquema(diseno, reloj)
    if list(c.entradas) != sorted(m.entradas):
        raise _bad(_m("app.seq.c.e.entradas", c=_campo(list(c.entradas)), m=_campo(list(m.entradas))))
    orden_s = [f"out_{y}" if f"out_{y}" in c.salidas else y for y in m.salidas]
    if sorted(orden_s) != list(c.salidas):
        raise _bad(_m("app.seq.c.e.salidas", c=_campo(list(c.salidas)), m=_campo(list(m.salidas))))
    # reordenar las entradas de la FSM como las del esquema (alfabético) y sus salidas
    perm_e = [list(m.entradas).index(x) for x in c.entradas]
    perm_s = [list(c.salidas).index(o) for o in orden_s]
    n = len(m.entradas)

    def comb_m(cc: int) -> int:
        bits = format(cc, f"0{n}b") if n else ""
        out = ["0"] * n
        for k, j in enumerate(perm_e):
            out[j] = bits[k]
        return int("".join(out), 2) if n else 0

    def sal_c(x: str) -> str:
        return "".join(x[j] for j in perm_s)

    sig = {e: [c.siguiente[(e, cc)] for cc in range(c.n_comb)] for e in c.estados}
    if c.tipo == "moore":
        salc = {e: sal_c(c.salida[e]) for e in c.estados}
    else:
        salc = {e: [sal_c(c.salida[(e, cc)]) for cc in range(c.n_comb)] for e in c.estados}
    c2 = F.desde_tabla(c.tipo, list(c.entradas), list(m.salidas), list(c.estados), c.inicial,
                       sig, salc)
    sigm = {e: [m.siguiente[(e, comb_m(cc))] for cc in range(m.n_comb)] for e in m.estados}
    salm = ({e: m.salida[e] for e in m.estados} if m.tipo == "moore" else
            {e: [m.salida[(e, comb_m(cc))] for cc in range(m.n_comb)] for e in m.estados})
    m2 = F.desde_tabla(m.tipo, list(c.entradas), list(m.salidas), list(m.estados), m.inicial,
                       sigm, salm)
    if m2.tipo != c2.tipo:
        # comparar como Mealy: la salida Moore se repite en cada combinación
        def mealy(x: F.FSM) -> F.FSM:
            if x.tipo == "mealy":
                return x
            return F.desde_tabla("mealy", list(x.entradas), list(x.salidas), list(x.estados),
                                 x.inicial, {e: [x.siguiente[(e, cc)] for cc in range(x.n_comb)]
                                             for e in x.estados},
                                 {e: [x.salida[e]] * x.n_comb for e in x.estados})
        m2, c2 = mealy(m2), mealy(c2)
    return F.distinguir(m2, c2)


# -- bloques ---------------------------------------------------------------------------------
def contador_asincrono(n: int, sentido: str = "asc", modulo: int | None = None, tpd: str = "1",
                       periodo: str = "20", pulsos: int = 16, ancho_minimo: str | None = None
                       ) -> tuple[str, list]:
    """(texto, señales para el cronograma: (nombre, [(t, valor)…])). Avisa de las muestras
    tomadas en mitad del rizado y, con ``ancho_minimo``, de los pulsos demasiado estrechos."""
    bs = A.contador(n, sentido, modulo, tpd)
    sim = A.simular(bs, periodo, pulsos, ancho_minimo or None)
    sentido_m = _m("app.seq.b.c.asc" if sentido == "asc" else "app.seq.b.c.desc")
    lin = [(_m("app.seq.b.c.titulo_mod", n=n, sentido=sentido_m, m=campo(modulo), tpd=_escrito(tpd))
            if modulo else _m("app.seq.b.c.titulo", n=n, sentido=sentido_m, tpd=_escrito(tpd))),
           _m("app.seq.b.c.asentados", l=lista([int(c, 2) for c in sim.asentados], " "))]
    if sim.transitorios:
        lin.append(_m("app.seq.b.c.transitorios", n=len(sim.transitorios)))
        for t, c, dur in sim.transitorios[:40]:
            lin.append(_m("app.seq.b.c.transitorio", t=campo(t), c=c, v=int(c, 2), d=campo(dur)))
    if sim.sin_asentar:
        lin.append(_m("app.seq.b.c.rizado", n=len(sim.sin_asentar),
                      l=Compuesto([_m("app.seq.b.c.muestra", t=campo(t), c=c)
                                   for t, c in sim.sin_asentar[:5]], ", ")))

    def lectura(codigos):
        return lista([c if "X" in c else int(c, 2) for c in codigos], " ")

    if sim.violaciones:
        lin.append(_m("app.seq.b.c.estrechos", n=len(sim.violaciones)))
        lin += [_m("app.seq.b.c.violacion", v=v) for v in sim.violaciones[:20]]
        lin.append(_m("app.seq.b.c.conservadora", l=lectura(sim.asentados_x)))
        try:
            lec = A.lecturas_posibles(bs, periodo, pulsos, ancho_minimo)
            lin.append(_m("app.seq.b.c.enumerada", n=len(lec.caminos), l=lectura(lec.asentados_x)))
        except ValidationError as exc:
            lin.append(_m("app.seq.b.c.enumerada_no", msg=detalle(exc)))
    lin.append(_m("app.seq.b.c.cambios", l=Compuesto(
        [_m("app.seq.b.c.cambio", t=campo(e.t), n=e.nombre, v=e.valor)
         for e in sim.eventos[:60] if e.nombre != "CLK"], "; ")))
    senales = [("CLK", [(e.t, e.valor) for e in sim.eventos if e.nombre == "CLK"])]
    for nm in sim.nombres:
        senales.append((nm, [(e.t, e.valor) for e in sim.eventos if e.nombre == nm]))
    return lineas(lin), senales


def memoria(organizacion: str, chip: str = "", lineas: str = "") -> str:
    """Dimensionado de una memoria («4k × 8»): palabras, bits, líneas; con ``chip``, cómo se
    hace con chips más pequeños (bancos y decodificador); el chip DRAM cuadrado si se puede;
    con ``lineas``, el multiplexado de direcciones."""
    o = MEM.organizacion(organizacion)
    lin = [_m("app.seq.b.mem.org", o=o.texto(), p=o.palabras, a=o.ancho, b=o.bits_totales,
              d=o.bits_dir)]
    try:
        c = MEM.organizacion_cuadrada(o)
        lin.append(_m("app.seq.b.mem.cuadrado", c=c.columnas, lc=c.lineas_columna,
                      pc=c.palabras_por_columna, mx=c.muxes, ld=c.lineas_desplazamiento))
    except ValidationError as exc:
        lin.append(_m("app.seq.b.mem.cuadrado_no", msg=detalle(exc)))
    if chip.strip():
        a = MEM.ampliacion(chip, o)
        datos = {"ch": a.chip.texto(), "par": a.en_paralelo, "b": a.bancos, "n": a.chips,
                 "l0": a.lineas_comunes[0], "l1": a.lineas_comunes[-1]}
        lin.append(_m("app.seq.b.mem.chips", dec=_campo(a.decodificador),
                      ld=", ".join(a.lineas_decodificador), **datos) if a.decodificador
                   else _m("app.seq.b.mem.chips_sin", **datos))
    if lineas.strip():
        r = MEM.multiplexado_direcciones(o.palabras, int(lineas))
        lin.append(_m("app.seq.b.mem.multiplexado", n=_escrito(lineas), b=r["bits_direccion"],
                      v=r["veces"], l=lista(r["bits_por_vez"], " + ")))
    return Compuesto(lin, "\n")              # «lineas» es aquí el argumento


def fifo(profundidad: int, ancho: int, operaciones: str) -> str:
    """``operaciones``: «push 5, pop, push 3 pop, …» (push y pop en un mismo flanco: juntos)."""
    ops = []
    for trozo in operaciones.split(","):
        pal = trozo.split()
        if not pal:
            continue
        push = pop = 0
        dato = None
        i = 0
        while i < len(pal):
            if pal[i].lower() == "push":
                push = 1
                try:
                    dato = int(pal[i + 1], 0)
                except (IndexError, ValueError):
                    raise _bad(_m("app.seq.b.fifo.sin_dato", t=trozo.strip())) from None
                i += 2
            elif pal[i].lower() == "pop":
                pop = 1
                i += 1
            else:
                raise _bad(_m("app.seq.b.fifo.op", t=pal[i]))
        ops.append((push, pop, dato))
    f = MEM.FIFO(profundidad, ancho)
    cab = [_col(c) for c in ("flanco", "operacion", "sale", "cuenta", "llena", "vacia",
                             "contenido")]
    anchos = (6, 15, 4, 6, 5, 5, 0)
    celdas, fin = [], []

    def si_no(v: bool):
        return _m("app.seq.b.si" if v else "app.seq.b.no")

    for k, (push, pop, dato) in enumerate(ops):
        try:
            s = f.flanco(push, pop, dato)
        except Exception as exc:  # noqa: BLE001 - desbordamiento: se dice y se para
            # sin el código del error («FIFO_OVERFLOW: …»), como los demás informes
            fin.append(_m("app.seq.b.fifo.error", k=f"{k:>6}", msg=detalle(exc)))
            break
        op = " + ".join(x for x in (f"push {dato}" if push else "", "pop" if pop else "") if x) or "—"
        celdas.append((k, op, "" if s is None else s, f.cuenta, si_no(f.llena), si_no(f.vacia),
                       str(list(f.contenido()))))
    viejo = [f"{cab[0]}  {cab[1]:<15}  {cab[2]}  {cab[3]}  {cab[4]}  {cab[5]}  {cab[6]}"]
    viejo += [f"{k:>6}  {op:<15}  {sa:>4}  {cu:>6}  {ll:>5}  {va:>5}  {co}"
              for k, op, sa, cu, ll, va, co in celdas]
    lin = [Tabla(cab, celdas, "><>>>><", "\n".join(viejo), anchos=anchos)] + fin
    return lineas(lin)


def _col(clave: str):
    """La cabecera de una columna de tabla (``app.seq.col.*``)."""
    return _m(f"app.seq.col.{clave}")


def _escrito(x: str):
    """Un valor que escribió el usuario y se repite tal cual: número (con la región en la
    interfaz) si su texto es exactamente el escrito; si no (``1e6``, espacios), el texto."""
    try:
        return campo(Decimal(x), lambda _: x)
    except ArithmeticError:
        return x


def _fijo(v: Decimal, cifras: int):
    """``f"{v:.{cifras}f}"`` como campo (el número redondeado, que da el mismo texto)."""
    return campo(Decimal(format(v, f".{cifras}f")))


def _g6(v: Decimal):
    """``f"{v:.6g}"`` como campo: número si es decimal sin exponente; si no, ese texto."""
    t = format(v, ".6g")
    return campo(Decimal(t), lambda _: t)


def metaestabilidad(etapas: int, f_clk: str, f_dato: str, tpd: str, t_setup: str, tau: str,
                    t_w: str, objetivo_anios: str = "") -> str:
    r = META.mtbf_sincronizador(etapas, f_clk, f_dato, tpd, t_setup, tau, t_w)
    lin = [_m("app.seq.m.tr", t=cientifico(r.t_resolucion, 6)),
           _m("app.seq.m.exponente", e=_fijo(r.exponente, 4), c=cientifico(r.tasa_capturas)),
           _m("app.seq.m.mtbf", s=cientifico(r.mtbf_s), a=cientifico(r.mtbf_anios)),
           _m("app.seq.m.modelo")]
    if objetivo_anios.strip():
        try:
            obj = Decimal(objetivo_anios) * Decimal(365 * 24 * 3600)
        except ArithmeticError:
            raise _bad(_m("app.seq.m.e.objetivo", x=objetivo_anios.strip())) from None
        n = META.etapas_necesarias(obj, f_clk, f_dato, tpd, t_setup, tau, t_w)
        lin.append(_m("app.seq.m.etapas", o=_escrito(objetivo_anios), n=n) if n
                   else _m("app.seq.m.etapas_mas", o=_escrito(objetivo_anios)))
        tr = META.resolucion_para_mtbf(obj, tau, t_w, f_clk, f_dato)
        lin.append(_m("app.seq.m.tr_necesario", t=cientifico(tr, 6)))
    return lineas(lin)


def sincronizador_continuo(inicial: str, cambios: str, periodo: str, flancos: str, tcq: str,
                           t_setup: str, tau: str, t0: str, ruido: str = "") -> str:
    """Sincronizador de dos etapas con el modelo **continuo** de resolución
    (``META.sincronizador_continuo``; con ``ruido`` = σ, también ``resolucion_con_ruido``)."""
    try:
        ini, nf = int(inicial.strip()), int(flancos.strip())
    except ValueError:
        raise _bad(_m("app.seq.m.e.enteros")) from None
    cs = [c for c in cambios.replace(",", " ").split() if c]
    r = META.sincronizador_continuo(ini, cs, periodo, nf, tcq, t_setup, tau, t0)
    disp = Decimal(periodo) - Decimal(tcq) - Decimal(t_setup)
    lin = [_m("app.seq.m.c.flancos", lista=lista(r.tiempos), d=campo(disp)),
           _m("app.seq.m.c.modelo")]
    for k, res in enumerate(r.resoluciones):
        if res is None:
            continue
        cab = {"k": k + 1, "d": campo(res.delta)}
        if not res.metaestable:
            lin.append(_m("app.seq.m.c.fuera", **cab))
        else:
            tr = _m("app.seq.m.c.nunca") if res.t_resolucion is None else _g6(res.t_resolucion)
            v = "—" if res.valor is None else str(res.valor)
            lin.append(_m("app.seq.m.c.tarde" if k in r.fallos else "app.seq.m.c.a_tiempo",
                          **cab, t=tr, v=v))
        if ruido.strip():
            rr = META.resolucion_con_ruido(res.delta, tau, t0, ruido, disp)
            lin.append(_m("app.seq.m.c.ruido", s=_escrito(ruido), p=_fijo(rr.p_nuevo, 4),
                          q=cientifico(rr.p_sin_resolver)))
    lin.append(_m("app.seq.m.c.primera", b=r.primera))
    lin.append(_m("app.seq.m.c.salida_x" if r.fallos else "app.seq.m.c.salida", b=r.salida))
    lin.append(_m("app.seq.m.c.probabilidad",
                  p=cientifico(META.probabilidad_sin_resolver(disp, tau, t0, periodo))))
    return lineas(lin)


def sincronizador(inicial: str, cambios: str, periodo: str, flancos: str, etapas: str,
                  t_setup: str, t_hold: str) -> str:
    """Salidas posibles de un sincronizador (``META.sincronizador_posibles``) en texto.
    ``cambios``: instantes separados por comas o espacios."""
    def entero(v, que):
        try:
            return int(str(v).strip())
        except ValueError:
            raise _bad(_m("app.seq.m.e.entero", que=que)) from None
    cs = [c for c in cambios.replace(",", " ").split() if c]
    r = META.sincronizador_posibles(entero(inicial, _m("app.seq.m.que.inicial")), cs, periodo,
                                    entero(flancos, _m("app.seq.m.que.flancos")),
                                    entero(etapas, _m("app.seq.m.que.etapas")),
                                    t_setup, t_hold)
    lin = [_m("app.seq.m.s.flancos", lista=lista(r.flancos)),
           _m("app.seq.m.s.ideal", b=r.ideal)]
    if r.violaciones:
        lin.append(_m("app.seq.m.s.violaciones",
                      lista=lista(k + 1 for k in r.violaciones)))
    else:
        lin.append(_m("app.seq.m.s.sin_violaciones"))
    lin.append(_m("app.seq.m.s.salidas", n=len(r.trayectorias)))
    lin += [_m("app.seq.m.s.trayectoria", b=t) for t in r.trayectorias]
    if r.metaestable:
        lin.append(_m("app.seq.m.s.metaestable",
                      lista=lista(k + 1 for k in r.metaestable)))
    lin.append(_m("app.seq.m.s.supuesto"))
    return lineas(lin)


_EJEMPLO_TEMPORIZACION = """entradas: E
salidas: Y
reg R1 tcd=30 tpd=50 ts=60 th=20
reg R2 tcd=30 tpd=50 ts=60 th=20
comb C tcd=25 tpd=40
E -> R1
R1 -> C
C -> R2
R2 -> Y"""


def red_de_texto(texto: str) -> T.Red:
    """Red de temporización desde texto: líneas ``entradas: A B``, ``salidas: Y``,
    ``reg NOMBRE tcd=.. tpd=.. ts=.. th=.. [reloj=..]``, ``comb NOMBRE tcd=.. tpd=..`` y
    conexiones ``ORIGEN -> DESTINO[, DESTINO...]``. ``#`` empieza un comentario."""
    entradas: list[str] = []
    salidas: list[str] = []
    comps, cons = [], []
    for n, bruta in enumerate(texto.splitlines(), 1):
        lin = bruta.split("#", 1)[0].strip()
        if not lin:
            continue
        low = lin.lower()
        if low.startswith(("entradas:", "salidas:")):
            nombres = lin.split(":", 1)[1].replace(",", " ").split()
            (entradas if low.startswith("entradas") else salidas).extend(nombres)
        elif "->" in lin:
            o, ds = (x.strip() for x in lin.split("->", 1))
            destinos = [d for d in ds.replace(",", " ").split() if d]
            if not o or not destinos:
                raise _bad(_linea(n, _m("app.seq.t.e.conexion")))
            cons += [(o, d) for d in destinos]
        else:
            pal = lin.split()
            tipo = pal[0].lower()
            if tipo not in ("reg", "comb") or len(pal) < 2:
                raise _bad(_linea(n, _m("app.seq.t.e.no_se_entiende_red", lin=lin)))
            vals = {}
            for kv in pal[2:]:
                if "=" not in kv:
                    raise _bad(_linea(n, _m("app.seq.t.e.clave_valor", kv=kv)))
                k, v = kv.split("=", 1)
                vals[k.strip().lower()] = v.strip()
            pedidas = ("tcd", "tpd", "ts", "th") if tipo == "reg" else ("tcd", "tpd")
            sobra = set(vals) - set(pedidas) - ({"reloj"} if tipo == "reg" else set())
            falta = [k for k in pedidas if k not in vals]
            if sobra or falta:
                raise _bad(_linea(n, _m("app.seq.t.e.necesita_reg" if tipo == "reg"
                                        else "app.seq.t.e.necesita", n=pal[1],
                                        lista=", ".join(pedidas))))
            try:
                if tipo == "reg":
                    comps.append(T.registro(pal[1], vals["tcd"], vals["tpd"], vals["ts"],
                                            vals["th"], vals.get("reloj", 0)))
                else:
                    comps.append(T.combinacional(pal[1], vals["tcd"], vals["tpd"]))
            except ValidationError as exc:
                raise _bad(_linea(n, detalle(exc))) from None
    if not comps:
        raise _bad(_m("app.seq.t.e.sin_componentes"))
    return T.crear_red(comps, entradas, salidas, cons)


#: la primera línea es un comentario (traducible); el resto es el lenguaje de la red: sus
#: palabras clave («reloj», «latch», «nivel=alto»…) no se traducen
_EJEMPLO_DOS_FASES = junto(_m("app.seq.t.ejemplo_dos_fases"), """
reloj P1 periodo=20 subida=0 bajada=9
reloj P2 periodo=20 subida=10 bajada=19
latch L1 tcd=0 tpd=1 tcdq=0 tpdq=1 ts=1 th=0 reloj=P1 nivel=alto
latch L2 tcd=0 tpd=1 tcdq=0 tpdq=1 ts=1 th=0 reloj=P2 nivel=alto
comb C1 tcd=0 tpd=14
comb C2 tcd=0 tpd=2
L1 -> C1
C1 -> L2
L2 -> C2
C2 -> L1""")

_CLAVES_STA = {"reloj": ("periodo", "subida", "bajada"),
               "ff": ("tcd", "tpd", "ts", "th", "reloj"),
               "latch": ("tcd", "tpd", "tcdq", "tpdq", "ts", "th", "reloj"),
               "entrada": ("reloj", "min", "max"),
               "salida": ("reloj", "max")}
_OPCIONALES_STA = {"reloj": (), "ff": ("flanco",), "latch": ("nivel", "pulso"), "entrada": ("flanco",),
                   "salida": ("min", "flanco")}


def _es_sta(texto: str) -> bool:
    return any(lin.split("#", 1)[0].strip().lower().split(" ", 1)[0] in ("reloj", "ff", "latch", "entrada", "salida")
               for lin in texto.splitlines()) or any(
        lin.split("#", 1)[0].strip().lower().startswith("incertidumbre")
        for lin in texto.splitlines())


def red_sta_de_texto(texto: str) -> STA.RedSTA:
    """Red con fases de reloj y latches desde texto: ``reloj P periodo=.. subida=..
    bajada=..``, ``ff F tcd=.. tpd=.. ts=.. th=.. reloj=P [flanco=asc|desc]``,
    ``latch L tcd=.. tpd=.. tcdq=.. tpdq=.. ts=.. th=.. reloj=P [nivel=alto|bajo]
    [pulso=..]``, ``comb C tcd=.. tpd=..``, ``entradas: ..`` (sin restricción) y ``ORIGEN -> DESTINO``.
    Entradas y salidas externas con restricción: ``entrada E reloj=P min=.. max=..
    [flanco=asc|desc]`` (cambia entre min y max tras el flanco) y ``salida O reloj=P max=..
    [min=..] [flanco=asc|desc]`` (el dato max antes del flanco y estable hasta min antes).
    Incertidumbre de reloj: ``incertidumbre U`` (una vez; ver ``sta.crear_red``)."""
    rel, els, ent, cons = [], [], [], []
    incert = None
    for n, bruta in enumerate(texto.splitlines(), 1):
        lin = bruta.split("#", 1)[0].strip()
        if not lin:
            continue
        low = lin.lower()
        if low.startswith("entradas:"):
            ent += lin.split(":", 1)[1].replace(",", " ").split()
            continue
        if low.startswith("salidas:"):
            continue                       # las salidas no se analizan con fases
        if low.split()[0] == "metaestabilidad":
            continue                       # la lee _meta_de_texto
        if low.replace("=", " ").split()[0] == "incertidumbre":
            pal = lin.replace("=", " ").split()
            if len(pal) != 2:
                raise _bad(_linea(n, _m("app.seq.t.e.incert_forma")))
            if incert is not None:
                raise _bad(_linea(n, _m("app.seq.t.e.incert_dos")))
            incert = pal[1]
            continue
        if "->" in lin:
            o, ds = (x.strip() for x in lin.split("->", 1))
            destinos = [d for d in ds.replace(",", " ").split() if d]
            if not o or not destinos:
                raise _bad(_linea(n, _m("app.seq.t.e.conexion")))
            cons += [(o, d) for d in destinos]
            continue
        pal = lin.split()
        tipo = pal[0].lower()
        if tipo == "reg":
            raise _bad(_linea(n, _m("app.seq.t.e.usa_ff")))
        if tipo not in ("reloj", "ff", "latch", "comb", "entrada", "salida") or len(pal) < 2:
            raise _bad(_linea(n, _m("app.seq.t.e.no_se_entiende", lin=lin)))
        vals = {}
        for kv in pal[2:]:
            if "=" not in kv:
                raise _bad(_linea(n, _m("app.seq.t.e.clave_valor", kv=kv)))
            k, v = kv.split("=", 1)
            vals[k.strip().lower()] = v.strip()
        pedidas = _CLAVES_STA.get(tipo, ("tcd", "tpd"))
        opc = _OPCIONALES_STA.get(tipo, ())
        if set(vals) - set(pedidas) - set(opc) or any(k not in vals for k in pedidas):
            raise _bad(_linea(n, _m("app.seq.t.e.necesita_opc" if opc else "app.seq.t.e.necesita",
                                    n=pal[1], lista=", ".join(pedidas), opc=", ".join(opc))))
        try:
            if tipo == "reloj":
                rel.append(STA.reloj(pal[1], vals["periodo"], vals["subida"], vals["bajada"]))
            elif tipo == "ff":
                els.append(STA.ff(pal[1], vals["tcd"], vals["tpd"], vals["ts"], vals["th"],
                                  vals["reloj"], vals.get("flanco", "asc")))
            elif tipo == "latch":
                els.append(STA.latch(pal[1], vals["tcd"], vals["tpd"], vals["tcdq"], vals["tpdq"],
                                     vals["ts"], vals["th"], vals["reloj"],
                                     vals.get("nivel", "alto"), vals.get("pulso")))
            elif tipo == "entrada":
                els.append(STA.entrada_ext(pal[1], vals["reloj"], vals["min"], vals["max"],
                                           vals.get("flanco", "asc")))
            elif tipo == "salida":
                els.append(STA.salida_ext(pal[1], vals["reloj"], vals["max"], vals.get("min", 0),
                                          vals.get("flanco", "asc")))
            else:
                els.append(STA.comb(pal[1], vals["tcd"], vals["tpd"]))
        except ValidationError as exc:
            raise _bad(_linea(n, detalle(exc))) from None
    return STA.crear_red(rel, els, ent, cons, incertidumbre=incert or 0)


def _meta_de_texto(texto: str) -> dict | None:
    """Línea opcional ``metaestabilidad tau=.. t0=.. intervalo=..`` (en las unidades de la
    red): constantes del biestable y tiempo medio entre cambios de las entradas asíncronas."""
    meta = None
    for n, bruta in enumerate(texto.splitlines(), 1):
        lin = bruta.split("#", 1)[0].strip()
        if not lin or lin.lower().split()[0] != "metaestabilidad":
            continue
        if meta is not None:
            raise _bad(_linea(n, _m("app.seq.t.e.meta_dos")))
        meta = _meta_de_claves(lin.split()[1:], n)
    return meta


def _meta_de_claves(pares, linea: int | None = None) -> dict:
    def donde(msg):
        return msg if linea is None else _linea(linea, msg)

    vals = {}
    for kv in pares:
        if "=" not in kv:
            raise _bad(donde(_m("app.seq.t.e.clave_valor", kv=kv)))
        k, v = kv.split("=", 1)
        vals[k.strip().lower()] = v.strip()
    if set(vals) != {"tau", "t0", "intervalo"}:
        raise _bad(donde(_m("app.seq.t.e.meta_forma")))
    return vals


def _dec(x: Fraction) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 28
        return Decimal(x.numerator) / Decimal(x.denominator)


def _lineas_sincronizador(red: STA.RedSTA, pm, escala: Fraction, meta: dict | None) -> list:
    """Tiempo de resolución disponible y, con constantes, probabilidad y MTBF."""
    tr = STA.resolucion_disponible(red, pm.elemento, escala)
    if tr is None:
        return []
    e = red.elementos[pm.elemento]
    T = red.relojes[e.reloj].periodo * escala
    lin = [_m("app.seq.t.tr_u" if red.incertidumbre else "app.seq.t.tr", n=pm.elemento,
              t=_tt(tr))]
    if meta is None:
        return lin
    try:
        Td = _dec(T)
        p = META.probabilidad_sin_resolver(_dec(tr), meta["tau"], meta["t0"], Td)
        m = META.mtbf_periodos(Td, meta["tau"], meta["t0"], meta["intervalo"], _dec(tr))
    except ValidationError as exc:
        return lin + [_m("app.seq.t.sin_estimacion", n=pm.elemento, msg=detalle(exc))]
    lin.append(_m("app.seq.t.mtbf", n=pm.elemento, tau=meta["tau"], t0=meta["t0"],
                  i=meta["intervalo"], p=cientifico(p), m=cientifico(m.mtbf_s)))
    return lin


def _informe_sta(red: STA.RedSTA, periodo: str = "", meta: dict | None = None) -> str:
    t = _tt
    escala = Fraction(1)
    if periodo.strip():
        try:
            nuevo = Fraction(periodo.strip())
        except (ValueError, ZeroDivisionError):
            raise _bad(_m("app.seq.t.e.periodo_numero")) from None
        if nuevo <= 0:
            raise _bad(_m("app.seq.t.e.periodo_positivo"))
        escala = nuevo / red.periodo
    inf = STA.analizar(red, escala)
    ref = next(iter(red.relojes))
    varios = len({r.periodo for r in red.relojes.values()}) > 1
    cab = (_m("app.seq.t.periodo_ref", t=t(inf.periodo), r=ref) if varios
           else _m("app.seq.t.periodo", t=t(inf.periodo)))
    lin = [junto(cab, _m("app.seq.t.escaladas")) if escala != 1 else cab]
    for r in red.relojes.values():
        if varios:
            lin.append(_m("app.seq.t.reloj_periodo", n=r.nombre, t=t(r.periodo * escala),
                          s=t(r.subida * escala), b=t(r.bajada * escala)))
        else:
            lin.append(_m("app.seq.t.reloj", n=r.nombre, s=t(r.subida * escala),
                          b=t(r.bajada * escala)))
    if red.incertidumbre:
        lin.append(_m("app.seq.t.incert", u=t(red.incertidumbre)))
    if varios:
        lin.append(_m("app.seq.t.hiper", t=t(inf.hiper)))
    if not inf.converge:
        lin.append(_m("app.seq.t.mal", msg=inf.motivo))
    else:
        def donde(p, clave):
            return [_m(clave, l=t(p.lanzamiento), c=t(p.cierre))] if varios else []

        def ventanas(lista, p):
            mias = [q for q in lista if (q.origen, q.destino) == (p.origen, p.destino)]
            malas = sum(q.holgura < 0 for q in mias)
            return ([_m("app.seq.t.falla_ventanas", m=malas, n=len(mias))]
                    if varios and 0 < malas < len(mias) else [])

        def holgura(p):
            return _m("app.seq.t.holgura_ok" if p.holgura >= 0 else "app.seq.t.holgura_mal",
                      o=p.origen, d=p.destino, h=t(p.holgura))

        def captura(p):
            if varios:
                return donde(p, "app.seq.t.peor_captura")
            if p.k > 0:
                return [_m("app.seq.t.captura_despues", k=p.k)]
            if p.k == 0:
                return [_m("app.seq.t.captura_mismo")]
            return [_m("app.seq.t.captura_antes", k=-p.k)]

        externas = [e for e in red.elementos.values() if e.tipo in ("ent", "sal")]
        for e in externas:
            r = red.relojes[e.reloj]
            fl = "subida" if e.modo == "asc" else "bajada"
            if e.tipo == "ent":
                lin.append(_m(f"app.seq.t.ent_{fl}", n=e.nombre, a=t(e.tcd), b=t(e.tpd),
                              r=r.nombre))
            else:
                lin.append(_m(f"app.seq.t.sal_{fl}", n=e.nombre, a=t(e.ts), b=t(-e.th),
                              r=r.nombre))
        lin.append(_m("app.seq.t.setup_cab"))
        lin += [junto(holgura(p), *captura(p), *ventanas(inf.setup_ventanas, p))
                for p in inf.setup]
        lin.append(_m("app.seq.t.hold_cab"))
        lin += [junto(holgura(p), *donde(p, "app.seq.t.peor_cierre"),
                      *ventanas(inf.hold_ventanas, p)) for p in inf.hold]
        for j, v in inf.prestamo.items():
            lin.append(_m("app.seq.t.prestamo_varios" if varios else "app.seq.t.prestamo",
                          n=j, t=t(v)))
        lin.append(_m("app.seq.t.cumple") if inf.cumple
                   else _m("app.seq.t.no_cumple", msg=inf.motivo))
    for pm in STA.puntos_de_metaestabilidad(red):
        lin.append(_m("app.seq.t.meta_sinc" if pm.sincronizador else "app.seq.t.meta_pon",
                      n=pm.elemento, lista=", ".join(pm.entradas)))
        lin += _lineas_sincronizador(red, pm, escala, meta)
    if meta is not None and not any(pm.sincronizador for pm in STA.puntos_de_metaestabilidad(red)):
        lin.append(_m("app.seq.t.meta_sin_sinc"))
    pe = STA.periodo_exacto(red)
    quien = _m("app.seq.t.del_reloj", r=ref) if varios else ""
    if pe.vacio:
        lin.append(_m("app.seq.t.min_no_hay", q=quien))
    else:
        lin.append(_m("app.seq.t.min", q=quien, t=t(pe.minimo)) if pe.minimo > 0
                   else _m("app.seq.t.min_cero", q=quien))
        if pe.maximo is not None:
            lin.append(_m("app.seq.t.max", q=quien, t=t(pe.maximo)))
        lin.append(_m("app.seq.t.exacto"))
    ps = STA.periodo_exacto(red, solo_setup=True)
    if (ps.vacio, ps.minimo, ps.maximo) != (pe.vacio, pe.minimo, pe.maximo):
        if ps.vacio:
            lin.append(_m("app.seq.t.solo_setup_no", q=quien))
        elif ps.maximo is not None:
            lin.append(_m("app.seq.t.solo_setup_max", q=quien, t=t(ps.minimo), m=t(ps.maximo)))
        else:
            lin.append(_m("app.seq.t.solo_setup", q=quien, t=t(ps.minimo)))
    return lineas(lin)


def red_sta_de_esquema(diseno, periodo: str, t_setup: str, t_hold: str, fases: str = "",
                       retardo: str = "1", externas: str = "",
                       incertidumbre: str = "") -> STA.RedSTA:
    """Red de temporización con fases desde el esquema del lienzo.

    - Cada entrada que llega a un pin CLK es un reloj, con ``periodo`` salvo que ``fases``
      diga otro: ``NOMBRE=subida/bajada[@periodo]; ...`` da sus flancos (y su periodo);
      sin dato, sube en 0 y baja en T/2. El periodo que se informa y se escala es el de un
      reloj con el periodo general (si todos llevan el suyo, el del primero).
    - Puertas: bloque combinacional con tcd = mín(tplh, tphl) y tpd = máx (su retardo del
      lienzo; sin retardo propio, ``retardo``).
    - Biestables: tcd = tpd = su retardo (o ``retardo``), ``t_setup`` y ``t_hold`` comunes,
      flanco el suyo; sus entradas de dato (D, T, J/K, S/R) se comprueban todas.
    - Latches D (``DLATCH``): latch de ``seq.sta`` con EN → Q y D → Q iguales a su retardo,
      transparente con EN = 1 (``asc``) o EN = 0 (``desc``); EN es el reloj.
    - ``externas``: restricciones de entradas y salidas del esquema, separadas por «;»:
      ``A: CLK min=1 max=3`` (la entrada A cambia entre 1 y 3 tras la subida de CLK) y
      ``Y: CLK max=3 min=-1`` (la salida Y la captura otro circuito en la subida de CLK y
      necesita el dato 3 antes y estable hasta 1 después; ``min`` es opcional, 0); añade
      ``bajada`` para el flanco de bajada. Las entradas sin restricción alimentan sin
      comprobarse y las salidas sin restricción no se analizan.
    - ``incertidumbre``: incertidumbre de reloj (vacío = 0), como en ``sta.crear_red``.
    - Falla cerrado si un reloj no sale directamente de una entrada, si hay tres estados,
      drenador abierto, pull-up o bus compartido, o si un PRE'/CLR' no está atado a una
      constante (las asíncronas no se analizan)."""
    from academic_core.domain.digital.drc import (
        FLIPFLOPS,
        GATES,
        TRISTATE,
        pines_biestable,
    )
    els, wires = diseno.datos_planos()
    origen = diseno.plano().origen
    nombre = {k: origen.get(k, k) for k in els}
    src = {(d, p): s_ for s_, d, p in wires}
    relojes: dict = {}
    for k, e in els.items():
        t = e["type"]
        if t in TRISTATE or t in ("PULLUP", "BUS") or (t in GATES and e.get("od") is True):
            raise _bad(_m("app.seq.t.e.tres_estados", n=nombre[k]))
    ffs = [k for k, e in els.items() if e["type"] in FLIPFLOPS]
    if not ffs:
        raise _bad(_m("app.seq.t.e.sin_biestables"))
    for f in ffs:
        pins = pines_biestable(els[f])
        c = src.get((f, pins.index("CLK")))
        if c is None or els[c]["type"] != "INPUT":
            raise _bad(_m("app.seq.t.e.clk_generado", n=nombre[f]))
        relojes[c] = None
        if els[f].get("asincronas"):
            for pin in ("PRE'", "CLR'"):
                s_ = src.get((f, pins.index(pin)))
                if s_ is None or els[s_]["type"] not in ("CONST0", "CONST1"):
                    raise _bad(_m("app.seq.t.e.asincrona", n=nombre[f], pin=pin))
    T_ = STA._f(periodo, _m("app.seq.t.que.periodo"))
    dadas = {}
    for trozo in fases.replace(",", ";").split(";"):
        if not trozo.strip():
            continue
        if "=" not in trozo or "/" not in trozo:
            raise _bad(_m("app.seq.t.e.fases_forma", x=trozo.strip()))
        nom, sb = (x.strip() for x in trozo.split("=", 1))
        sb, _, per = sb.partition("@")
        sub, baj = (x.strip() for x in sb.split("/", 1))
        dadas[nom] = (sub, baj, per.strip())
    por_nombre = {nombre[c]: c for c in relojes}
    relojes_txt = ", ".join(sorted(por_nombre)) or _m("app.seq.t.ninguna")
    for nom in dadas:
        if nom not in por_nombre:
            raise _bad(_m("app.seq.t.e.fases_reloj", x=nom, lista=relojes_txt))
    rel = []
    for c in relojes:
        sub, baj, per = dadas.get(nombre[c], ("0", str(T_ / 2), ""))
        rel.append(STA.reloj(nombre[c], STA._f(per, STA._q("periodo", nombre[c])) if per else T_,
                             sub, baj))
    # el de referencia (el primero) es uno con el periodo general, si lo hay
    rel.sort(key=lambda r: r.periodo != T_)
    restr = _externas_de_texto(externas)
    entradas_l = {nombre[k]: k for k, e in els.items() if k not in relojes and e["type"] == "INPUT"}
    salidas_l = {nombre[k]: k for k, e in els.items() if e["type"] == "OUTPUT"}
    elementos, cons = [], []
    def externa(msg):
        return _bad(_m("app.seq.t.externas", msg=msg))

    for nom, (rk, flanco, vals) in restr.items():
        if rk not in por_nombre:
            raise externa(_m("app.seq.t.e.ext_reloj", x=rk, lista=relojes_txt))
        if nom in entradas_l:
            if set(vals) - {"min", "max"} or not {"min", "max"} <= set(vals):
                raise externa(_m("app.seq.t.e.ext_entrada", n=nom))
        elif nom in salidas_l:
            if set(vals) - {"min", "max"} or "max" not in vals:
                raise externa(_m("app.seq.t.e.ext_salida", n=nom))
            if (salidas_l[nom], 0) not in src:
                raise externa(_m("app.seq.t.e.ext_sin_conectar", n=nom))
        else:
            raise externa(_m("app.seq.t.e.ext_no_es", n=nom))
        try:
            if nom in entradas_l:
                elementos.append(STA.entrada_ext(nom, rk, vals["min"], vals["max"], flanco))
            else:
                k = salidas_l[nom]
                elementos.append(STA.salida_ext(nom, rk, vals["max"], vals.get("min", 0), flanco))
                cons.append((nombre[src[(k, 0)]], nom))
        except ValidationError as exc:
            raise externa(detalle(exc)) from None
    ent = [nombre[k] for k, e in els.items() if k not in relojes and nombre[k] not in restr
           and e["type"] in ("INPUT", "CONST0", "CONST1")]

    def par(e):
        r = e.get("retardo", retardo)
        a, b = (r, r) if not isinstance(r, (list, tuple)) else r
        que = _m("app.seq.t.que.retardo")
        a, b = STA._f(a, que), STA._f(b, que)
        return min(a, b), max(a, b)

    for k, e in els.items():
        t = e["type"]
        if t in GATES:
            cd, pd = par(e)
            elementos.append(STA.comb(nombre[k], cd, pd))
            for p in range(e["n"]):
                if (k, p) not in src:
                    raise _bad(_m("app.seq.t.e.pines", n=nombre[k]))
                cons.append((nombre[src[(k, p)]], nombre[k]))
        elif t in FLIPFLOPS:
            cd, pd = par(e)
            rk = nombre[src[(k, pines_biestable(e).index("CLK"))]]
            if t == "DLATCH":
                # latch por nivel: EN → Q y D → Q con el mismo retardo del lienzo
                elementos.append(STA.latch(nombre[k], cd, pd, cd, pd, t_setup, t_hold, rk,
                                           "alto" if e.get("flanco", "asc") == "asc" else "bajo"))
            else:
                elementos.append(STA.ff(nombre[k], cd, pd, t_setup, t_hold, rk,
                                        e.get("flanco", "asc")))
            for p, pin in enumerate(pines_biestable(e)):
                if pin in ("CLK", "PRE'", "CLR'"):
                    continue
                if (k, p) not in src:
                    raise _bad(_m("app.seq.t.e.pin", n=nombre[k], pin=pin))
                cons.append((nombre[src[(k, p)]], nombre[k]))
    for o, d in cons:
        if o in por_nombre:
            raise _bad(_m("app.seq.t.e.reloj_dato", d=d, o=o))
    return STA.crear_red(rel, elementos, ent, cons,
                         incertidumbre=incertidumbre.strip() or 0)


def _externas_de_texto(texto: str) -> dict:
    """``NOMBRE: RELOJ clave=valor ... [bajada]; ...`` → {nombre: (reloj, flanco, valores)}."""
    out: dict = {}
    for trozo in texto.split(";"):
        if not trozo.strip():
            continue
        forma = _bad(_m("app.seq.t.externas", msg=_m("app.seq.t.e.ext_forma", x=trozo.strip())))
        if ":" not in trozo:
            raise forma
        nom, resto = (x.strip() for x in trozo.split(":", 1))
        pal = resto.split()
        if not nom or not pal:
            raise forma
        flanco, vals = "asc", {}
        for x in pal[1:]:
            if x.lower() == "bajada":
                flanco = "desc"
            elif "=" in x:
                k, v = x.split("=", 1)
                vals[k.strip().lower()] = v.strip()
            else:
                raise _bad(_m("app.seq.t.externas", msg=_m("app.seq.t.e.ext_kv", x=x)))
        if nom in out:
            raise _bad(_m("app.seq.t.externas", msg=_m("app.seq.t.e.ext_dos", n=nom)))
        out[nom] = (pal[0], flanco, vals)
    return out


def temporizacion_lienzo(diseno, periodo: str, t_setup: str, t_hold: str, fases: str = "",
                         retardo: str = "1", externas: str = "", incertidumbre: str = "",
                         metaestabilidad: str = "") -> str:
    """Análisis con fases (``seq.sta``) del esquema del lienzo (:func:`red_sta_de_esquema`).
    ``metaestabilidad``: «tau=.. t0=.. intervalo=..» (vacío: sin estimación del MTBF)."""
    red = red_sta_de_esquema(diseno, periodo, t_setup, t_hold, fases, retardo, externas,
                             incertidumbre)
    meta = _meta_de_claves(metaestabilidad.replace(",", " ").split()) \
        if metaestabilidad.strip() else None
    cab = _m("app.seq.t.lienzo", lista=Compuesto(
        [_m("app.seq.t.elemento", n=e.nombre, tipo=e.tipo) for e in red.elementos.values()],
        ", "))
    return lineas([cab, _informe_sta(red, meta=meta)])


def temporizacion(texto: str, periodo: str = "", tcd_de: str = "") -> str:
    """Análisis de temporización (``T.analizar``) y desfase tolerable (``T.desfase_tolerable``)
    de una red escrita en texto (:func:`red_de_texto`). Con relojes con nombre, biestables
    ``ff`` o latches, el análisis con fases (:func:`red_sta_de_texto`, ``seq.sta``).
    ``tcd_de``: componente del que dar el tcd mínimo que cumple todos los hold."""
    if _es_sta(texto):
        if tcd_de.strip():
            raise _bad(_m("app.seq.t.e.tcd_un_reloj"))
        return _informe_sta(red_sta_de_texto(texto), periodo, _meta_de_texto(texto))
    red = red_de_texto(texto)
    inf = T.analizar(red)
    per = None
    if periodo.strip():
        try:
            per = Decimal(periodo.strip())
        except Exception:  # noqa: BLE001 - texto no numérico
            raise _bad(_m("app.seq.t.e.periodo_numero")) from None
        if not per.is_finite() or per <= 0:
            raise _bad(_m("app.seq.t.e.periodo_positivo"))
    c = campo
    lin = []
    if inf.periodo_minimo is not None:
        lin.append(_m("app.seq.t.r.min", t=c(inf.periodo_minimo), msg=inf.motivo))
    else:
        lin.append(_m("app.seq.t.r.min_no_hay", msg=inf.motivo))
    if inf.setup:
        lin.append(_m("app.seq.t.r.setup_cab"))
        lin += [_m("app.seq.t.r.setup", o=r.origen, d=r.destino, v=c(r.valor), det=r.detalle) for r in inf.setup]
        lin.append(_m("app.seq.t.r.hold_cab"))
        lin += [_m("app.seq.t.holgura_ok" if r.valor >= 0 else "app.seq.t.holgura_mal", o=r.origen, d=r.destino,
                   h=c(r.valor)) for r in inf.hold]
    if per is not None and inf.setup:
        peor = max(r.valor for r in inf.setup)
        lin.append(_m("app.seq.t.r.con_t_ok" if per >= peor else "app.seq.t.r.con_t_mal",
                      t=c(per), h=c(per - peor)))
    if inf.setup_entrada is not None:
        lin.append(_m("app.seq.t.r.entradas", s=c(inf.setup_entrada), h=c(inf.hold_entrada)))
    for o in inf.tpd_salida:
        lin.append(_m("app.seq.t.r.salida", o=o, tpd=c(inf.tpd_salida[o]),
                      tcd=c(inf.tcd_salida[o])))
    for (e, o), (tc, tp) in inf.combinacional.items():
        lin.append(_m("app.seq.t.r.camino", e=e, o=o, tcd=c(tc), tpd=c(tp)))
    if all(c_.tipo != "reg" or c_.reloj == 0 for c_ in red.componentes.values()):
        d = T.desfase_tolerable(red, per)
        if d.tolerable is not None:
            if d.setup is not None:
                lin.append(_m("app.seq.t.r.desfase", d=c(d.tolerable), h=c(d.hold),
                              s=c(d.setup)))
            else:
                lin.append(_m("app.seq.t.r.desfase_hold" if per is not None
                              else "app.seq.t.r.desfase_sin_t", d=c(d.tolerable), h=c(d.hold)))
            if d.tolerable < 0:
                lin.append(_m("app.seq.t.r.negativo"))
    else:
        lin.append(_m("app.seq.t.r.sin_desfase"))
    if tcd_de.strip():
        m = T.tcd_minimo(red, tcd_de.strip())
        lin.append(_m("app.seq.t.r.tcd", n=tcd_de.strip(), t=c(m)) if m is not None
                   else _m("app.seq.t.r.tcd_ninguno", n=tcd_de.strip()))
    return lineas(lin)


def tablas_biestable(tipo: str) -> str:
    t = B.tipo_valido(tipo)
    pines = B.PINES[t]
    filas = [tuple(ent[p] for p in pines) + (q, _m("app.seq.b.bie.prohibido") if qs is None
                                              else qs)
             for ent, q, qs in B.tabla_caracteristica(t)]
    viejo = ["  " + " ".join(pines) + "  Q  Q⁺"]
    viejo += ["  " + " ".join(str(x) for x in f[:-2]) + f"  {f[-2]}  {f[-1]}" for f in filas]
    lin = [_m("app.seq.b.bie.titulo", t=t), _m("app.seq.b.bie.caracteristica"),
           Tabla(list(pines) + ["Q", "Q⁺"], filas, "<" * (len(pines) + 2), "\n".join(viejo),
                 sep=" ", sangria="  ")]
    lin += [_m("app.seq.b.bie.excitacion"), '  Q  Q⁺  ' + ' '.join(pines)]
    for q, qs, exc in B.tabla_excitacion(t):
        lin.append(f"  {q}  {qs}   " + " ".join("X" if exc[p] is None else str(exc[p]) for p in pines))
    return lineas(lin)


def ventana_maestro_esclavo(retardos: str) -> str:
    """Setup y hold mínimos exactos (modelo de eventos) del D maestro-esclavo de puertas
    (``seq.maestro_esclavo``). ``retardos``: ``inv=3 g1=2 ...`` (las demás puertas, 1)."""
    from academic_core.domain.digital.seq import maestro_esclavo as ME
    r = {}
    for kv in retardos.replace(",", " ").split():
        if "=" not in kv:
            raise _bad(_m("app.seq.b.me.e.retardo", kv=kv, lista=", ".join(ME.PUERTAS)))
        k, v = kv.split("=", 1)
        r[k.strip()] = v.strip()
    v = ME.ventana_d_maestro_esclavo(r)
    def t(x):
        return campo(x, STA.texto)

    def lado(m, incluido):
        return _m("app.seq.b.me.ge" if incluido else "app.seq.b.me.gt", t=t(m))

    return lineas([
        _m("app.seq.b.me.titulo"),
        _m("app.seq.b.me.setup", l=lado(v.setup, v.setup_incluido), c=t(v.cota_setup)),
        _m("app.seq.b.me.hold", l=lado(v.hold, v.hold_incluido), c=t(v.cota_hold)),
        _m("app.seq.b.me.exacto", p=t(v.paso / 2), m=t(v.maximo), q=t(v.paso))])


def maestro_esclavo(d: str, clk: str) -> str:
    d, clk = d.replace(" ", ""), clk.replace(" ", "")
    if len(d) != len(clk) or set(d + clk) - {"0", "1"} or not d:
        raise _bad(_m("app.seq.b.me.e.d"))
    out = B.maestro_esclavo_d(list(zip(map(int, d), map(int, clk))))
    ref = B.simular_biestable("D", [{"CLK": int(c), "D": int(x)} for x, c in zip(d, clk)])
    cab, nota = [_col("inst"), "D", "CLK", "Qm", "Q"], _m("app.seq.b.me.nota_d")
    celdas = [(k, x, c, o["Qm"], o["Q"]) for k, (x, c, o) in enumerate(zip(d, clk, out))]
    viejo = [f"{cab[0]}  D  CLK  Qm  Q   {nota}"]
    viejo += [f"{k:>4}  {x}  {c:>3}  {qm:>2}  {q}" for k, x, c, qm, q in celdas]
    lin = [Tabla(cab, celdas, ">>>><", "\n".join(viejo), nota=nota)]
    igual = [o["Q"] for o in out] == [q for q, _ in ref]
    lin.append(_m("app.seq.b.me.coincide", marca="✔" if igual else "✘"))
    return lineas(lin)


def maestro_esclavo_jk(j: str, k: str, clk: str) -> str:
    """JK maestro-esclavo de puertas (disparo por pulso) y, al lado, el JK de flanco de bajada
    de comportamiento: donde difieren es por la captura de unos."""
    j, k, clk = (x.replace(" ", "") for x in (j, k, clk))
    if not (len(j) == len(k) == len(clk)) or set(j + k + clk) - {"0", "1"} or not j:
        raise _bad(_m("app.seq.b.me.e.jk"))
    out = B.maestro_esclavo_jk(list(zip(map(int, j), map(int, k), map(int, clk))))
    ref = B.simular_biestable("JK", [{"CLK": int(c), "J": int(a), "K": int(b)}
                                     for a, b, c in zip(j, k, clk)], 0, "desc")
    cab = [_col("inst"), "J", "K", "CLK", "Qm", "Q", _col("flanco_bajada"), ""]
    nota = _m("app.seq.b.me.nota_jk")
    viejo, celdas = [f"{cab[0]}  J  K  CLK  Qm  Q   {cab[6]}   {nota}"], []
    for n, (a, b, c, o, (qr, _)) in enumerate(zip(j, k, clk, out, ref)):
        marca = _m("app.seq.b.me.captura") if o["Q"] != qr else ""
        viejo.append(f"{n:>4}  {a}  {b}  {c:>3}  {o['Qm']:>2}  {o['Q']}   {qr:>7}{marca}")
        celdas.append((n, a, b, c, o["Qm"], o["Q"], qr, marca))
    lin = [Tabla(cab, celdas, ">>>>>>><", "\n".join(viejo), nota=nota)]
    if any(o["Q"] != qr for o, (qr, _) in zip(out, ref)):
        lin.append(_m("app.seq.b.me.difiere"))
    else:
        lin.append(_m("app.seq.b.me.igual"))
    return lineas(lin)


def diagrama_de_fsm_desde_texto(texto: str):
    """Parsea una FSM en texto y construye su diagrama (puente aplicación→dominio)."""
    from academic_core.domain.digital.seq import texto as FT

    return diagrama_de_fsm(FT.desde_texto(texto))
