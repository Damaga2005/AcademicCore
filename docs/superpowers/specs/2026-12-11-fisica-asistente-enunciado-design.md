# Diseno: asistente de enunciado de Fisica (recomendador + borrador de datos)

Fecha: 2026-12-11. Ambito: `domain/circuits/physics/enunciado.py` y su
gancho en `ui/physics_lab.py`. Corte elegido por el usuario (opcion 1):
dado el texto de un enunciado, proponer la operacion y pre-rellenar el
JSON para que el usuario solo confirme y calcule.

## Contexto

El laboratorio resuelve 198 operaciones registradas, pero el usuario debe
elegir la operacion entre 198 y transcribir los datos con las claves
exactas de la muestra (el motor no inventa datos: `MISSING_INPUT`).
No existe hoy ningun recomendador ni patron equivalente en el repo.

## Diseno

- Determinista, sin LLM, sin red y sin dependencias nuevas.
- Indice por operacion: tokens del identificador, del modulo, del
  docstring y de las claves de su muestra canonica, mas una tabla curada
  de alias ES/CA (frases de examen -> operacion) con peso alto.
- Puntuacion insensible a acentos/mayusculas: alias (10+longitud) +
  coincidencias de tokens ponderadas por fuente (id 3, modulo/claves 2,
  docstring 1). Devuelve top-5 con los terminos que han casado; texto
  sin coincidencias -> sin sugerencia (nunca una operacion al azar).
- Extraccion de datos contra las claves de la muestra de la operacion
  sugerida: numeros con unidad y contexto. Solo se asigna si la unidad
  es compatible con la clave (con conversion corta m/cm/mm/nm/km,
  kg/g, s/min/h, m/s-km/h, eV-J, rad-grados) o si el contexto contiene
  tokens de la clave de forma univoca. Lo ambiguo o sin unidad queda en
  `sin_asignar`; las claves de la muestra no cubiertas, en `faltantes`.
- UI: panel «Enunciado» con boton «Sugerir operacion y datos»; pone el
  bloque y la operacion en los selectores, fusiona lo extraido sobre la
  muestra en el editor JSON y anuncia en la pill los datos que faltan.

## Limites (fuera de este corte)

- No interpreta figuras/dibujos, PDF, fotos ni OCR.
- No descompone ejercicios multiparte: una sugerencia por texto.
- La extraccion no repara redacciones ambiguas: pre-rellena, el usuario
  confirma antes de calcular (el sello del motor no cambia).
- El recomendador no es una operacion del registro: no entra en
  `OPERACIONES` ni en la auditoria 198/198.

## Verificacion

Tests con casos nombrados (cruce de rio, pendulo de Huygens, ciclo Otto,
efecto fotoelectrico, RC, Schrodinger con datos completos) mas bordes:
texto vacio, texto sin coincidencias, datos insuficientes (no inventa)
y navegacion real del panel con qtbot.

## v2 (2026-12-11): mejora del parser

Medida antes/decidir con una bateria de enunciados dificiles (catala,
ingles, numeros en palabras, grados/litros, fracciones, siglas,
multiparte). Cambios:

- Recomendacion: ponderacion IDF por token sobre el indice completo
  (docstring entero), stemming ligero ES/CA aplicado igual a indice y
  consulta, sinonimos ES/CA/EN canonizados (massa/mass -> masa,
  velocitat/speed -> velocidad, ressort/spring/molla -> muelle,
  pendol -> pendulo...), alias de siglas en mayusculas (MAS, MCU,
  MCUA, MRU, MRUA) y reranking de la sugerencia final por cobertura de
  la extraccion entre las 5 candidatas.
- Apartados: `recomendar_por_apartados` segmenta por (a)/(b)/apartado
  y el borrador y la pill de la UI resumen la sugerencia por apartado.
- Extraccion: numeros en palabras (ES/CA/EN, sin contar articulos),
  fracciones a/b, guarda anti-digito-embebido (omega0/v0 ya no generan
  un 0 espurio), ventana de contexto corta para valores sin unidad,
  subíndices alfa-numericos (v0/vmax/omega0) y grupos de unidades
  completos con compuestos (m/s, rad/s, m/s2, kg/m3), volumen
  (litros), presion, fuerza, potencia y temperatura con conversion
  grados centigrados -> K; las claves de simbolo simple (V, T, p, t)
  solo se asignan por grupo implicito o por contexto.
- Casos que la bateria dejo corregidos: reparto de la extraccion de Schrödinger
  entre claves e_/v0_, "periodo 2 s" ya no va a omega0_rad_s, y la
  clave g (gravedad) ya no se confunde con gramos.

## v3 (2026-12-11): simbolos, notacion y selectores

Segunda bateria deliberadamente danina (griegas, ×10^n, miles,
dos masas con subindices, selector modo en palabras, apartados
numericos, enunciado conceptual sin datos). Cambios:

- `_normalizar` traduce simbolos griegos a nombre (omega, theta,
  pi, lambda, delta, alfa...), super/subindices y la notacion
  ×10^n / ×10^-n a exponente `e`; la extraccion trabaja sobre el
  texto normalizado y sin marcadores de apartado.
- Numeros: miles con punto (1.500), fracciones y paso `pi`/`pi/n`
  con filtro de solape (el 3 de pi/3 ya no compite como numero suelto).
- Selectores de texto (modo/tipo): se asignan desde el enunciado por
  tokens del valor o por sinonimos («uniformemente acelerado» ->
  mcua); bonus por subindice numerico de la clave en el contexto
  (m1/m2); los valores sin unidad ni contexto ya no ensucian
  `sin_asignar`.
- Apartados numericos `1)`/`2)` ademas de a/b, y
  `proponer_borrador_apartados`: un borrador completo por apartado.
- Alias conceptuales nuevos (radio de giro/variable -> rotacion con
  radio variable) y `sin` como stopword (deja de puntuar coseno a
  los ids con-sin-rozamiento).
- Casos que la bateria dejo corregidos: 2x10^3 kg ya no se parte en
  2/3 sueltos, 1.500 kg ya no es 1.5, theta = pi/3 ya no da 171.9
  grados ni queda sin asignar, y el periodo no va a omega0.