import { describe, expect, it } from "vitest";
import { pedido } from "../lienzo/Trabajos";
import { comoVeredicto, type MercadoDescarga, type ResumenEstrategia } from "./api";
import {
  FILTRO_INICIAL,
  costesBacktest,
  fechaCorta,
  filtrarMercados,
  lineasCalidad,
  porActividad,
  rutaResultado,
  spreadPorHora,
} from "./logica";

const M = (x: Partial<MercadoDescarga>): MercadoDescarga => ({
  simbolo: "EURUSD",
  fuente: "dukascopy",
  clase: "forex",
  prioridad: 1,
  descripcion: "Euro contra dólar",
  desde: "2003-05-05",
  descargado: false,
  ...x,
});

describe("proyectos", () => {
  it("ordena por la actividad más reciente", () => {
    const e = (nombre: string, ultima_actividad: string) =>
      ({ nombre, ultima_actividad }) as ResumenEstrategia;
    const orden = porActividad([e("a", "2026-11-01T00:00:00Z"), e("b", "2026-11-05T00:00:00Z")]);
    expect(orden.map((x) => x.nombre)).toEqual(["b", "a"]);
  });

  it("reconoce los veredictos del núcleo, con o sin tilde", () => {
    expect(comoVeredicto("fragil")).toBe("fragil");
    expect(comoVeredicto("Frágil")).toBe("fragil");
    expect(comoVeredicto("rechazado")).toBe("rechazado");
    expect(comoVeredicto("otra cosa")).toBeNull();
    expect(comoVeredicto(null)).toBeNull();
  });

  it("enlaza un resultado por su carpeta", () => {
    expect(rutaResultado("validacion-ab")).toBe("/resultados?ruta=resultados%2Fvalidacion-ab");
    expect(fechaCorta("2026-11-07T15:16:49+00:00")).toBe("2026-11-07 15:16");
    expect(fechaCorta(null)).toBe("—");
  });
});

describe("datos", () => {
  const ms = [
    M({}),
    M({ simbolo: "BTCUSDT", fuente: "binance", clase: "cripto", prioridad: 2, descargado: true }),
    M({ simbolo: "XPTUSD", descripcion: "Platino", prioridad: 3 }),
  ];

  it("filtra el catálogo de mercados", () => {
    const s = (f: Partial<typeof FILTRO_INICIAL>) =>
      filtrarMercados(ms, { ...FILTRO_INICIAL, ...f }).map((m) => m.simbolo);
    expect(s({})).toEqual(["EURUSD", "BTCUSDT", "XPTUSD"]);
    expect(s({ texto: "plat" })).toEqual(["XPTUSD"]);
    expect(s({ prioridad: 2 })).toEqual(["EURUSD", "BTCUSDT"]);
    expect(s({ fuente: "binance" })).toEqual(["BTCUSDT"]);
    expect(s({ pendientes: true })).toEqual(["EURUSD", "XPTUSD"]);
  });

  it("lee el reporte de calidad sin corregir nada", () => {
    const l = lineasCalidad({
      filas: 1000,
      cobertura_pct: 98.4,
      huecos: {
        numero: 2,
        barras_que_faltan: 50,
        mayores: [{ desde: "2024-01-02T10:00:00Z", barras: 40 }],
      },
      huecos_largos: { numero: 0, desde: [] },
      ohlc_incoherente: { numero: 1, ejemplos: ["2024-01-03T00:00:00Z"] },
      precios_cero: { numero: 0, ejemplos: [] },
      saltos_anomalos: { numero: 0, umbral_sigmas: 10, ejemplos: [] },
      barras_fin_de_semana: 3,
    });
    const por = Object.fromEntries(l.map((x) => [x.nombre, x]));
    expect(por["Cobertura"]?.nivel).toBe("ok");
    expect(por["Huecos dentro del día"]?.nivel).toBe("aviso"); // 5 % de barras que faltan
    expect(por["Huecos dentro del día"]?.detalle).toContain("2024-01-02 10:00");
    expect(por["OHLC incoherente"]?.nivel).toBe("error");
    expect(por["Precios cero"]?.nivel).toBe("ok");
    expect(lineasCalidad({ cobertura_pct: 50 })[0]?.nivel).toBe("aviso");
    expect(lineasCalidad({})).toEqual([]);
  });

  it("ordena el spread por hora", () => {
    expect(spreadPorHora({ spread_medio_por_hora: { "01": 2, "00": 1, "02": null } })).toEqual({
      horas: ["00", "01", "02"],
      valores: [1, 2, null],
    });
    expect(spreadPorHora({}).horas).toEqual([]);
  });
});

describe("ajustes", () => {
  const op = {
    simbolo: "XAUUSD",
    tf: "H1",
    rapida: true,
    lenguaje: "mql5" as const,
    compilar: true,
  };

  it("el backtest lleva los costes de los ajustes, explícitos; los demás no", () => {
    const c = costesBacktest({
      version: 1,
      ruta_mt5: null,
      slippage: "fijo",
      slippage_valor: 2,
      capital: 5000,
    });
    expect(c).toEqual({ slippage: "fijo", slippage_valor: 2, capital: 5000 });
    expect(pedido("backtest", 3, 2, op, c).opciones).toEqual({
      data: "XAUUSD",
      tf: "H1",
      slippage: "fijo",
      slippage_valor: 2,
      capital: 5000,
    });
    expect(pedido("validar", 3, 2, op, c).opciones).toEqual({
      data: "XAUUSD",
      tf: "H1",
      rapida: true,
    });
    // Sin valor propio, el del modo lo pone el CLI.
    expect(
      costesBacktest({
        version: 1,
        ruta_mt5: null,
        slippage: "spread",
        slippage_valor: null,
        capital: 1,
      }),
    ).toEqual({ slippage: "spread", capital: 1 });
    expect(costesBacktest(undefined)).toEqual({});
    expect(JSON.stringify(c)).not.toContain("sin_costes");
  });
});
