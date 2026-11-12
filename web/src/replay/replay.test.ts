import { describe, expect, it } from "vitest";
import {
  abiertas,
  avanzar,
  cerradas,
  distancia,
  indiceDe,
  isoDe,
  ordenesHasta,
  puedeCerrar,
  puntosProyeccion,
  type OrdenManual,
  type SesionReplay,
  type VelasReplay,
} from "./replay";

const T = [1420070400, 1420074000, 1420077600, 1420081200]; // 2015-01-01 00:00..03:00 UTC

describe("replay", () => {
  it("salta a la primera vela de una fecha y no se sale", () => {
    expect(indiceDe(T, "2015-01-01T01:00:00Z")).toBe(1);
    expect(indiceDe(T, "2015-01-01T01:30:00Z")).toBe(2);
    expect(indiceDe(T, "2014-12-31")).toBe(0);
    expect(indiceDe(T, "2016-01-01")).toBe(-1);
    expect(indiceDe(T, "no es fecha")).toBe(-1);
  });

  it("los segundos van a ISO sin perder la vela (los ns no caben en JS)", () => {
    expect(isoDe(T[1] as number)).toBe("2015-01-01T01:00:00.000Z");
  });

  it("los puntos pasan a precio, y lo vacío o negativo es sin stop", () => {
    expect(distancia("150", 0.01)).toBeCloseTo(1.5);
    expect(distancia("1,5", 0.1)).toBeCloseTo(0.15);
    expect(distancia("", 0.01)).toBeNull();
    expect(distancia("-3", 0.01)).toBeNull();
  });

  it("avanza sin pasar de la última vela", () => {
    expect(avanzar(0, 10, 4)).toBe(3);
    expect(avanzar(2, 1, 4)).toBe(3);
  });

  it("lo que el motor cerró al final de los datos sigue abierto", () => {
    const op = (motivo: string) => ({
      orden: "manual_1",
      direccion: 1,
      lotes: 0.01,
      entrada_t: T[1] as number,
      salida_t: T[3] as number,
      precio_entrada: 1,
      precio_salida: 1,
      motivo,
      neto: 1,
      r: null,
    });
    const s = {
      operaciones: [op("stop"), op("fin_datos")],
    } as unknown as SesionReplay;
    expect(abiertas(s).map((o) => o.motivo)).toEqual(["fin_datos"]);
    expect(cerradas(s).map((o) => o.motivo)).toEqual(["stop"]);
    expect(abiertas(undefined)).toEqual([]);
  });

  it("cerrar solo tiene sentido con algo abierto o pendiente", () => {
    const ahora = isoDe(T[2] as number);
    const compra: OrdenManual = {
      ts: ahora,
      accion: "compra",
      lotes: 0.01,
      stop: null,
      objetivo: null,
    };
    expect(puedeCerrar([], 0, ahora)).toBe(false);
    expect(puedeCerrar([], 1, ahora)).toBe(true);
    expect(puedeCerrar([compra], 0, ahora)).toBe(true);
    expect(
      puedeCerrar([compra, { ...compra, accion: "cerrar" }], 0, ahora),
    ).toBe(false);
  });
});

describe("rebobinar", () => {
  it("borra las órdenes decididas después de la vela a la que se vuelve", () => {
    const o = (t: number): OrdenManual => ({
      ts: isoDe(t),
      accion: "compra",
      lotes: 0.01,
      stop: null,
      objetivo: null,
    });
    const os = [o(T[0] as number), o(T[2] as number)];
    expect(ordenesHasta(os, T[0] as number)).toEqual([os[0]]);
    expect(ordenesHasta(os, T[3] as number)).toEqual(os);
  });
});

describe("proyección de Pattern Scalp", () => {
  it("sale de la vela visible y avanza una barra por paso, con el camino medio", () => {
    const v = {
      t: [1000, 4600, 8200],
      c: [100, 101, 102],
      proyeccion: {
        nodo: "ps",
        horizonte: 2,
        camino: [null, [0.01, -0.02], null],
        aviso: "",
      },
    } as unknown as VelasReplay;
    const p = puntosProyeccion(v, 1);
    expect(p.map((x) => x.time)).toEqual([4600, 8200, 11800]);
    expect(p[0]?.value).toBe(101);
    expect(p[1]?.value).toBeCloseTo(101 * Math.exp(0.01));
    expect(puntosProyeccion(v, 0)).toEqual([]);
    expect(puntosProyeccion({ ...v, proyeccion: null }, 1)).toEqual([]);
  });
});
