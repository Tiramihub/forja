import { describe, expect, it } from "vitest";
import { versionDeRuta } from "./datos";

describe("versión de un resultado", () => {
  it("sale de la ruta de la estrategia que escribe la API", () => {
    expect(versionDeRuta(String.raw`C:\almacen\estrategias\e3\v12.json`)).toEqual({
      estrategia: 3,
      numero: 12,
    });
    expect(versionDeRuta("/almacen/estrategias/e1/v1.json")).toEqual({ estrategia: 1, numero: 1 });
    expect(versionDeRuta("tests/paridad/estrategias/01_cruce_ema.json")).toBeNull();
  });
});
