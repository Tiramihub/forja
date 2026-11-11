/** Diseñador multi-régimen (plan de la fase 7, §2): qué sub-estrategia va en cada estado y en cada
 * dirección, con las mejores candidatas de cada uno, y la estrategia elegida para validar. Lee
 * `multiregimen.json` de `forja multiregimen`. */
import { Aviso, Panel, Tabla } from "../diseno";
import { urlResultado } from "../lienzo/api";
import { tiene, useFichero, type Carpeta } from "./datos";
import "./estres.css";

interface PuntuacionCandidata {
  candidata: string;
  n: number;
  media_r: number;
  sqn: number;
}

interface Lado {
  opciones: string[];
  elegida: string | null;
  puntuaciones: PuntuacionCandidata[];
}

interface Estado {
  estado: string;
  nombre: string;
  lados: { largo: Lado; corto: Lado };
}

interface DatosMultiRegimen {
  simbolo: string;
  tf: string;
  tramo: { desde: string; hasta: string };
  candidatas: string[];
  descartadas: Record<string, string>;
  estados: Estado[];
  combinaciones: { puntuacion: number }[];
  mejor: { puntuacion: number; nodos: number; fichero: string; metricas: Record<string, number | null> } | null;
  avisos: string[];
}

function num(x: number | null | undefined, d = 2): string {
  return x === null || x === undefined || !Number.isFinite(x) ? "—" : x.toFixed(d);
}

function celda(l: Lado): string {
  if (!l.elegida) return l.puntuaciones.length ? "ninguna (no mejora el conjunto)" : "—";
  const p = l.puntuaciones.find((x) => x.candidata === l.elegida);
  return p ? `${l.elegida} · SQN ${num(p.sqn)} en ${p.n} op.` : l.elegida;
}

export function PantallaMultiRegimen({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "multiregimen.json");
  const datos = useFichero<DatosMultiRegimen>(carpeta.carpeta, "multiregimen.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene multiregimen.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  return (
    <>
      <Aviso nivel={d.mejor ? "info" : "advertencia"} titulo={`Multi-régimen ${d.simbolo} ${d.tf}`}>
        {d.candidatas.length} candidatas y {d.combinaciones.length} combinaciones probadas.
        {d.mejor
          ? ` La elegida puntúa ${num(d.mejor.puntuacion, 3)} dentro de muestra, con ${d.mejor.nodos} nodos.`
          : " Ningún estado tiene una candidata con ventaja."}
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Panel titulo="Una sub-estrategia por estado">
        <Tabla
          columnas={[
            { clave: "e", titulo: "Estado", celda: (e: Estado) => e.nombre },
            { clave: "l", titulo: "Largos", celda: (e: Estado) => celda(e.lados.largo) },
            { clave: "c", titulo: "Cortos", celda: (e: Estado) => celda(e.lados.corto) },
          ]}
          filas={d.estados}
        />
        <p className="estres-nota">
          Cada candidata corre una vez del {d.tramo.desde.slice(0, 10)} al {d.tramo.hasta.slice(0, 10)}; sus
          operaciones se reparten por el régimen en que se decidieron y se puntúan con el SQN en R. La
          combinación se elige como un todo, con los cambios de régimen dentro.
        </p>
        {d.mejor && (
          <p>
            <a href={urlResultado(`${carpeta.carpeta}/${d.mejor.fichero}`)} download="multiregimen.json">
              Descargar la estrategia
            </a>{" "}
            y ábrela en el lienzo con «Abrir un grafo JSON» para validarla.
          </p>
        )}
      </Panel>
      {Object.keys(d.descartadas).length > 0 && (
        <Panel titulo="Candidatas que no sirven de sub-estrategia">
          <ul className="estres-nota">
            {Object.entries(d.descartadas).map(([c, motivo]) => (
              <li key={c}>
                {c}: {motivo}
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </>
  );
}
