/** GenomeLab (plan de la fase 7, §1): la evolución de la aptitud por generación y los ganadores,
 * cada uno con lo que cambia frente a la base. Lee `genoma.json`, `base.json` y `ganador_k.json`
 * de `forja genoma`. Los ganadores se eligieron dentro de muestra: hay que validarlos. */
import { Aviso, Panel, Tabla } from "../diseno";
import { urlResultado } from "../lienzo/api";
import { diferenciaCopiloto } from "../lienzo/diferenciaCopiloto";
import type { Grafo } from "../lienzo/modelo";
import { tiene, useFichero, type Carpeta } from "./datos";
import "./estres.css";

interface Fila {
  hash_logica: string;
  generacion: number;
  origen: string;
  nodos: number;
  puntuacion: number;
  aptitud: number;
  metricas: Record<string, number | null>;
  fichero?: string;
}

interface DatosGenoma {
  base: Fila;
  simbolo: string;
  tf: string;
  tramo: { desde: string; hasta: string; corte_holdout: string };
  config: { poblacion: number; generaciones: number; lambda_nodo: number };
  evaluados: number;
  descartados: number;
  historia: { mejor: number; media: number }[];
  top: Fila[];
  avisos: string[];
}

function num(x: number | null | undefined, d = 3): string {
  return x === null || x === undefined || !Number.isFinite(x) ? "—" : x.toFixed(d);
}

/** Una línea por generación, sin librería: la mejor aptitud y la media. */
function Evolucion({ historia }: { historia: DatosGenoma["historia"] }) {
  const ancho = 520;
  const alto = 140;
  const valores = historia.flatMap((h) => [h.mejor, h.media]).filter(Number.isFinite);
  const min = Math.min(...valores, 0);
  const max = Math.max(...valores, 1e-9);
  const x = (i: number) => (historia.length < 2 ? ancho / 2 : (i / (historia.length - 1)) * (ancho - 20) + 10);
  const y = (v: number) => alto - 10 - ((v - min) / (max - min || 1)) * (alto - 20);
  const linea = (k: "mejor" | "media") =>
    historia.map((h, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(h[k]).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${ancho} ${alto}`} role="img" aria-label="Aptitud por generación" className="genoma-evolucion">
      <path d={linea("media")} fill="none" stroke="var(--texto-suave)" strokeWidth={1.5} strokeDasharray="4 3" />
      <path d={linea("mejor")} fill="none" stroke="var(--acento)" strokeWidth={2} />
    </svg>
  );
}

function Cambios({ carpeta, fichero, base }: { carpeta: string; fichero: string; base: Grafo | undefined }) {
  const g = useFichero<Grafo>(carpeta, fichero);
  if (!g.data || !base) return <span>…</span>;
  const d = diferenciaCopiloto(base, g.data);
  const partes = [
    ...Object.entries(d.marcas).map(([id, m]) => `${m === "anadido" ? "+" : "~"} ${id}`),
    ...d.borrados.map((id) => `− ${id}`),
  ];
  return <span>{partes.length ? partes.join(" · ") : "sin cambios de estructura"}</span>;
}

export function PantallaGenoma({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "genoma.json");
  const datos = useFichero<DatosGenoma>(carpeta.carpeta, "genoma.json", hay);
  const base = useFichero<Grafo>(carpeta.carpeta, "base.json", tiene(carpeta, "base.json"));
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene genoma.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const mejor = d.top[0];
  return (
    <>
      <Aviso nivel={mejor && mejor.aptitud > d.base.aptitud ? "info" : "advertencia"} titulo="GenomeLab">
        {d.evaluados} individuos en {d.config.generaciones} generaciones ({d.descartados} hijos no validaron).
        {mejor
          ? ` El mejor tiene aptitud ${num(mejor.aptitud)} frente a ${num(d.base.aptitud)} de la base.`
          : " Ninguno con aptitud positiva."}
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Panel titulo="Evolución de la aptitud">
        <Evolucion historia={d.historia} />
        <p className="estres-nota">
          Línea continua: la mejor de cada generación; discontinua: la media. Dentro de muestra, del{" "}
          {d.tramo.desde.slice(0, 10)} al {d.tramo.hasta.slice(0, 10)}, con λ = {d.config.lambda_nodo} por nodo de más.
        </p>
      </Panel>
      <Panel titulo="Ganadores (estructuras distintas)">
        <Tabla
          columnas={[
            { clave: "a", titulo: "Aptitud", celda: (f: Fila) => num(f.aptitud), numerica: true },
            { clave: "p", titulo: "Puntuación", celda: (f: Fila) => num(f.puntuacion), numerica: true },
            { clave: "n", titulo: "Nodos", celda: (f: Fila) => String(f.nodos), numerica: true },
            { clave: "g", titulo: "Generación", celda: (f: Fila) => String(f.generacion), numerica: true },
            { clave: "o", titulo: "Origen", celda: (f: Fila) => f.origen },
            {
              clave: "c",
              titulo: "Cambios frente a la base",
              celda: (f: Fila) =>
                f.fichero ? <Cambios carpeta={carpeta.carpeta} fichero={f.fichero} base={base.data} /> : "—",
            },
            {
              clave: "j",
              titulo: "Grafo",
              celda: (f: Fila) =>
                f.fichero ? (
                  <a href={urlResultado(`${carpeta.carpeta}/${f.fichero}`)} download={f.fichero}>
                    {f.fichero}
                  </a>
                ) : (
                  "—"
                ),
            },
          ]}
          filas={d.top}
        />
        <p className="estres-nota">
          Ábrelos en el lienzo con «Abrir un grafo JSON» y valídalos con la suite completa: cada uno hereda la
          N de toda la búsqueda (ADR-0051).
        </p>
      </Panel>
    </>
  );
}
