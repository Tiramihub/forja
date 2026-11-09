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
