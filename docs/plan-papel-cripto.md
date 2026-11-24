# Plan: papel hacia delante de una cartera de tendencia en cripto (tras la fase 20)

**Estado:** aprobado por Adrián (2026-11-24), **opción A** (solo hacia delante). Segunda versión
(2026-11-24). La primera pasó por auditor-diseno y no se dio por
buena; esta incorpora sus correcciones (al final). Va con ADR-0068 (aceptada), porque es una capacidad
nueva fuera de §15, como lo fue ADR-0057 para las binarias.

## Por qué

- En la fase 20, el histórico no tiene potencia para confirmar una tendencia en cripto: con un Sharpe
  real de 1,0, la prueba lo detectaría el 27 % de las veces.
- Las reglas de FXIFY Crypto le vienen bien a una estrategia tranquila, si la ventaja existe.
- **Los datos que llegan desde el primer lunes medido no los ha visto nadie:** una cartera congelada y
  medida cada semana va sumando pruebas limpias, sin dinero.

## Lo que se puede esperar, dicho antes

- **Es lento.** Con un Sharpe **neto** real de 1,0, la mirada de las 104 semanas lo detecta alrededor
  del **37 %** de las veces (las dos miradas juntas, el 39 %); con 1,5, alrededor del **63 %**.
- **Lo más probable es que a los dos años no haya veredicto,** o que salga negativo.
- Pasar el reto sin ventaja ocurre el 40 % de las veces, solo por la asimetría entre el 9 % y el 6 %.
  Eso no justifica comprar un reto (ADR-0066).

## Decisión previa de Adrián (opción A o B)

- **A. Solo hacia delante.** Lo de arriba: el tramo de BTC y ETH de 2022 a 2024-12 sigue sin usar.
- **B. Además, una sola mirada a la confirmación de BTC y ETH** (2022-01-01 a 2024-12-03) con K1
  congelado, la misma cartera y la misma referencia, antes del primer lunes. Si pasa con p < 0,01, se
  pediría a Adrián abrir el holdout de BTC y ETH una vez.
  - **A favor:** da una respuesta ya, sin esperar, con una potencia del 27 % si el Sharpe real es de
    1,0.
  - **En contra:** sesgo de retrospectiva (sabemos que 2022 fue bajista y que una tendencia de dos lados
    pudo ganar con los cortos), solo dos monedas y un tramo que se gasta.
  - **Mi recomendación:** A. La B parece una pista rápida, pero gasta un tramo limpio con un sesgo
    conocido y poca potencia.

## Lo que se congela (registro previo, en un commit **después** del código y sus pruebas)

La primera semana medida empieza el **lunes siguiente a ese commit**.

- **Universo (10):** BTC, ETH, SOL, XRP, BNB, ADA, DOGE, LTC, LINK y AVAX, contra USDT. Están en la
  lista de FXIFY Crypto (2025-10-27) y cotizan en Binance. Al ser hacia delante, elegirlas hoy no
  sesga el resultado.
- **Calendario:**
  - el de la ficha en Forja: día UTC, y el remuestreo quita sábado y domingo, como en todo Forja;
  - el fin de semana entra como hueco del viernes al lunes;
  - se declara que se aparta del día del bróker de ADR-0067: FXIFY Crypto cotiza los 7 días en
    DXtrade y no tiene asesor de MT5 con el que hacer paridad.
- **La regla K1 es un grafo** (`docs/papel-cripto/k1.json`):
  - `indicador.roc` de 20 barras D1 (unas 4 semanas) y `logica.comparar` con 0;
  - `filtro.calendario` del lunes y `logica.retener` hasta el lunes siguiente;
  - largo si es > 0, corto si es < 0;
  - tiene su hash, como cualquier estrategia. El módulo solo calcula el tamaño y la cartera; no hay
    lógica de la regla escrita a mano.
- **El tamaño:**
  - pesos inversos a la volatilidad de 60 barras;
  - la cartera, escalada a un 5 % de volatilidad anual con la covarianza de 60 barras (rendimientos
    simples, `ddof = 1`, anualizado con √252 porque las barras son de lunes a viernes);
  - tope del nominal bruto: 1,0 vez el capital;
  - todo con barras cerradas antes del lunes.
- **Ejecución:**
  - la medida principal entra en la apertura del lunes;
  - **siempre se informa al lado la variante con la entrada en la apertura del martes** (un día tarde),
    que es la ejecución a mano realista en DXtrade (ADR-0066).
- **Costes (mínimos, nunca bajan):**
  - diferencial del 0,1 % ida y vuelta en BTC y ETH y del 0,3 % en las demás, sobre lo negociado;
  - swap del 20 % anual sobre el nominal abierto, en los dos lados, cada día del calendario;
  - si Adrián consigue los costes reales, el veredicto usa **el mayor** entre el real y el supuesto.
- **Datos:**
  - D1 público de Binance (`data-api.binance.vision`), **solo velas cerradas** (`close_time` antes de la
    ejecución);
  - las barras bajadas se guardan en la carpeta del papel;
  - si Binance revisa una barra pasada, se para y se avisa;
  - cada actualización se pone al día con **todas** las semanas pendientes.
- **Monedas que fallan:** si una deja de cotizar o le falta la barra de un día, su peso es 0 y su
  rendimiento 0 esa semana.

## El veredicto

> **Cambio (decisión de Adrián, 2026-11-24, tras la calibración):** el veredicto pasa de la rotación
> al alfa. La rotación se pasaba del criterio a 0,05 en la semana 52 (7,5 %, `docs/papel-cripto/calibracion.md`);
> el alfa cumple los dos criterios en las dos miradas. La rotación queda como descriptiva.

- **Estadístico:** el **alfa** de la regresión de los rendimientos semanales netos de K1 sobre los de
  **comprar y mantener con el mismo riesgo** (los mismos pesos en valor absoluto, todos largos, con
  los mismos costes), con errores de Newey-West (4 retardos), a una cola.
- **Por qué controla la deriva:** lo que K1 gane por estar más tiempo largo en un mercado que sube va
  a la beta, no al alfa (el control de beta de ADR-0005).
- **Calibración antes de congelar (hecha):** con datos sintéticos con deriva constante, colas gordas,
  volatilidad en racimos y correlación de 0,8, el alfa rechaza el 0,5 % y el 2,5 % a 0,01 y a 0,05 en
  la semana 52, y el 0 % y el 2 % en la 104. Con regímenes de tendencia, la potencia es del 2 al 4 %:
  muy baja, y está dicho.
- **Dos miradas, con Bonferroni (error total ≤ 0,05):**
  - a las **52 semanas**, verificada si p < 0,01;
  - a las **104 semanas**, si p < 0,04.

  Ninguna otra semana cuenta para el veredicto.
- **Descriptivo**, con `cuenta_seleccion = False` en el registro, y que no se puede elegir:
  - la variante del martes;
  - solo largo;
  - comprar y mantener con el mismo riesgo;
  - swaps del 10 % y del 30 %;
  - el reto de FXIFY con el camino real. Con barras D1 esa simulación es **optimista**: un día de −50 %
    en BTC, como el peor del histórico, le quita alrededor del 3 % a la cuenta, la pérdida diaria
    entera.

## Lo que hay que construir (pruebas primero)

- **`core/flujos/papel_cartera.py` y `forja papel-cartera nuevo|actualizar`.** El estado congelado,
  las barras y el diario semanal van en `data_store/resultados/papel-cartera-<huella>/`. Las pruebas:
  - caso a mano;
  - sin lookahead: la señal del lunes solo usa barras cerradas;
  - vela en curso excluida;
  - barra revisada, que hace parar;
  - idempotente;
  - ponerse al día de varias semanas;
  - costes y swap a mano;
  - el tope de nominal;
  - el veredicto solo en las semanas 52 y 104.
- La referencia de rotación con desplazamiento común y su calibración sintética.
- Cada actualización, al registro (`_anotar`, como el seguimiento).
- La tarea de los lunes añade `forja papel-cartera actualizar`.

## Decisiones de Adrián

1. **A o B** (recomiendo A).
2. El universo, K1, el 5 % de riesgo, el tope de 1,0 y los costes mínimos.
3. El veredicto con rotación a las 52 y 104 semanas.
4. Bajar cada semana de Binance el D1 público de las diez monedas.

## Auditoría de la primera versión (2026-11-24)

- **No había referencia frente a la deriva.** Pasa a ser la rotación con desplazamiento en días común.
  Era la condición de ADR-0005 y resuelve además las colas gordas de la t.
- **K1 estaba escrito a mano:** pasa a ser un grafo con hash (una sola fuente de verdad).
- **Los costes podían bajar a mitad:** el veredicto usa el mayor.
- **La congelación caía antes del código:** el primer lunes medido es el posterior al commit del código.
- **Faltaban la vela en curso, la barra revisada y ponerse al día:** añadidos con prueba.
- **No había ejecución real:** variante del martes.
- **El día UTC se aparta de ADR-0067:** declarado.
- **Faltaban reglas para las monedas que fallan,** el tope de nominal y el papel de lo descriptivo:
  añadidas.
- **La opción de usar el tramo de 2022 de BTC y ETH faltaba:** es la decisión A o B.
- **El día del −3 % no es raro** con un nominal de alrededor de 0,065 y días del −50 %: dicho, y la
  simulación del reto se marca como optimista.
