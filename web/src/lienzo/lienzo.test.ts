import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { Catalogo } from "./catalogo";
import { disponer } from "./disposicion";
import {
  anadirNodo,
  borrarNodos,
  conectar,
  copiar,
  desconectar,
  ErrorEdicion,
  fijarNota,
  fuentesUsadas,
  mover,
  nuevoId,
  pegar,
  puedeConectar,
  renombrar,
  resolver,
} from "./edicion";
import { aVista, idVista } from "./flujo";
import { aplicar, deshacer, iniciar, rehacer, sustituir } from "./historial";
import {
  canonico,
  esNumerico,
  idDeNombre,
  type Compatibles,
  type Grafo,
  type TipoNodo,
} from "./modelo";
import { datosOrden } from "./orden";
import { direcciones, mapaCalor, marcas, nivelCalor, textoPct, velas } from "./senales";
import { pedido, periodoParidad, versionDe } from "./Trabajos";
import copia from "./pruebas/catalogo.json";

const cat = new Catalogo(
  copia.catalogo as unknown as TipoNodo[],
  copia.puertos.compatibles as Compatibles,
);

function estrategia(nombre: string): Grafo {
  const ruta = resolve(__dirname, "../../../tests/paridad/estrategias", `${nombre}.json`);
  return JSON.parse(readFileSync(ruta, "utf-8")) as Grafo;
}

const cruce = () => estrategia("01_cruce_ema");
const tipo = (t: string) => cat.buscar(t) as TipoNodo;

describe("referencias", () => {
  it("resuelve la salida por defecto, un puerto con nombre y las fuentes", () => {
    const g = cruce();
    expect(resolver("precio.close", g, cat)).toEqual({
      nodo: "precio",
      puerto: "close",
      tipo: "precio",
      fuente: true,
    });
    expect(resolver("rapida", g, cat)).toMatchObject({ nodo: "rapida", fuente: false });
    expect(resolver("rapida.no_existe", g, cat)).toBeNull();
    expect(resolver("nadie", g, cat)).toBeNull();
    expect(resolver("a.b.c", g, cat)).toBeNull();
    expect(fuentesUsadas(g, cat)).toEqual(["precio"]);
  });

  it("la compatibilidad llega del núcleo: precio entra en serie, no al revés", () => {
    expect(cat.compatible("precio", "serie")).toBe(true);
    expect(cat.compatible("serie", "precio")).toBe(false);
    expect(cat.compatible("senal", "evento")).toBe(true);
    expect(cat.compatible("orden", "senal")).toBe(false);
  });
});

describe("edición", () => {
  it("un nodo nuevo lleva un id libre y los parámetros del catálogo", () => {
    const g = cruce();
    const { grafo, id } = anadirNodo(g, tipo("indicador.ema"), cat, [10.4, 20.6]);
    expect(id).toBe("ema");
    const otro = anadirNodo(grafo, tipo("indicador.ema"), cat, [0, 0]);
    expect(otro.id).toBe("ema_2");
    const n = grafo.nodos.at(-1);
    expect(n?.posicion).toEqual([10, 21]);
    expect(Object.keys(n?.params ?? {})).toEqual(Object.keys(tipo("indicador.ema").params));
    expect(g.nodos).toHaveLength(cruce().nodos.length); // el original no cambia
  });

  it("nunca da a un nodo el nombre de una fuente de sistema", () => {
    expect(nuevoId(cruce(), "precio", cat)).toBe("precio_2");
    expect(nuevoId(cruce(), "Señal 1", cat)).toBe("senal_1");
  });

  it("borrar un nodo quita también sus cables", () => {
    const g = borrarNodos(cruce(), ["rapida"]);
    expect(g.nodos.some((n) => n.id === "rapida")).toBe(false);
    const cruza = g.nodos.find((n) => n.tipo === "logica.cruza_arriba");
    expect(Object.values(cruza?.entradas ?? {})).not.toContain("rapida");
  });

  it("conectar y desconectar escriben la referencia en la entrada", () => {
    const { grafo, id } = anadirNodo(cruce(), tipo("indicador.rsi"), cat, [0, 0]);
    const con = conectar(grafo, id, "serie", "precio", "high");
    expect(con.nodos.find((n) => n.id === id)?.entradas).toEqual({ serie: "precio.high" });
    expect(desconectar(con, id, "serie").nodos.find((n) => n.id === id)?.entradas).toEqual({});
  });

  it("no deja soltar cables de tipos incompatibles, en un ciclo o sobre sí mismo", () => {
    const g = cruce();
    const cruza = g.nodos.find((n) => n.tipo === "logica.cruza_arriba")?.id ?? "";
    const ok = puedeConectar(g, cat, {
      origen: "precio",
      puerto: "open",
      destino: "rapida",
      entrada: "serie",
    });
    expect(ok.ok).toBe(true);
    const mal = puedeConectar(g, cat, {
      origen: cruza,
      puerto: "evento",
      destino: "rapida",
      entrada: "serie",
    });
    expect(mal).toMatchObject({ ok: false });
    const { grafo, id } = anadirNodo(g, tipo("indicador.ema"), cat, [0, 0]);
    const g2 = conectar(grafo, id, "serie", "rapida", "valor");
    expect(
      puedeConectar(g2, cat, { origen: id, puerto: "valor", destino: "rapida", entrada: "serie" }),
    ).toEqual({ ok: false, motivo: "ese cable cerraría un ciclo" });
    expect(
      puedeConectar(g2, cat, { origen: id, puerto: "valor", destino: id, entrada: "serie" }),
    ).toMatchObject({ ok: false });
  });

  it("renombrar cambia el id y todas sus referencias, o explica por qué no", () => {
    const g = renombrar(cruce(), "rapida", "ema_rapida", cat);
    expect(g.nodos.some((n) => n.id === "ema_rapida")).toBe(true);
    const refs = g.nodos.flatMap((n) => Object.values(n.entradas ?? {}));
    expect(refs.some((r) => r.split(".")[0] === "rapida")).toBe(false);
    expect(refs.some((r) => r.split(".")[0] === "ema_rapida")).toBe(true);
    expect(() => renombrar(cruce(), "rapida", "Rápida", cat)).toThrow(ErrorEdicion);
    expect(() => renombrar(cruce(), "rapida", "precio", cat)).toThrow(/fuente/);
    expect(() => renombrar(cruce(), "rapida", "lenta", cat)).toThrow(/ya existe/);
  });

  it("pegar da ids nuevos, conserva los cables internos y los de fuera que siguen", () => {
    const g = cruce();
    const cruza = g.nodos.find((n) => n.tipo === "logica.cruza_arriba")?.id ?? "";
    const copiados = copiar(g, ["rapida", cruza]);
    const { grafo, ids } = pegar(g, copiados, cat);
    expect(ids).toEqual(["rapida_2", `${cruza}_2`]);
    const nuevo = grafo.nodos.find((n) => n.id === `${cruza}_2`);
    const refs = Object.values(nuevo?.entradas ?? {}).map((r) => r.split(".")[0]);
    expect(refs).toContain("rapida_2"); // cable interno, recolocado
    expect(refs).toContain("lenta"); // de fuera, sigue existiendo
    const sinLenta = pegar(borrarNodos(g, ["lenta"]), copiados, cat).grafo;
    const sin = sinLenta.nodos.find((n) => n.id === `${cruza}_2`);
    expect(Object.values(sin?.entradas ?? {}).map((r) => r.split(".")[0])).not.toContain("lenta");
  });

  it("mover redondea, y una nota vacía se quita", () => {
    const g = mover(cruce(), new Map([["rapida", [1.6, 2.4]]]));
    expect(g.nodos.find((n) => n.id === "rapida")?.posicion).toEqual([2, 2]);
    const conNota = fijarNota(g, "rapida", "la rápida");
    expect(conNota.nodos.find((n) => n.id === "rapida")?.nota).toBe("la rápida");
    expect("nota" in (fijarNota(conNota, "rapida", " ").nodos[0] ?? {})).toBe(false);
  });

  it("el id de un grafo nuevo sale del nombre", () => {
    expect(idDeNombre("Ruptura del Día (oro)")).toBe("ruptura-del-dia-oro");
    expect(idDeNombre("¡¡")).toBe("estrategia");
  });
});

describe("historial", () => {
  it("deshace y rehace sin límite; un cambio nuevo borra lo que se podía rehacer", () => {
    let h = iniciar(cruce());
    const original = h.presente;
    for (let i = 0; i < 300; i++) {
      h = aplicar(h, mover(h.presente, new Map([["rapida", [i, i]]])));
    }
    expect(h.pasado).toHaveLength(300);
    while (h.pasado.length) h = deshacer(h);
    expect(h.presente).toBe(original);
    h = rehacer(rehacer(h));
    expect(h.futuro.length).toBeGreaterThan(0);
    h = aplicar(h, borrarNodos(h.presente, ["rapida"]));
    expect(h.futuro).toEqual([]);
    expect(aplicar(h, structuredClone(h.presente))).toBe(h); // el mismo grafo no es un paso
    expect(sustituir(h, original).pasado).toBe(h.pasado);
  });
});

describe("vista de React Flow", () => {
  it("cada nodo y cada cable del grafo, con las fuentes aparte", () => {
    const g = cruce();
    const { nodos, cables } = aVista(g, cat, {
      errores: [{ codigo: "G10", nodo: "rapida", mensaje: "x" }],
    });
    expect(nodos.map((n) => n.id).sort()).toEqual(
      [...g.nodos.map((n) => n.id), idVista("precio", true)].sort(),
    );
    const total = g.nodos.reduce((s, n) => s + Object.keys(n.entradas ?? {}).length, 0);
    expect(cables).toHaveLength(total);
    expect(nodos.find((n) => n.id === "rapida")?.data.errores).toHaveLength(1);
    const deFuente = cables.filter((c) => c.source === idVista("precio", true));
    expect(deFuente.length).toBeGreaterThan(0);
    expect(deFuente.every((c) => c.data?.tipo === "precio")).toBe(true);
  });

  it("las estrategias de referencia se dibujan enteras, sin cables a puertos que no existen", () => {
    const dir = resolve(__dirname, "../../../tests/paridad/estrategias");
    const ficheros = readdirSync(dir).filter((f) => f.endsWith(".json"));
    expect(ficheros.length).toBeGreaterThanOrEqual(20);
    for (const f of ficheros) {
      const g = estrategia(f.replace(/\.json$/, ""));
      const { nodos, cables } = aVista(g, cat);
      const porId = new Map(
        nodos.flatMap((n) => (n.type === "forja" ? [[n.id, n.data] as const] : [])),
      );
      const total = g.nodos.reduce((s, n) => s + Object.keys(n.entradas ?? {}).length, 0);
      expect(cables, f).toHaveLength(total);
      for (const c of cables) {
        expect(
          porId.get(c.source)?.salidas.map((x) => x.nombre),
          f,
        ).toContain(c.sourceHandle);
        expect(
          porId.get(c.target)?.entradas.map((x) => x.nombre),
          f,
        ).toContain(c.targetHandle);
      }
    }
  });

  it("una referencia rota no dibuja cable; la marca la validación", () => {
    const g = cruce();
    const roto = {
      ...g,
      nodos: g.nodos.map((n) => (n.id === "rapida" ? { ...n, entradas: { serie: "nadie" } } : n)),
    };
    expect(aVista(roto, cat).cables.some((c) => c.target === "rapida")).toBe(false);
  });
});

describe("autodisposición", () => {
  it("coloca todos los nodos, de izquierda a derecha, y es determinista", async () => {
    const g = cruce();
    const a = await disponer(g, cat);
    const b = await disponer(g, cat);
    expect([...a.nodos.keys()].sort()).toEqual(g.nodos.map((n) => n.id).sort());
    expect(Object.keys(a.fuentes)).toEqual(["precio"]);
    expect([...a.nodos.entries()]).toEqual([...b.nodos.entries()]);
    const x = (id: string) => a.nodos.get(id)?.[0] ?? NaN;
    expect(a.fuentes.precio?.[0]).toBeLessThan(x("rapida"));
    const orden = g.nodos.find((n) => n.tipo.startsWith("orden."))?.id ?? "";
    expect(x("rapida")).toBeLessThan(x(orden));
  });
});

describe("tarjeta de orden", () => {
  it("el stop y el lote llegan por cable; la dirección es del nodo", () => {
    const g = cruce();
    const orden = g.nodos.find((n) => n.tipo.startsWith("orden."))?.id ?? "";
    const d = datosOrden(g, cat, orden);
    const campo = (e: string) => d?.campos.find((c) => c.etiqueta === e);
    expect(campo("Stop")?.origen).toBe("cable");
    expect(campo("Lote")?.origen).toBe("cable");
    expect(campo("Dirección")?.origen).toBe("nodo");
    expect(campo("Spread máximo")?.origen).toBe("vacio");
    expect(d?.estado).toBe("Lista");
    const sinStop = borrarNodos(
      g,
      g.nodos.filter((n) => n.tipo.startsWith("salida.stop")).map((n) => n.id),
    );
    expect(
      datosOrden(sinStop, cat, orden)?.campos.find((c) => c.etiqueta === "Stop"),
    ).toMatchObject({ origen: "vacio" });
    expect(datosOrden(g, cat, "rapida")).toBeNull();
  });
});

describe("cambios sin guardar", () => {
  it("el texto canónico no depende del orden de las claves ni de los nulos", () => {
    const g = cruce();
    const conNulos = { ...g, propietario: null, nodos: g.nodos.map((n) => ({ ...n, nota: null })) };
    const desordenado = Object.fromEntries(Object.entries(g).reverse());
    expect(canonico(conNulos)).toBe(canonico(g));
    expect(canonico(desordenado)).toBe(canonico(g));
    expect(canonico(mover(g, new Map([["rapida", [1, 1]]])))).not.toBe(canonico(g));
  });
});

describe("parámetros", () => {
  it("distingue los numéricos de los de opción", () => {
    expect(esNumerico({ valor: 3 })).toBe(true);
    expect(esNumerico({ valor: "largo" })).toBe(false);
  });
});

describe("señales para las velas y el Flow Heatmap", () => {
  const vista = {
    ts: [1e18, 1e18 + 9e11, 1e18 + 18e11, 1e18 + 27e11],
    o: [1, 2, 3, 4],
    h: [2, 3, 4, 5],
    l: [0, 1, 2, 3],
    c: [2, 3, 4, 5],
    senales: { compra: [0, 3], venta: [1] },
    entradas: { compra: [1, -1], venta: [2] },
    corte_holdout: "2020-01-01T00:00:00Z",
    aviso: "",
  };

  it("la señal va en el cierre de su barra y la entrada en la apertura de la siguiente", () => {
    const m = marcas(vista, { compra: "largo", venta: "corto" }, { compra: "verde" });
    const s = (ns: number) => Math.floor(ns / 1e9);
    expect(m.map((x) => [x.time, x.shape])).toEqual([
      [s(1e18), "circle"],
      [s(1e18 + 9e11), "arrowUp"],
      [s(1e18 + 9e11), "circle"],
      [s(1e18 + 18e11), "arrowDown"],
      [s(1e18 + 27e11), "circle"],
    ]);
    // La última señal aún no tiene entrada: no se dibuja flecha (-1).
    expect(m.filter((x) => x.text === "compra")).toHaveLength(1);
    expect(velas(vista)[2]).toEqual({ time: s(1e18 + 18e11), open: 3, high: 4, low: 2, close: 4 });
  });

  it("la dirección de cada orden sale de su parámetro", () => {
    expect(direcciones(estrategia("20_dos_lados_atr"))).toSatisfy((d: Record<string, string>) =>
      Object.values(d).includes("corto"),
    );
  });

  it("el calor va de bloqueado (0) a fluye (1) en escala logarítmica", () => {
    expect(nivelCalor(0)).toBe(0);
    expect(nivelCalor(20)).toBe(1);
    expect(nivelCalor(80)).toBe(1);
    expect(nivelCalor(1)).toBeGreaterThan(0.2);
    expect(nivelCalor(0.01)).toBeLessThan(0.01);
    expect(nivelCalor(2, "evento")).toBe(1); // un cruce en el 2 % de las barras ya fluye
    expect(nivelCalor(1.2, "evento")).toBeGreaterThan(nivelCalor(1.2, "senal"));
    expect(textoPct(0.05)).toBe("< 0,1 %");
    expect(textoPct(2.345)).toBe("2,3 %");
    expect(
      mapaCalor({
        cables: [{ origen: "a.x", destino: "y.a", pct: 3, barras: 9 }],
        diagnostico: [],
        ordenes: [],
        barras: 9,
        corte_holdout: "",
      }),
    ).toEqual({ "y.a": 3 });
  });
});

describe("trabajos de un clic", () => {
  const op = {
    simbolo: "XAUUSD",
    tf: "H1",
    rapida: true,
    lenguaje: "mql5" as const,
    compilar: true,
  };
  it("van sobre la versión guardada con las opciones del CLI", () => {
    expect(pedido("backtest", 3, 2, op)).toEqual({
      tipo: "backtest",
      version: { estrategia: 3, numero: 2 },
      opciones: { data: "XAUUSD", tf: "H1" },
    });
    expect(pedido("validar", 3, 2, op).opciones).toEqual({
      data: "XAUUSD",
      tf: "H1",
      rapida: true,
    });
    expect(pedido("exportar", 3, 2, op).opciones).toEqual({ mql5: true, compilar: true });
    // MQL4 no se compila: el MetaEditor de MT4 no está en el PC.
    expect(pedido("exportar", 3, 2, { ...op, lenguaje: "mql4" }).opciones).toEqual({
      mql4: true,
      compilar: false,
    });
  });

  it("de la ruta del fichero sale la versión", () => {
    const t = { opciones: { estrategia: String.raw`C:\almacen\estrategias\e3\v12.json` } } as never;
    expect(versionDe(t)).toBe(12);
    expect(versionDe({ opciones: { estrategia: "cruce.json" } } as never)).toBeNull();
  });
});

describe("paridad desde el lienzo", () => {
  it("pide la paridad con el símbolo y el periodo, y propone los seis meses cerrados", () => {
    const op = {
      simbolo: "XAUUSD",
      tf: "H1",
      rapida: true,
      lenguaje: "mql5" as const,
      compilar: false,
    };
    expect(pedido("paridad", 3, 2, { ...op, desde: "2025-01-01", hasta: "2025-06-30" })).toEqual({
      tipo: "paridad",
      version: { estrategia: 3, numero: 2 },
      opciones: { data: "XAUUSD", desde: "2025-01-01", hasta: "2025-06-30" },
    });
    expect(periodoParidad(new Date(Date.UTC(2026, 10, 7)))).toEqual({
      desde: "2026-05-01",
      hasta: "2026-10-31",
    });
    // Con corte del holdout, termina el día antes y no entra en él.
    expect(periodoParidad(new Date(Date.UTC(2026, 10, 7)), "2024-11-15T23:48:00Z")).toEqual({
      desde: "2024-05-15",
      hasta: "2024-11-14",
    });
  });
});
