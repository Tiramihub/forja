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
