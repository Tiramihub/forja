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

  it("las 20 estrategias de referencia se dibujan enteras, sin cables a puertos que no existen", () => {
    const dir = resolve(__dirname, "../../../tests/paridad/estrategias");
    const ficheros = readdirSync(dir).filter((f) => f.endsWith(".json"));
    expect(ficheros).toHaveLength(20);
    for (const f of ficheros) {
      const g = estrategia(f.replace(/\.json$/, ""));
      const { nodos, cables } = aVista(g, cat);
      const porId = new Map(nodos.map((n) => [n.id, n.data]));
      const total = g.nodos.reduce((s, n) => s + Object.keys(n.entradas ?? {}).length, 0);
      expect(cables, f).toHaveLength(total);
      for (const c of cables) {
        expect(porId.get(c.source)?.salidas.map((x) => x.nombre), f).toContain(c.sourceHandle);
        expect(porId.get(c.target)?.entradas.map((x) => x.nombre), f).toContain(c.targetHandle);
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
    expect(datosOrden(sinStop, cat, orden)?.campos.find((c) => c.etiqueta === "Stop")).toMatchObject(
      { origen: "vacio" },
    );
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
