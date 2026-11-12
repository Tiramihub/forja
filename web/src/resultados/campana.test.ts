import { describe, expect, it } from "vitest";
import { type Hipotesis, lado, nombreVeredicto } from "./campana";
import { NOMBRE_TIPO, tipoDeCarpeta } from "./datos";

const base: Hipotesis = {
  id: "a",
  simbolo: "EURUSD",
  tf: "H1",
  seccion: "hora",
  patron: "14:00",
  direccion: 1,
  descubrimiento: { ventaja: 0.001, q: 0.001, n: 300 },
  confirmacion: { ventaja: 0.001, q: 0.01, bruto: 0.001, coste: 0.0001, n: 200 },
  confirmada: true,
  cubre_coste: true,
};

describe("campaña", () => {
  it("reconoce la carpeta", () => {
    expect(tipoDeCarpeta("resultados/campana-0123456789abcdef")).toBe("campana");
    expect(NOMBRE_TIPO.campana).toBe("Campaña");
  });

  it("dice por qué una hipótesis no tiene validación", () => {
    expect(nombreVeredicto({ ...base, confirmada: false })).toBe("No confirmada");
    expect(nombreVeredicto({ ...base, cubre_coste: false })).toBe("No cubre el coste");
    expect(nombreVeredicto(base)).toBe("Sin validar");
    expect(nombreVeredicto({ ...base, validacion: { veredicto: "moderado" } })).toBe("Moderada");
    expect(nombreVeredicto({ ...base, validacion: { veredicto: null, error: "x" } })).toBe("Error");
    expect(lado({ direccion: -1 })).toBe("corto");
  });
});
