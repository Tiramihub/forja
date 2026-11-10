import type { NombreIcono, TipoPuerto } from "../diseno";
import type { Compatibles, TipoNodo } from "./modelo";

export const CATEGORIA_FUENTE = "fuente";

/** Orden y nombre de las categorías en la paleta. */
export const CATEGORIAS: { id: string; nombre: string; icono: NombreIcono }[] = [
  { id: "fuente", nombre: "Fuentes", icono: "base" },
  { id: "indicador", nombre: "Indicadores", icono: "tendencia" },
  { id: "nivel", nombre: "Niveles", icono: "niveles" },
  { id: "estructura", nombre: "Estructura", icono: "niveles" },
  { id: "matematica", nombre: "Matemática", icono: "calculadora" },
  { id: "logica", nombre: "Lógica", icono: "ramas" },
  { id: "filtro", nombre: "Filtros", icono: "embudo" },
  { id: "ia", nombre: "IA", icono: "ramas" },
  { id: "datos", nombre: "Datos", icono: "base" },
  { id: "orden", nombre: "Órdenes", icono: "puerta" },
  { id: "salida", nombre: "Salidas", icono: "diana" },
  { id: "riesgo", nombre: "Riesgo", icono: "escudo" },
  { id: "guardian", nombre: "Guardian", icono: "escudo" },
  { id: "gestion", nombre: "Gestión", icono: "martillo" },
  { id: "visual", nombre: "Visual", icono: "ojo" },
];

export function iconoDe(categoria: string): NombreIcono {
  return CATEGORIAS.find((c) => c.id === categoria)?.icono ?? "info";
}

export interface EntradaDeTipo {
  nombre: string;
  tipo: TipoPuerto;
  opcional: boolean;
}

function sinAcentos(t: string): string {
  return t.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
}

/** El catálogo de la API, con las búsquedas que necesita el lienzo. No repite ninguna regla:
 * la compatibilidad de puertos llega hecha del núcleo (`/api/puertos`). */
export class Catalogo {
  private readonly tipos: Map<string, TipoNodo>;

  constructor(
    lista: TipoNodo[],
    private readonly compatibles: Compatibles,
  ) {
    this.tipos = new Map(lista.map((t) => [t.tipo, t]));
  }

  buscar(tipo: string): TipoNodo | undefined {
    return this.tipos.get(tipo);
  }

  /** La fuente de sistema que se referencia por su nombre (`precio` -> `fuente.precio`). */
  fuente(nombre: string): TipoNodo | undefined {
    const t = this.tipos.get(`${CATEGORIA_FUENTE}.${nombre}`);
    return t?.categoria === CATEGORIA_FUENTE ? t : undefined;
  }

  nombresDeFuente(): string[] {
    return [...this.tipos.values()]
      .filter((t) => t.categoria === CATEGORIA_FUENTE)
      .map((t) => t.tipo.slice(CATEGORIA_FUENTE.length + 1));
  }

  porCategoria(categoria: string): TipoNodo[] {
    return [...this.tipos.values()]
      .filter((t) => t.categoria === categoria)
      .sort((a, b) => a.tipo.localeCompare(b.tipo));
  }

  /** Las categorías con nodos, en el orden de la paleta; las desconocidas, al final. */
  categorias(): string[] {
    const hay = new Set([...this.tipos.values()].map((t) => t.categoria));
    const conocidas = CATEGORIAS.map((c) => c.id).filter((c) => hay.has(c));
    return [...conocidas, ...[...hay].filter((c) => !conocidas.includes(c)).sort()];
  }

  /** Por nombre, tipo o descripción, sin distinguir mayúsculas ni acentos. */
  filtrar(texto: string): TipoNodo[] {
    const q = sinAcentos(texto.trim());
    if (!q) return [];
    return [...this.tipos.values()]
      .filter((t) => sinAcentos(`${t.tipo} ${t.descripcion}`).includes(q))
      .sort((a, b) => a.tipo.localeCompare(b.tipo));
  }

  entradas(tipo: TipoNodo): EntradaDeTipo[] {
    return [
      ...Object.entries(tipo.entradas).map(([nombre, t]) => ({ nombre, tipo: t, opcional: false })),
      ...Object.entries(tipo.entradas_opcionales).map(([nombre, t]) => ({
        nombre,
        tipo: t,
        opcional: true,
      })),
    ];
  }

  compatible(salida: TipoPuerto, entrada: TipoPuerto): boolean {
    return this.compatibles[salida]?.includes(entrada) ?? false;
  }
}

export function nombreCorto(tipo: string): string {
  return tipo.split(".", 2)[1] ?? tipo;
}
