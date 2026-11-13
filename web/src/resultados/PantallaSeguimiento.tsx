import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Aviso, Panel, Tabla } from "../diseno";
import { tiene, useFichero, type Carpeta } from "./datos";
import { pct, valorP } from "./quantlab";
import "./estres.css";

/** Lo que leen las pantallas de la fase 11: `seguimiento.json` y `broker.json`. */
export interface EstadoWald {
  n: number;
  aciertos: number;
  llr: number;
  veredicto: "en_curso" | "superado" | "rechazado";
  decidido_en: number | null;
}

interface ContratoSeguido {
  senal: string;
  entra: string;
  vence: string;
  gana: boolean;
}

interface DatosSeguimiento {
  simbolo: string;
  tf: string;
  vencimiento: number;
  pago: number;
  direccion: number;
  congelado: string;
  datos_hasta: string;
  origen: string;
  wald: {
    p0: number;
    p1: number;
    alfa: number;
    beta: number;
    tope: number;
    arriba: number;
    abajo: number;
  };
  estado: EstadoWald;
  contratos: ContratoSeguido[];
  anomalos: number;
}

interface DatosBroker {
  fichero: string;
  desde: string;
  hasta: string;
  operaciones: number;
  otc: number;
  con_referencia: number;
  cotizacion: {
    precios: number;
    desviacion_mediana_pb: number | null;
    desviacion_abs_mediana_pb: number | null;
    desviacion_p95_pb: number | null;
    dentro_del_minuto: number | null;
  };
  resultado: {
    comparables: number;
    coinciden: number | null;
    discrepan: {
      apertura: string;
      activo: string;
      broker: string;
      dukascopy: string;
    }[];
  };
  pago: {
    mediano: number | null;
    por_activo: Record<string, { n: number; mediano: number }>;
  };
  acierto: {
    n: number;
    aciertos: number;
    acierto: number | null;
    empates: number;
    exigido: number | null;
    p: number;
  };
  avisos: string[];
}

export const ESTADOS: Record<EstadoWald["veredicto"], string> = {
  en_curso: "En curso",
  superado: "Superado",
  rechazado: "Rechazado",
};

/** El estado en una línea: «En curso: 6 contratos, acierto 66,7 %». */
export function textoEstado(e: EstadoWald): string {
  const a = e.n ? pct(e.aciertos / e.n, 1) : "—";
  const base = `${ESTADOS[e.veredicto]}: ${e.n} contratos, acierto ${a}`;
  return e.decidido_en
    ? `${base} (decidido en el contrato ${e.decidido_en})`
    : base;
}

/** Qué parte del camino lleva la suma de Wald hacia uno de sus dos límites (−1 a 1). */
export function avance(llr: number, arriba: number, abajo: number): number {
  if (llr >= 0) return Math.min(1, llr / arriba);
  return -Math.min(1, llr / abajo);
}

function pb(x: number | null | undefined): string {
  return x === null || x === undefined
    ? "—"
    : `${x.toFixed(2).replace(".", ",")} pb`;
}

const lado = (d: number) => (d > 0 ? "largo" : "corto");

/** Pantalla de un seguimiento hacia delante: la regla congelada y su prueba de Wald. */
export function PantallaSeguimiento({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "seguimiento.json");
  const datos = useFichero<DatosSeguimiento>(
    carpeta.carpeta,
    "seguimiento.json",
    hay,
  );
  const d = datos.data;
  if (!hay)
    return (
      <Aviso nivel="error">Este resultado no tiene seguimiento.json.</Aviso>
    );
  if (!d) return <p>Cargando…</p>;
  const e = d.estado;
  const w = d.wald;
  const ultimos = [...d.contratos].reverse().slice(0, 30);
  return (
    <>
      <Aviso
        nivel={e.veredicto === "superado" ? "info" : "advertencia"}
        titulo={`${d.simbolo} ${d.tf} · ${lado(d.direccion)} a ${d.vencimiento} barras`}
      >
        {textoEstado(e)}. Congelada el {d.congelado.slice(0, 10)}: solo cuentan
        los contratos que entran después, con datos hasta el{" "}
        {d.datos_hasta.slice(0, 10)}.
        {d.anomalos
          ? ` ${d.anomalos} contratos quedaron fuera por spread anómalo.`
          : ""}
      </Aviso>
      <Panel titulo="La prueba de Wald">
        <p>
          Sin ventaja, acertaría el {pct(w.p0, 1)} (lo exigido con un pago del{" "}
          {Math.round(100 * d.pago)} %); con la ventaja que vale la pena, el{" "}
          {pct(w.p1, 1)}. Se supera si la suma llega a{" "}
          {w.arriba.toFixed(2).replace(".", ",")} y se rechaza si baja a{" "}
          {w.abajo.toFixed(2).replace(".", ",")} o si llega a {w.tope} contratos
          sin decidir. Ahora va en {e.llr.toFixed(2).replace(".", ",")} (
          {Math.round(100 * avance(e.llr, w.arriba, w.abajo))} % del camino
          hacia {e.llr >= 0 ? "superar" : "rechazar"}).
        </p>
        <p className="estres-nota">
          Mirarla tras cada contrato no es hacer trampa: la prueba está hecha
          para eso. Mirar un valor p cada semana y parar cuando sale bien sí lo
          sería.
        </p>
      </Panel>
      <Panel titulo="Los últimos contratos">
        <Tabla
          columnas={[
            {
              clave: "e",
              titulo: "Entra",
              celda: (c: ContratoSeguido) =>
                c.entra.slice(0, 16).replace("T", " "),
            },
            {
              clave: "v",
              titulo: "Vence",
              celda: (c) => c.vence.slice(0, 16).replace("T", " "),
            },
            {
              clave: "g",
              titulo: "Resultado",
              celda: (c) => (c.gana ? "gana" : "pierde"),
            },
          ]}
          filas={ultimos}
        />
        {!ultimos.length && (
          <p className="estres-nota">
            Aún no hay contratos: se actualiza con{" "}
            <code>forja seguimiento</code>.
          </p>
        )}
      </Panel>
    </>
  );
}

/** Pantalla de un historial del bróker frente a Dukascopy. */
export function PantallaBroker({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "broker.json");
  const datos = useFichero<DatosBroker>(carpeta.carpeta, "broker.json", hay);
  const d = datos.data;
  if (!hay)
    return <Aviso nivel="error">Este resultado no tiene broker.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const c = d.cotizacion;
  const a = d.acierto;
  const coincide = d.resultado.coinciden;
  return (
    <>
      <Aviso
        nivel={coincide !== null && coincide < 0.95 ? "advertencia" : "info"}
        titulo={`Historial ${d.fichero}`}
      >
        {d.operaciones} operaciones del {d.desde.slice(0, 10)} al{" "}
        {d.hasta.slice(0, 10)} ({d.otc} OTC, sin referencia); {d.con_referencia}{" "}
        comparadas con Dukascopy. Forja solo lee el fichero que exportas: no se
        conecta al bróker.
      </Aviso>
      <Panel titulo="Tu acierto">
        <p>
          {pct(a.acierto, 1)} en {a.n} operaciones ({a.empates} empates aparte),
          frente al {pct(a.exigido, 1)} que exige el pago mediano del{" "}
          {pct(d.pago.mediano, 1)} (p {valorP(a.p)}).
        </p>
      </Panel>
      <Panel titulo="La cotización del bróker">
        <p>
          Desviación mediana {pb(c.desviacion_mediana_pb)} (absoluta{" "}
          {pb(c.desviacion_abs_mediana_pb)}; el 95 % por debajo de{" "}
          {pb(c.desviacion_p95_pb)}), con {pct(c.dentro_del_minuto, 1)} de los
          precios dentro del rango de su minuto. Resultados que coinciden con
          Dukascopy: {pct(coincide, 1)} de {d.resultado.comparables}.
        </p>
        <p className="estres-nota">
          Es una comparación de un minuto: el bróker liquida al segundo. Una
          desviación sistemática o muchos resultados distintos dicen que una
          ventaja medida en Dukascopy no se traslada sin más a ese bróker.
        </p>
      </Panel>
      <Panel titulo="Pago real">
        <Tabla
          columnas={[
            {
              clave: "a",
              titulo: "Activo y vencimiento",
              celda: (f: [string, { n: number; mediano: number }]) => f[0],
            },
            {
              clave: "n",
              titulo: "Ganadas",
              numerica: true,
              celda: (f) => String(f[1].n),
            },
            {
              clave: "p",
              titulo: "Pago mediano",
              numerica: true,
              celda: (f) => pct(f[1].mediano, 1),
            },
          ]}
          filas={Object.entries(d.pago.por_activo)}
        />
      </Panel>
      {d.avisos.length > 0 && (
        <Aviso nivel="advertencia" titulo="Filas que no se pudieron leer">
          {d.avisos.slice(0, 5).join(" · ")}
        </Aviso>
      )}
    </>
  );
}

interface ResumenSeguimiento {
  carpeta: string;
  modo: "seguimiento" | "broker";
  actualizada: string;
  simbolo?: string;
  tf?: string;
  vencimiento?: number;
  direccion?: number;
  estado?: EstadoWald;
  operaciones?: number;
  fichero?: string;
}

/** La lista de seguimientos e historiales del bróker, bajo la de campañas. */
export function ListaSeguimientos() {
  const lista = useQuery({
    queryKey: ["seguimientos"],
    queryFn: async () => {
      const r = await fetch("/api/binarias/seguimientos");
      if (!r.ok) throw new Error(`la API respondió ${r.status}`);
      return (await r.json()) as ResumenSeguimiento[];
    },
  });
  if (!lista.data?.length) return null;
  return (
    <>
      <h2 className="resultado-subtitulo">Binarias: seguimiento y bróker</h2>
      <ul className="resultado-lista">
        {lista.data.map((s) => (
          <li key={s.carpeta}>
            <Link to={`/resultados?ruta=${encodeURIComponent(s.carpeta)}`}>
              <b>
                {s.modo === "seguimiento"
                  ? `${s.simbolo} ${s.tf} · ${lado(s.direccion ?? 1)} a ${s.vencimiento} barras`
                  : `Historial ${s.fichero}`}
              </b>
            </Link>
            <span>
              {s.modo === "seguimiento" && s.estado
                ? textoEstado(s.estado)
                : `${s.operaciones ?? 0} operaciones`}
            </span>
            <span className="cifras resultado-fecha">
              {s.actualizada.slice(0, 16).replace("T", " ")}
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}
