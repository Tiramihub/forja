# Plan de la fase 8: los pendientes de v1

**Estado:** aprobado (2026-11-12), con todas las propuestas; cerrado el mismo día (ver el cierre al final).

Forja v1 está cerrada (`docs/cierre-v1.md`). Esta fase recoge los dos pendientes que necesitan
código y un plan: el **calendario de noticias** (pendiente desde la fase 5) y **Pattern Scalp**
(aplazado de la fase 5 a la 7, que no lo incluyó). Los que dependen de Adrián (MT4, Docker, Oracle
y Telegram) no entran: el código ya está listo para ellos.

Si se aprueba, se añade la fase 8 a §15 con su ADR.

## Qué queda hecho al cerrar la fase

1. **Calendario de noticias**: el historial de eventos económicos (hora, moneda, importancia) en
   el almacén, sacado del calendario de MetaTrader 5, más la opción de importar un CSV propio.
2. **Pausa por noticias**: un nodo del Guardian que no deja abrir (y, si se pide, cierra) en una
   ventana alrededor de los eventos importantes de las monedas del símbolo. Va en el motor y en el
   EA, con paridad real. Es la «hora de noticias» de §10 que quedó pendiente en la fase 5.
3. **La regla de noticias de las prop firms**, que hoy solo avisa de que no se simula, pasa a
   comprobarse contra el calendario.
4. **Pattern Scalp**: un nodo que busca en el pasado los tramos que más se parecen al actual
   (correlación de Pearson), mira qué pasó después y da una probabilidad de subida bayesiana,
   combinada con una cadena de Markov sobre los últimos movimientos. En el motor y en el EA, con
   golden y paridad real.
5. **Las «velas del futuro» de Pattern Scalp**, solo como **proyección medida en el Quant Lab**
   (ADR-0019): el camino medio de los tramos parecidos se dibuja después de la última vela, y el
   Quant Lab mide cuánto acierta. Nunca entra en el motor como dato.

**Lo que no entra:** usar el valor publicado de cada noticia (dato real frente a previsión) para
operar, que sería otra estrategia y necesitaría datos que el calendario solo tiene después del
evento; y cualquier promesa sobre la proyección de Pattern Scalp.

## Lo que ya hay y se reutiliza

- El script de exportación de MT5 (`exportar_barras`) y el arranque del terminal por línea de
  comandos: el calendario se exporta igual.
- El almacén con su manifiesto, y la zona horaria del servidor del importador de MT5.
- El Guardian en el motor y en el EA (`guardian.j2`), con sus bloqueos por barra (`g_bloqueo`).
- El patrón de los nodos de IA: la prueba de lookahead, el golden en MT5 y la paridad real.
- El Quant Lab, que ya mide indicadores y señales por su capacidad de predecir.

## 1. Calendario de noticias (`core/data/calendario.py`, `mql/scripts/`)

- **El problema de la paridad.** El calendario económico de MQL5 (`CalendarValueHistory`) solo
  funciona en línea: en el Strategy Tester devuelve un error y una lista vacía. Un EA que lo use
  directamente no filtra nada en el backtest, y la paridad no se cumpliría.
- **La solución.** Un script MQL5 (`ForjaCalendario.mq5`) que corre en el terminal conectado a la
  cuenta demo y escribe el historial de eventos en `Common\Files\Forja\calendario.csv`: hora del
  servidor, moneda, importancia, id y nombre del evento. Forja lo importa al almacén en UTC.
- **Solo la hora de los eventos programados**, que se publica con antelación: filtrar «30 minutos
  antes de un evento» no mira el futuro. No se usan el dato real ni la previsión.
- **CSV propio, opcional**: el mismo formato, para quien prefiera otra fuente (pregunta 6 del plan
  de la fase 6).
- `forja datos calendario --desde AAAA-MM-DD` lo exporta e importa; el panel de Datos enseña qué
  periodo cubre.

## 2. Pausa por noticias (`guardian.pausa_noticias`)

- **Parámetros:** minutos antes y después del evento, importancia mínima (alta por defecto),
  monedas (por defecto, las del símbolo: XAUUSD → USD; EURUSD → EUR y USD), y si cierra lo
  abierto antes del evento.
- **En el motor**, como los demás bloqueos del Guardian: las barras dentro de la ventana no abren.
  Con «cerrar», sale a mercado en la primera barra de la ventana.
- **En el EA:** en el tester lee `calendario.csv` de la carpeta común (el mismo que usó el motor);
  en vivo usa el calendario de MT5 en línea, con el CSV como reserva si no responde.
- **Sin calendario**, el nodo no compila (ni backtest, ni validación, ni exportación). **Si el
  calendario empieza después que los datos**, el backtest y la validación lo avisan: antes de esa
  fecha la pausa no actúa. (Cambio de la revisión del cierre: el plan decía que no se podría
  exportar; el EA lee el CSV al arrancar y, sin él, lo dice en el diario.)

## 3. La regla de noticias de las prop firms (`core/propfirm`)

- Las operaciones abiertas o cerradas dentro de la ventana de noticias del perfil cuentan como
  incumplimiento, con su fecha y su evento en el informe. Sin calendario, sigue el aviso de hoy.

## 4. Pattern Scalp (`core/indicators/patrones.py`, nodo `ia.pattern_scalp`)

- **Los tramos parecidos.** En cada barra *t*, el patrón son los últimos *L* retornos
  normalizados. Se buscan los *K* tramos del pasado con mayor correlación de Pearson, **solo entre
  los que ya conocen su desenlace**: un tramo que termina en *j* entra si *j + H ≤ t* (*H*: las
  barras que se miran después). Esa es la condición que impide el lookahead.
- **La probabilidad bayesiana.** De esos *K* vecinos, cuántos subieron en las *H* barras
  siguientes, con un prior Beta(1, 1): *p = (subidas + 1) / (K + 2)*.
- **La parte de Markov.** Los últimos movimientos se discretizan (sube, baja, plano) y se estima
  la matriz de transición en la misma ventana del pasado. Su probabilidad de subir se combina con
  la de los vecinos (por defecto, a partes iguales; configurable).
- **Salidas:** la probabilidad, una señal de largo y una de corto por encima o por debajo de un
  umbral, y la similitud media de los vecinos (para filtrar los momentos sin parecidos claros).
- **En el EA:** la misma búsqueda por fuerza bruta sobre su propio historial (con *L* = 20 y 2000
  barras de memoria son unas 40 000 operaciones por barra, asumible en MQL5). Sin modelo
  congelado: no hay nada que entrenar, el «modelo» es el pasado.
- **El nombre.** «Pattern Scalp (reconstrucción)», como Market Cipher: la definición de StratOS
  no es pública y esto reproduce su idea (bayes, Markov y patrones por Pearson), no su código.

## 5. Las «velas del futuro» (`core/quantlab`, `web/`)

- El camino medio de los *K* vecinos, en las *H* barras siguientes, se dibuja **después** de la
  última vela con otro estilo y la etiqueta «proyección», nunca como velas reales.
- El Quant Lab mide la proyección como cualquier señal: acierto de la dirección frente al 50 %,
  calibración de la probabilidad (Brier) y error del camino medio, en walk-forward. Si no mejora al
  azar, lo dice.
- La proyección no entra nunca en el motor, ni como dato ni como señal.

## 6. Pruebas

- **Calendario:** el importador con un CSV de ejemplo (zona del servidor a UTC, duplicados,
  importancias); el script MQL5 compila; con la marca `mt5`, la exportación real desde la demo.
- **Pausa por noticias:** prueba de lookahead (el bloqueo de la barra *t* no cambia si se añaden
  eventos posteriores), pruebas a mano con eventos colocados, y paridad real en el tester con una
  referencia nueva (la 44) que lee el CSV.
- **Prop firm:** un perfil con regla de noticias y operaciones dentro y fuera de la ventana.
- **Pattern Scalp:** golden contra una implementación directa en NumPy y contra MT5; prueba de
  lookahead; en un paseo aleatorio la probabilidad ronda el 50 % y el Quant Lab no ve ventaja; con
  un patrón plantado en una serie sintética, la detecta. Paridad real con la referencia 45.
- **Proyección:** que nunca llega al motor (el grafo no puede conectarla) y que el Quant Lab la
  mide en walk-forward.

## Orden de trabajo

1. Calendario: script, importador y comando.
2. Pausa por noticias en el motor y en el EA, con paridad real.
3. Regla de noticias de las prop firms.
4. Pattern Scalp: núcleo, nodo, plantillas, golden y paridad real.
5. La proyección en el Quant Lab y en el gráfico.
6. Cierre con revisión y fusión en `main`.

## Preguntas antes de escribir código

1. **De dónde sale el calendario.**
   - **Propuesta.** El calendario de MetaTrader 5, exportado con el script desde la cuenta demo
     (la misma que ya usamos; nada de cuentas nuevas), y la opción de un CSV propio.
   - **Alternativa.** Solo el CSV propio, sin exportación automática.
   - Nota: una web como Forex Factory tiene más historia, pero sacarla supone leer su web de forma
     automática; queda fuera salvo que lo pidas.
2. **Cuánta historia.**
   - **Propuesta.** La que dé el calendario de MT5 (se mide al exportar y se apunta en el
     manifiesto). Si cubre menos que los datos de precios, la pausa solo se puede validar en el
     periodo cubierto, y el informe lo dice.
3. **La ventana por defecto de la pausa.**
   - **Propuesta.** 30 minutos antes y 30 después, solo importancia alta, sin cerrar lo abierto.
     Todo configurable y optimizable.
4. **Pattern Scalp: tamaño por defecto.**
   - **Propuesta.** *L* = 20 barras de patrón, *K* = 30 vecinos, *H* = 5 barras de desenlace y 2000
     barras de memoria; umbral de señal 0,60; Markov y vecinos a partes iguales.
5. **El orden.**
   - **Propuesta.** Primero las noticias (cierran un criterio de §10 y la regla de las prop firms),
     después Pattern Scalp.
   - **Alternativa.** Pattern Scalp primero.
6. **Modelos y sesiones.** Como siempre: el núcleo y la API en la sesión principal, las pantallas
   aparte si lo prefieres, y la revisión del cierre.

## Respuestas aprobadas (2026-11-12)

Adrián aprobó el plan con **todas las propuestas**: el calendario sale del de MetaTrader 5,
exportado desde la cuenta demo, con la opción de un CSV propio; la historia, la que dé MT5,
apuntada en el manifiesto; la pausa por defecto, 30 minutos antes y 30 después, solo importancia
alta y sin cerrar; Pattern Scalp con L = 20, K = 30, H = 5, 2000 barras de memoria y umbral 0,60;
primero las noticias y después Pattern Scalp; y las sesiones y la revisión como siempre.

## Avance

- **Calendario** (paso 1): `exportar_calendario.mq5` lo pide por tramos de 30 días (en una sola
  petición el servidor se niega: «too many events») y descarta los eventos sin hora concreta.
  `core/data/calendario.py` lo pasa a UTC; las horas que caen en el hueco del cambio de hora de
  verano se leen una hora después, como haría el reloj. Exportado de verdad desde la demo:
  **197 681 eventos de 2007-01-06 a 2026-12-11**, 14 757 de importancia alta, 19 monedas. Los precios
  empiezan en 2003: antes de 2007 la pausa no tiene eventos, y el backtest lo avisa.
- **Pausa por noticias** (paso 2): las monedas son la base y la de beneficio de la ficha, lo mismo
  que el EA lee de MT5. En el EA, `noticias.j2` (incluida por el Guardian): CSV en el tester,
  calendario en línea en vivo (solo MQL5), búsqueda binaria. Referencia **44** con paridad real en
  verde; en todo el histórico de XAUUSD cierra 1402 veces por noticias, así que la paridad mide la
  pausa de verdad. La huella del calendario entra en los parámetros de cada prueba que lo usa.
- **Prop firms** (paso 3): las operaciones abiertas o cerradas a menos de `noticias_minutos`
  (2 por defecto) de una noticia de alta importancia salen en el informe como incumplimiento.
- **Pattern Scalp** (paso 4): `core/indicators/patrones.py` (Numba) y `ia.pattern_scalp`, con un
  oráculo directo en NumPy, prueba de lookahead y calibración: en un paseo aleatorio la
  probabilidad media es 0,50 y no acierta más que el azar; con una forma plantada (tres retornos
  crecientes y luego subida) la ve. Pearson centra los retornos: ve **formas**, no signos (una racha
  de bajadas no es un patrón para él). En el EA, cada barra cerrada se calcula una vez (todo al
  arrancar, luego solo la nueva). **Golden contra MT5 y paridad real de la referencia 45 en verde a
  la primera**; su reporte sintético la rechaza en las dos series, como debe.
- **Proyección** (paso 5): `core/quantlab/proyeccion.py` la mide (dirección frente al 50 %,
  Brier frente a 0,25 y error del camino frente a no proyectar) y `forja proyeccion` la anota en el
  registro. En XAUUSD H1, hasta el corte del holdout (124 723 barras): 51,6 % de aciertos, Brier
  0,2507 y un camino peor que no proyectar nada: **no mejora al azar** y se dibuja solo como
  referencia. En el replay, una línea discontinua «proyección» después de la vela visible.

## Cierre de la fase 8 (2026-11-12)

| Criterio | Estado |
|---|---|
| Calendario en el almacén, desde MT5 o CSV propio, con manifiesto y huella | Hecho |
| Pausa por noticias en el motor y en el EA, con lookahead, plantilla y paridad real (ref. 44) | Hecho |
| La regla de noticias de las prop firms se comprueba contra el calendario | Hecho |
| Pattern Scalp en el motor y en el EA, con golden, lookahead y paridad real (ref. 45) | Hecho |
| Proyección medida en el Quant Lab y dibujada en el replay, sin entrar en el motor | Hecho |

**Revisión de cierre:** 7 hallazgos. Corregidos 5: una exportación fallida borraba el CSV del
EA (ahora se restaura el anterior); la caché de la ventana no veía un calendario nuevo; el aviso
de cobertura solo llegaba al backtest (ahora también a la validación) y la documentación prometía
comprobaciones que el código no hacía; el replay recalculaba la proyección en cada petición.
Documentados 2 en el ADR-0053: los eventos sin hora concreta no pausan, y en los índices las
monedas del motor salen de la ficha, que puede no coincidir con las que da el bróker.

**Baterías:** Python 1362 en verde (1 omitida: la calibración completa, solo a mano); API 15;
web 115; ruff, formato y mypy limpios. MT5, una a una: 114 pruebas (compilación de las 45
referencias, golden de los nodos, modelos y paridad real) en verde; dos cayeron la primera vez
porque el terminal se cerró sin exportar las barras (el actualizador de MT5 seguía pendiente) y
pasaron al repetirlas.

**Queda para Adrián:** aceptar la actualización de MT5 (build 6316), que mientras está pendiente
cierra el terminal de vez en cuando; y lo de siempre: MT4, Docker, Oracle y Telegram.

Resultados sobre datos pasados.
