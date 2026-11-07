import { describe, expect, it } from "vitest";
import { sinCostes, tipoDeCarpeta, type Manifiesto } from "./datos";

describe("resultados", () => {
  it("el tipo sale del nombre de la carpeta que pone el núcleo", () => {
    expect(tipoDeCarpeta("resultados/2f4aa88c40c1b093")).toBe("backtest");
    expect(tipoDeCarpeta("resultados/opt-01b4d092c75d9e29")).toBe("optimizacion");
    expect(tipoDeCarpeta("resultados/validacion-006e17092b3cabe9/")).toBe("validacion");
    expect(tipoDeCarpeta("resultados/lote-1")).toBe("lote");
    expect(tipoDeCarpeta("resultados/estres-1")).toBe("estres");
    expect(tipoDeCarpeta("resultados/ea-1")).toBe("exportacion");
    expect(tipoDeCarpeta("resultados/paridad-1")).toBe("paridad");
  });

  it("un backtest sin costes se reconoce por su manifiesto", () => {
    const m = (spread: string) => ({ costes: { spread } }) as unknown as Manifiesto;
    expect(sinCostes(m("sin costes"))).toBe(true);
    expect(sinCostes(m("real (bid/ask de los datos)"))).toBe(false);
    expect(sinCostes(null)).toBe(false);
  });
});

import { confirmaExamen, nombreParaConfirmar, resumenLote, type Pareja } from "./validacion";

describe("validación, examen y lote", () => {
  it("el examen pide escribir el nombre de la estrategia, exacto", () => {
    expect(nombreParaConfirmar("ref-01-cruce-ema", "estrategias/e3/v1.json")).toBe(
      "ref-01-cruce-ema",
    );
    const nombre = nombreParaConfirmar(undefined, "estrategias/e3/cruce_ema.json");
    expect(nombre).toBe("cruce_ema");
    expect(confirmaExamen("cruce_ema", nombre)).toBe(true);
    expect(confirmaExamen(" cruce_ema ", nombre)).toBe(true);
    expect(confirmaExamen("cruce", nombre)).toBe(false);
    expect(confirmaExamen("", "")).toBe(false);
  });

  it("el resumen del lote separa las que fallaron", () => {
    const p = (veredicto: Pareja["veredicto"]) =>
      ({
        estrategia: "a",
        simbolo: "X",
        veredicto,
        motivos: [],
        carpeta: null,
      }) as Pareja;
    expect(resumenLote([p("robusto"), p("rechazado"), p("rechazado"), p(null)])).toEqual({
      robusto: 1,
      moderado: 0,
      fragil: 0,
      rechazado: 2,
      error: 1,
    });
  });
});
