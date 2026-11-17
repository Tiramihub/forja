# Plan de la fase 17: campaña spot con reglas generadas y una cartera para la cuenta

**Estado:** borrador (2026-11-17), pendiente de auditoría y de que lo apruebe Adrián. Lo escribe el
coordinador (Opus) con los números de la fase 16 (`docs/objetivo-1m/numeros.md`) y la escalera con
empresas reales (`docs/objetivo-1m/referencia/salida_empresas.txt`).

## Para qué sirve

Es la fase que decide el objetivo de 1 M (`docs/plan-objetivo-1m.md`): la escalera con The5ers,
Blue Guardian y FXIFY dice que hace falta una **cuenta** con un Sharpe real de 2 a 3 después de
costes. Esta fase busca eso, y lo busca donde es realista encontrarlo: no en una regla brillante,
sino en **una cartera de muchas reglas modestas y poco parecidas**, operadas juntas en la misma
cuenta.

## Lo que dicen los números antes de empezar

1. **El tramo desde 2018 está casi limpio en divisas y oro.** Las campañas anteriores miraron sobre
   todo hasta 2015. Desde el 2018-01-01 hasta el corte del holdout, el registro tiene de 0 a 44
   pruebas de selección por activo (EURUSD 18, USDJPY 6, GBPUSD 0, XAUUSD 44). Ese tramo es la
   **confirmación** de esta fase; sus pruebas previas se listan y se suman a la N.
2. **Datos:** divisas y oro tienen unos 20 años completos antes del holdout; los índices de EE. UU.,
   de 5 a 6, y su tramo desde 2018 es justo el que más se miró (ES y NQ, unas 775 pruebas). Los
   índices **quedan fuera** de la confirmación; si acaso, como réplica descriptiva.
3. **Coste frente a movimiento:** en H1 el coste pesa la mitad que en M15 en todos los activos
   (EURUSD 0,07 frente a 0,12 del ATR; oro 0,15 frente a 0,31). La campaña es **en H1**; M15 solo
   para las familias de sesión.
4. **El Sharpe que hace falta** (el cuarto número, provisional hasta las decisiones de Adrián en
   P0b): con 10 cuentas de 5.000, riesgo del 1,5 % y 190 días, Sharpe 2 da un 21 % de llegar y
   mantener 1 M; Sharpe 3, un 47 %. Con el recorte al 60 % del plan del objetivo, la cartera
   necesita en la confirmación un Sharpe de **3,3 a 5**. Es mucho; por eso la fase dice de antemano
   qué hace si no se llega (abajo).
5. **Potencia:** con 5,8 años de confirmación, un único contraste (la cartera) ve un Sharpe real de
   1,1 con un 80 % de potencia. El cuello de botella no es la estadística, es que exista la ventaja.

## El diseño

### 1. El universo
- **Activos:** los 28 pares de divisas y el oro (XAUUSD).
- **Temporalidad:** H1. Las familias de sesión, también en M15.
- **Tramos:** descubrimiento del inicio fiable de cada activo al 2017-12-31; confirmación del
  2018-01-01 al corte del holdout; holdout intacto.

### 2. Las reglas, generadas por programa (sin IA)
Ocho familias, cada una con una rejilla pequeña fijada aquí, en largo y en corto por separado, con
los nodos que ya existen (`salida.stop_atr`, `salida.objetivo_atr`, salida por tiempo):

| Familia | Idea | Parámetros |
|---|---|---|
| Cruce de medias | Tendencia | rápida 10/20, lenta 50/100/200 |
| Ruptura de canal | Tendencia | Donchian 20/55 |
| Momento | Tendencia | retorno de 24/120 barras, umbral 0 |
| Reversión a bandas | Reversión | Bollinger 20 a 2/2,5 desviaciones |
| RSI con filtro | Reversión | RSI 2/14 en 10/90 y 30/70, con la media de 200 a favor |
| Barra grande | Reversión | barra de más de 2/3 ATR en contra |
| Rango de sesión | Ruptura | rango asiático, ruptura en Londres (M15 y H1) |
| Hora | Estacional | entrada a una hora fija de cada sesión |

Salidas, fijas para todas: (a) stop 2 ATR y objetivo 3 ATR; (b) salida a las 24 barras con stop
2 ATR. Total previsto: del orden de 300 reglas × 29 activos ≈ 9.000 combinaciones, número exacto
escrito en el registro previo antes de medir.

### 3. El descubrimiento: elegir componentes, no confirmar reglas
En el tramo de descubrimiento, con lotes exactos y costes activos, cada combinación es componente
candidato si cumple las cuatro, todas fijadas antes de mirar:
- más de 150 operaciones en el tramo y más de 10 al año;
- Sharpe de descubrimiento mayor que 0,4 en la primera y en la segunda mitad del tramo, por
  separado;
- le gana a su referencia de ADR-0005 (la misma regla con las entradas repartidas por hora y
  trimestre) con t > 2;
- stop de más de 4 veces el diferencial mediano.

### 4. La cartera, con una regla escrita antes de medir
De los candidatos, una regla mecánica, sin elección a mano: se ordenan por Sharpe de
descubrimiento; se toma el siguiente si su correlación diaria con todos los ya elegidos es menor que
0,3; se para en 30 componentes o cuando no quedan; todos con el mismo riesgo por operación, escalado
para que la cartera tenga en el descubrimiento la volatilidad diaria de P0b. **El resultado es una
sola estrategia** (un grafo por componente, una cuenta).

### 5. La confirmación: una sola prueba
La cartera se mide **una vez** en la confirmación, con lotes exactos, costes activos y el perfil
real de la empresa elegida en P0b (`forja fondeo`). Es una hipótesis: su p-valor, por remuestreo en
bloques de los días, contra Sharpe 0. Pasa si p < 0,01 **y** el Sharpe de la confirmación,
recortado al 60 %, da en la escalera con empresas la probabilidad mínima de P0b. Eso es la puerta
P1 del plan del objetivo.

### 6. La calibración, antes de abrir la confirmación
- **Sin ventaja:** la cadena entera (descubrimiento, selección, cartera, confirmación) sobre las
  mismas reglas con las señales barajadas en el tiempo (misma frecuencia por hora), 20 semillas.
  Como mucho una de las 20 puede pasar.
- **Con ventaja:** plantando en los precios un efecto de tamaño conocido en 10 componentes, la
  cadena tiene que encontrarlo al menos 8 de 10 veces.
- La tabla va en el informe antes de abrir la confirmación real.

### 7. Si no se llega
- Si la cartera no pasa: la fase cierra con su informe y la puerta P1 dice que con estas familias
  no hay cuenta para el millón; se replantea con Adrián (P1b del plan del objetivo: una ampliación
  escrita antes de ver nada, o un objetivo menor).
- Si pasa con un Sharpe menor que el necesario: es una cartera para **una** cuenta fondeada que
  cobre, no para el millón en un año; también se lleva a Adrián.

## Lo que hay que hacer antes de medir (en orden)

1. **Corregir la comisión** que se cobra en la divisa de beneficio (hallazgo de la fase 16): ADR,
   prueba, y comprobar que golden y paridad no cambian en los pares cotizados en dólares.
2. **El generador de familias:** fichas sintéticas → grafos con el generador de la fase 15, más las
   salidas; un caso conocido por familia; prueba de lookahead por familia.
3. **La campaña:** lote reanudable por activo, registro previo con la N, los tramos y las reglas
   de selección y de cartera, en un commit antes de la primera medida.
4. **ADR-0063, la cartera como una cuenta:** cómo se valida (una sola prueba en confirmación),
   cómo se opera (un EA por componente o uno solo), qué pasa con el holdout (un examen de la
   cartera entera, una vez, con permiso) y cómo cuenta en el registro.
5. **La calibración** del punto 6.
6. **Tiempos:** medir con 20 reglas y fijar el lote.

## Quién hace qué

| Trabajo | Quién |
|---|---|
| El plan, el ADR, revisar lo entregado | Opus (coordinador) |
| Comisión, generador, campaña, cartera, calibración | Sonnet, con pruebas primero |
| Lanzar lotes y transcribir cifras | Haiku |
| Auditar hechos, método y diseño antes de medir | Haiku, Sonnet y Opus |
| P0b, aprobar el plan, el examen del holdout y la demo | **Adrián** |

## Lo que necesita de Adrián (P0b)

Cuántas cuentas de 5.000 al empezar, tope de bolsillo, riesgo (1 % o 1,5 %), probabilidad mínima, y
en qué empresa se opera primero. El plan usa como provisional 10 cuentas, riesgo del 1,5 % y un
20 %; cambiarlo mueve el Sharpe necesario, no el diseño.

## Criterios de cierre

- [ ] Comisión corregida con su ADR, y golden y paridad comprobados
- [ ] Generador de familias con un caso conocido y una prueba de lookahead por familia
- [ ] ADR-0063 aprobado
- [ ] Registro previo en un commit anterior a la primera medida
- [ ] Calibración sin ventaja (≤ 1 de 20) y con ventaja (≥ 8 de 10)
- [ ] Descubrimiento, selección y cartera, con su informe
- [ ] Confirmación de la cartera, una vez, con su informe y la puerta P1 contestada

Resultados sobre datos pasados.

## Auditoría

Pendiente.
