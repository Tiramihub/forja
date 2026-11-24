# Tokio en la demo del bróker: el protocolo

Fase 19 (ADR-0066). La regla `usdjpy-tokio-calendario-put-10m` superó su holdout al precio exacto:
64,4 % en 146 contratos (p 0,019). Con 1 minuto de retraso y medio diferencial en contra se quedó en el
50,7 %. Lo que falta saber es **cómo ejecuta tu bróker**: con cuántos segundos de retraso entras y
cuánto se separa tu precio de ejercicio del precio medio. Eso se mide en la **demo**, sin dinero
real. Forja solo lee el historial que exportes: nunca se conecta al bróker.

## La regla, tal cual (no se cambia nada)

- **Activo:** USD/JPY de mercado real, **no** la versión «OTC».
- **Dirección:** PUT (baja).
- **Entrada:** a las **00:55:00 UTC**, que son las 09:55 en Japón. Cuanto más cerca del segundo 0,
  mejor: entrar tarde es justo lo que se mide.
- **Vencimiento:** 10 minutos (a las 01:05 UTC).
- **Días:** los días 5, 10, 15, 20, 25 y 30 de cada mes que caigan de lunes a viernes. Si cae en
  sábado o domingo, ese mes no hay operación ese día; no se pasa a otro.
- **Importe:** fijo, el mismo en cada operación.

Pasa 00:55 UTC a tu hora local. Las fechas UTC de los próximos meses son:

| Mes | Días (UTC, a las 00:55) |
|---|---|
| noviembre de 2026 | **25 (miércoles)**, 30 (lunes) |
| diciembre de 2026 | 10, 15, 25, 30 |
| enero de 2027 | 5, 15, 20, 25 |
| febrero de 2027 | 5, 10, 15, 25 |
| marzo de 2027 | 5, 10, 15, 25, 30 |

Son unos 4 o 5 al mes. Los días de festivo japonés o de fin de año (25 y 30 de diciembre) la regla
se opera igual, porque la medida los incluye; si tu bróker no abre USD/JPY ese día, se anota y ya.

## Qué apuntar

Si el historial de tu bróker ya trae la **hora con segundos** y el **precio de ejercicio** (el precio
de entrada) de cada operación, basta con exportarlo. Si no, apunta a mano para cada operación:

- la hora exacta de entrada con segundos;
- el precio de entrada que te da el bróker;
- el pago que te ofrece en ese momento.

## Cómo se mide

Cuando tengas operaciones, exporta el historial (CSV) y pásamelo junto a unas filas de muestra, para
montar el mapa de columnas de tu bróker. Después:

```powershell
uv run forja broker importar historial.csv --mapa mapa.json --regla data_store/resultados/binaria-648d54fdfdfa01d9
```

Te da:
- cuántas señales de la regla operaste;
- tu retraso en segundos (mediana y el 90 %);
- el precio de ejercicio en contra de la apuesta frente a medio diferencial de Dukascopy en ese minuto;
- tu acierto y el pago real.

## Qué decide la demo (fijado de antemano)

Con **al menos 20 operaciones de la regla** (unos 4–5 meses):

- **Ejecución cercana al precio exacto** (la mediana del retraso es de 10 s o menos y el precio de
  ejercicio en contra no pasa de medio diferencial): la ventaja medida al precio exacto se puede
  aprovechar. Si quieres, el siguiente paso es dinero real con importes pequeños, y la decisión es
  tuya.
- **Ejecución peor** (más retraso o un precio de ejercicio que se come más de medio diferencial): la
  regla no se opera con dinero. Es lo que el holdout degradado ya apuntaba.
- **Con 20 operaciones no se puede confirmar el acierto** (harían falta unas 150). La demo mide la
  ejecución; la ventaja ya la midió el holdout.

El pago del bróker también cuenta. El equilibrio es 1 / (1 + pago):

| Pago | 70 % | 75 % | 80 % | 85 % |
|---|---|---|---|---|
| Acierto que hace falta | 58,8 % | 57,1 % | 55,6 % | 54,1 % |

Resultados sobre datos pasados.
