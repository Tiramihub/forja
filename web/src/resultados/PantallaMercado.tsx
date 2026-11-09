import { Aviso, Panel, Tabla } from "../diseno";
import { tiene, useFichero, type Carpeta } from "./datos";
import { pct, valorP } from "./quantlab";
import "./estres.css";

interface FilaPatron {
  seccion?: string;
  patron: string;
  n: number;
  media: number | null;
  base: number | null;
  ventaja: number | null;
  acierto: number | null;
  p: number;
  q: number;
  estable: boolean;
  significativo: boolean;
}

interface DatosMercado {
  simbolo: string;
  timeframe: string;
  corte: string;
  desde: string;
  hasta: string;
  secciones: { id: string; titulo: string; resumen: string; filas: Record<string, unknown>[] }[];
  patrones_mirados: number;
  significativos: number;
  estables_y_significativos: number;
  pruebas_en_familia: number;
  avisos: string[];
}

/** «Sí» si es significativo tras Benjamini-Hochberg y estable en los tres tercios. */
export function solidez(f: { significativo: boolean; estable: boolean }): string {
  if (f.significativo && f.estable) return "Sí";
  return f.significativo ? "Solo en parte" : "No";
}

function TablaPatrones({ filas, conSeccion }: { filas: FilaPatron[]; conSeccion: boolean }) {
  const seccion = { clave: "s", titulo: "Sección", celda: (f: FilaPatron) => f.seccion ?? "" };
  return (
    <Tabla
      columnas={[
        ...(conSeccion ? [seccion] : []),
        { clave: "p", titulo: "Patrón", celda: (f) => f.patron },
        { clave: "n", titulo: "Barras", numerica: true, celda: (f) => String(f.n) },
        { clave: "v", titulo: "Ventaja", numerica: true, celda: (f) => pct(f.ventaja, 4, true) },
        { clave: "a", titulo: "Al alza", numerica: true, celda: (f) => pct(f.acierto, 1) },
        { clave: "q", titulo: "q (BH)", numerica: true, celda: (f) => valorP(f.q) },
        { clave: "e", titulo: "Sólido", celda: (f) => solidez(f) },
      ]}
      filas={filas}
    />
  );
}

/** Pantalla del análisis de mercado: la radiografía del activo, sección a sección. */
export function PantallaMercado({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "mercado.json");
  const datos = useFichero<DatosMercado>(carpeta.carpeta, "mercado.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene mercado.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  return (
    <>
      <Aviso
        nivel={d.estables_y_significativos ? "info" : "advertencia"}
        titulo={`${d.simbolo} ${d.timeframe}`}
      >
        {d.patrones_mirados} patrones mirados, {d.estables_y_significativos} sólidos (significativos
        tras Benjamini-Hochberg y estables en los tres tercios). Datos hasta el corte del holdout (
        {d.corte.slice(0, 10)}).
      </Aviso>
      {d.secciones.map((s) => (
        <Panel key={s.id} titulo={s.titulo}>
          <p className="estres-nota">{s.resumen}</p>
          {s.id === "distribucion" ? (
            <dl className="estres-ficha">
              {Object.entries(s.filas[0] ?? {}).map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd className="cifras">{typeof v === "number" ? v.toPrecision(4) : String(v)}</dd>
                </div>
              ))}
            </dl>
          ) : (
            s.filas.length > 0 && (
              <TablaPatrones
                filas={s.filas as unknown as FilaPatron[]}
                conSeccion={s.id === "cruce" || s.id === "resumen"}
              />
            )
          )}
        </Panel>
      ))}
      <p className="estres-nota">
        Cada patrón mirado cuenta en el registro: la familia del mercado suma {d.pruebas_en_familia}{" "}
        pruebas. Un patrón sólido es un buen punto de partida para una estrategia, que luego hay que
        validar.
      </p>
    </>
  );
}

interface DatosEscaner {
  simbolo: string;
  timeframe: string;
  barras: number;
  desde: string;
  hasta: string;
  familias: { familia: string; nombre: string; marca: string; metricas: Record<string, number | null> }[];
  regimen: { dominante: string | null; ultimo: string | null };
  avisos: string[];
}

const COLUMNAS_ESCANER: [string, string][] = [
  ["numero", "Operaciones"],
  ["profit_factor", "PF"],
  ["sharpe", "Sharpe"],
  ["sortino", "Sortino"],
  ["calmar", "Calmar"],
  ["retorno_total_pct", "Retorno %"],
  ["max_dd_pct", "DD máx. %"],
  ["acierto_pct", "Acierto %"],
  ["expectativa_r", "Esperanza R"],
];

function cifra(x: number | null | undefined): string {
  return x === null || x === undefined ? "—" : Number.isInteger(x) ? String(x) : x.toFixed(2);
}

/** Pantalla del escáner: las 8 familias sobre las últimas barras, con «best» y «avoid». */
export function PantallaEscaner({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "escaner.json");
  const datos = useFichero<DatosEscaner>(carpeta.carpeta, "escaner.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene escaner.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const best = d.familias.find((f) => f.marca === "best");
  return (
    <>
      <Aviso nivel={best ? "info" : "advertencia"} titulo={`${d.simbolo} ${d.timeframe}`}>
        {best
          ? `La que mejor va en las últimas ${d.barras} barras: ${best.nombre}.`
          : `Ninguna familia tiene ventaja clara en las últimas ${d.barras} barras.`}{" "}
        Régimen dominante: {d.regimen.dominante ?? "—"}; ahora: {d.regimen.ultimo ?? "—"}.
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Panel titulo="Las 8 familias">
        <Tabla
          columnas={[
            { clave: "f", titulo: "Familia", celda: (f) => f.nombre },
            { clave: "m", titulo: "", celda: (f) => f.marca },
            ...COLUMNAS_ESCANER.map(([k, titulo]) => ({
              clave: k,
              titulo,
              numerica: true,
              celda: (f: DatosEscaner["familias"][number]) => cifra(f.metricas[k]),
            })),
          ]}
          filas={d.familias}
        />
        <p className="estres-nota">
          Cada familia es una estrategia fija y sencilla, con costes, del {d.desde.slice(0, 10)} al{" "}
          {d.hasta.slice(0, 10)}. La mejor es un punto de partida: ábrela, ajústala y valídala.
        </p>
      </Panel>
    </>
  );
}
