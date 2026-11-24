# Plan de la fase 20: campaña de tendencia en criptomonedas, en D1, para cuentas de fondeo

**Estado:** aprobado por Adrián (2026-11-24): el paso 0 con su puerta, y la ficha de cripto de FXIFY la
leo yo de su página oficial. Segunda versión (2026-11-24). La primera pasó por los dos auditores (diseño;
hechos) y no se dio por buena; esta incorpora sus correcciones (al final) y **no ha pasado una
segunda vuelta**. Va con ADR-0067 (aceptada).

## Por qué esta fase y no otra

- **Las divisas grandes, el oro y los índices ya se han probado dos veces sin nada:** 416 reglas en H1
  (fase 17) y 7 hipótesis en D1 (fase 18).
  - ADR-0065 decía que no tocaba «otra campaña parecida». Esta cambia de **mercado**, no de
    reglas: es lo que el plan de la fase 18 llamaba «otros mercados».
- **El cripto es un campo virgen en Forja:** el registro no tiene ninguna prueba sobre ninguna
  criptomoneda, y Codex tampoco las tocó.
- **Hay una ventaja publicada con mecanismo:** el momento de series temporales en cripto (Liu y
  Tsyvinski, 2021), que atribuyen a la atención de los inversores.
- **Sesgo de retrospectiva, dicho de antemano:** elegimos «tendencia en cripto» sabiendo que hubo
  años de tendencia fuerte. La regla publicada y el tramo de confirmación cerrado lo limitan, pero no
  lo quitan.

## Lo que se puede esperar, dicho antes

- **La potencia es el problema principal.** La confirmación va de 2022-01-01 a 2024-12-03: **2,9
  años**. Con p < 0,01 a una cola y la aproximación de la fase 18 (estadístico ≈ Sharpe × √años), una
  cartera necesita un Sharpe real de **1,37** para pasar la mitad de las veces y de **1,86** para el
  80 %.
- **Las monedas se mueven casi juntas** (correlación de alrededor de 0,8), así que una cartera de diez
  diversifica poco: es casi una sola apuesta.
- **El swap de un CFD de cripto puede comerse la ganancia.** Las reglas están siempre en el mercado. Con
  una volatilidad del 70 % anual y un Sharpe bruto de 1 por moneda, un swap del 20 % anual se lleva
  alrededor del 29 % de la ganancia bruta.
- **La probabilidad de pasar P1-a es del 5 % o menos**, como en la fase 18. Lo más probable es que la
  fase cierre en el paso 0 o en la puerta de potencia, sin construir casi nada.

## Paso 0 (barato, antes de descargar ni construir nada)

1. **La ficha de cripto de la empresa** (FXIFY o la que se use). Hace falta:
   - qué monedas admite y con qué diferencial;
   - el swap diario de cada lado y si se cobra los 7 días;
   - el apalancamiento en cripto y el lote mínimo (0,01 BTC son unos 900 $: no caben diez monedas en
     una cuenta de 5.000);
   - si se opera el fin de semana;
   - las reglas que tenga la empresa sobre cripto.

   La copia Adrián, o la leo yo de su página oficial con la excepción de ADR-0062 (solo lectura, sin
   cuenta, con URL y fecha), si sus términos lo permiten.
2. **Las cuentas con BTC y ETH**, que ya están en el almacén y solo con datos de antes de 2022:
   - el coste frente al ATR en D1 con los costes de esa ficha;
   - la parte de la ganancia bruta que se llevaría el swap, para un Sharpe bruto de referencia;
   - la potencia con la anualización correcta, de 365 días.

   No se mide ninguna regla.
3. **La puerta del paso 0:** si con esos costes una regla siempre en el mercado no puede dejar un
   Sharpe neto de 1,0, o si la potencia con un Sharpe real de 1,0 no llega al 50 %, **la fase cierra
   aquí**, sin descargar ni construir, y se dice con la cifra.

   Con 2,9 años, la potencia de un Sharpe de 1,0 es de alrededor del 23 %. **Lo más probable es que
   cierre aquí**, y eso está bien: es el resultado honesto.

## Si el paso 0 da paso

### 1. El calendario (cambio de Forja)

- Hoy el remuestreo **quita los sábados y domingos en todas las temporalidades**
  (`core/data/remuestreo.py`). Con cripto, eso pierde dos días de cada siete.
- **El día D1 es el del servidor del bróker,** el mismo que usan el asesor de MT5 y la pérdida diaria
  de la empresa:
  - si la ficha de la empresa cotiza el fin de semana, la ficha lo declara y el remuestreo conserva
    sábado y domingo para esa clase;
  - si no lo cotiza, las señales del fin de semana se ejecutan en la apertura del lunes, con el hueco a
    la vista en `forja fondeo`.
- El cambio llega con sus pruebas de lookahead y de paridad, porque afecta al M1 y a todas las
  temporalidades.

### 2. El universo, sin sesgo de supervivencia

- **Se fija con información del 2021-12-31:** las 10 monedas de mayor volumen en USDT de Binance con 2
  años o más de datos a esa fecha, sin monedas estables, aunque luego hayan muerto.
  - Las que dejaron de cotizar (por ejemplo LUNA o FTT) entran como descriptivas, si Binance conserva
    su histórico.
  - **P1-a se juzga con las operables en la empresa.** Que la lista de la empresa solo tenga
    supervivientes es una limitación y se escribe en el informe.
- Se descargan de Binance (datos públicos), con el permiso de Adrián.
- **Cortes:** cada moneda tiene su corte de ADR-0003, que `asegurar_corte` fija en el último 20 %. La
  **confirmación acaba en 2024-12-03 para todas**, el corte de BTC y ETH. El tramo entre esa fecha y el
  corte de cada una no se usa.

### 3. Las hipótesis (dos, publicadas antes de 2022)

K1 a K4 eran casi una sola idea (tendencia de 1 a 4 semanas). BH sobre cuatro variantes daba una falsa
sensación de corrección, así que quedan dos:

| Id | Hipótesis | Fuente | Regla cerrada |
|---|---|---|---|
| K1 | Momento de 4 semanas, revisado cada lunes | Liu y Tsyvinski (2021) | El lunes, largo si el rendimiento de las últimas 4 semanas es > 0, corto si es < 0; se mantiene hasta el lunes siguiente |
| K2 | Ruptura de canal (la H5 de la fase 18) | Reglas de tortuga | Largo al romper el máximo de 20 días (de *t*−20 a *t*−1), sale al romper el mínimo de 10; corto, al revés |

- **El lado largo y el corto, decididos ahora:** las dos son de dos lados (es lo publicado). Las
  variantes de «solo largo» se informan **solo en el descubrimiento**, nunca se miden en la
  confirmación y no se pueden elegir.
- **Sin lookahead:** señal al cierre de *t*, ejecución en la apertura de *t* + 1. Los nodos existen:
  `indicador.roc`, `indicador.donchian` y `logica.comparar`.

### 4. La cartera y el riesgo

- **Sin límite por divisa.** Las diez cotizan contra el dólar, y el tope de 3 de la fase 18 dejaría
  tres monedas por orden alfabético. Además, `cuenta_cartera.py` no reconoce símbolos de siete letras.
- **El riesgo de la cartera se escala** a un 1,5 % diario de volatilidad, con la covarianza de 60 días
  calculada con datos pasados.
- El lote mínimo de la ficha manda: lo que no cabe en la cuenta de 5.000 no se abre, y se cuenta.

### 5. La referencia y la calibración

- **Rotación con un desplazamiento común a todos los miembros,** para que el gemelo se mueva junto
  como las monedas. Conserva el signo y la duración de cada posición.
- **Anualización de 365 días para el cripto** (`DIAS_ANIO` según la clase) en el Sharpe, el umbral de
  0,3, el efecto plantado y la tabla de potencia.
- **La calibración** usa el nulo barajado de la fase 18 y, además, un nulo sintético de dos regímenes
  (±100 % anual), con la volatilidad agrupada y una correlación de 0,8. El criterio es ≤ 1 % de
  rechazos a 0,01 y ≤ 5 % a 0,05. Si la rotación no lo cumple, se para y se pregunta.

### 6. Costes, filtro y puertas

- **El filtro del 15 % se mide con el diferencial y la comisión. El swap se mide aparte** y entra en
  P1-a, que se juzga con todos los costes de la ficha.
- **Candidata si:** Sharpe > 0,3 en las dos mitades (descubrimiento partido en 2020-01-01), q de BH <
  0,10 sobre las dos, coste sin swap < 15 % de la ganancia bruta, en positivo con el diferencial
  ×1,5, y Sharpe neto con swap > 0.
- **Todo opcional, con una regla escrita de antemano:** si no hay ninguna candidata, la recomendación
  es no confirmar (en la fase 18 se gastó así la confirmación de H2). Adrián decide igualmente.
- **Confirmación, una vez:** P1-a, con p < 0,01 frente a la rotación con todos los costes, y `forja
  fondeo` apta en la cuenta de 5.000.

### 7. Lo ya mirado

El registro de Forja, los guiones de Codex y lo que haya en el vault sobre cripto (inventario de
Codex), como en ADR-0066.

## Lo que hay que construir (solo si el paso 0 da paso)

- El calendario de 7 días por clase en el remuestreo, con su lookahead y su paridad.
- Fichas de cripto de la empresa (diferencial, swap, lote mínimo, apalancamiento).
- `DIAS_ANIO` por clase en `cartera_spot` y `contraste_cartera`.
- La rotación con desplazamiento común y el escalado por covarianza.
- K1 (revisión los lunes) en el generador D1, y K2 reutilizando H5.
- `forja spot-campana --fase 20`, que hoy solo admite 17 y 18.

## Lo que hay que hacer, en orden

1. ADR-0067 y este plan, aprobados por Adrián, con las decisiones de abajo.
2. **Paso 0:** la ficha de la empresa y las cuentas con BTC y ETH. Si no pasa, la fase cierra.
3. El universo del 2021-12-31, la descarga y los cortes.
4. Lo construido, con pruebas primero.
5. Matriz y registro previo en un commit.
6. Tiempos, calibración y potencia.
7. Descubrimiento y elección.
8. Confirmación, una vez, si Adrián elige.

## Decisiones de Adrián

1. **El paso 0 y su puerta** (Sharpe neto posible ≥ 1,0 y potencia ≥ 50 % con Sharpe 1,0). Lo más
   probable es que la fase cierre ahí.
2. **La ficha de cripto de la empresa:** la copias tú, o la leo yo de la página oficial si sus términos
   lo permiten.
3. **Si da paso:** el universo fijado a 2021-12-31, la descarga de Binance y las dos hipótesis.

## Criterios de cierre

- [x] ADR-0067 y el plan aprobados
- [x] Paso 0 con la ficha de la empresa y las cuentas de BTC y ETH (`docs/cripto20/paso0.md`)
- [ ] Si da paso: universo, descarga y cortes; calendario de 7 días con lookahead y paridad;
  calibración; descubrimiento; elección; y, si la hay, confirmación con P1-a contestada

## Resultado (2026-11-24): la fase cierra en el paso 0

- **La ficha de FXIFY Crypto**, leída de su web:
  - solo en las cuentas Crypto, en DXtrade y no en MT5;
  - 81 monedas, con apalancamiento de 5:1 en BTC, ETH y SOL y de 2:1 en el resto;
  - objetivo del 9 %, pérdida diaria del 3 % y drawdown del 6 % que se arrastra;
  - el diferencial y el swap no están publicados.
- **Coste:** con un swap supuesto del 20 % anual, un Sharpe neto de 1,0 pide uno bruto de alrededor de
  1,25. No cierra la fase.
- **Potencia:** con un Sharpe real de 1,0 en 2,92 años, la prueba lo detecta el 27 % de las veces, por
  debajo del 50 % de la puerta. **Cierra la fase**, sin descargar ni construir nada. El tramo de
  confirmación (2022 a 2024-12) del cripto sigue limpio.
- Informe: `docs/cripto20/paso0.md`.

## Auditoría de la primera versión (2026-11-24)

Dos auditores (diseño; hechos). Lo que cambió:

- **Forja quita los fines de semana en todas las temporalidades:** el cripto de 7 días salía mal. Pasa
  a ser un cambio de Forja con pruebas.
- **El día UTC rompía la paridad con MT5 y con la pérdida diaria de la empresa:** pasa a ser el día del
  servidor del bróker.
- **El límite al dólar no servía para el cripto** (diez monedas contra el dólar, y símbolos de siete
  letras): fuera, y se escala por covarianza.
- **La puerta de potencia se aprobaba sola con Sharpe 1,5:** pasa a Sharpe 1,0, anualizado con 365 días.
- **Sesgo de supervivencia** (diez monedas elegidas por existir hoy; DOGE, BCH y LINK con menos de 3
  años de datos): el universo se fija con la información del 2021-12-31.
- **El swap podía tumbar las reglas por aritmética:** el 15 % es sin swap, y el swap entra en P1-a.
  Primero, el paso 0.
- **K1–K4 eran casi una sola hipótesis:** quedan dos. K4 no era H5, porque no tenía salida: K2 = H5.
  K1 se revisa los lunes, como en el artículo.
- **El corte de holdout común era imposible** (ADR-0003): un corte por moneda y la confirmación
  hasta 2024-12-03 para todas.
- **La rotación por miembro descorrelacionaba el gemelo:** el desplazamiento es común, con una
  calibración de dos regímenes.
- **«Solo largo» no decía en qué tramo se medía:** solo en el descubrimiento, y no se puede elegir.
- **La expectativa del 10 % no se sostenía:** ≤ 5 %.
- **Hechos:** cero pruebas de cripto (confirmado); los cortes de BTC y ETH (2024-12-03); no hay fichas de
  CFD de cripto; las fechas de listado en Binance no se pueden comprobar sin descargar; `potencia.md`
  es una aproximación, no una simulación; `--fase 20` no existe todavía.
