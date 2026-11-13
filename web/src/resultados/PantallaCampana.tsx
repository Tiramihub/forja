import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Aviso, Panel, Tabla } from "../diseno";
import {
  type DatosCampana,
  ETAPAS,
  type Hipotesis,
  lado,
  nombreVeredicto,
  type ResumenCampana,
} from "./campana";
import { tiene, useFichero, type Carpeta } from "./datos";
import { pct, valorP } from "./quantlab";
import "./estres.css";

/** En `/resultados`: las campañas del almacén, también las lanzadas desde el CLI. */
/** «H1, H4 y D1». */
export function lista(xs: string[]): string {
  return xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} y ${xs.at(-1)}`;
}

/** El patrón con su horizonte, si es de más de una barra (fase 12). */
export function patronConHorizonte(h: { seccion: string; patron: string; horizonte?: number }) {
  const n = h.horizonte ?? 1;
  return `${h.seccion} · ${h.patron}${n > 1 ? ` · a ${n} barras` : ""}`;
}

export function ListaCampanas() {
  const lista = useQuery({
    queryKey: ["campanas"],
    queryFn: async () => {
      const r = await fetch("/api/campanas");
      if (!r.ok) throw new Error(`la API respondió ${r.status}`);
      return (await r.json()) as ResumenCampana[];
    },
  });
  if (!lista.data?.length) return null;
  return (
    <>
      <h2 className="resultado-subtitulo">Campañas</h2>
      <ul className="resultado-lista">
        {lista.data.map((c) => (
          <li key={c.carpeta}>
            <Link to={`/resultados?ruta=${encodeURIComponent(c.carpeta)}`}>
              <b>
                {c.modo === "binaria" ? "Campaña binaria" : "Campaña"} {c.huella}
              </b>
            </Link>
            <span>
              {c.activos} activos · {c.tfs.join(", ")} ·{" "}
              {c.modo === "binaria"
                ? `${c.embudo.confirmadas ?? 0} confirmados de ${c.embudo.mirados ?? 0} contratos`
                : `${c.embudo.candidatas ?? 0} candidatas de ${c.embudo.mirados ?? 0} patrones`}
            </span>
            <span className="cifras resultado-fecha">
              {c.actualizada.slice(0, 16).replace("T", " ")}
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}

function AbrirEnLienzo({ carpeta, h }: { carpeta: string; h: Hipotesis }) {
  const navegar = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const abrir = async () => {
    setError(null);
    try {
      const r = await fetch("/api/campanas/estrategia", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ carpeta, id: h.id }),
      });
      const cuerpo = (await r.json()) as { detail?: unknown; estrategia?: { id: number } };
      if (!r.ok) {
        throw new Error(
          typeof cuerpo.detail === "string" ? cuerpo.detail : `la API respondió ${r.status}`,
        );
      }
      if (cuerpo.estrategia) navegar(`/lienzo/${cuerpo.estrategia.id}`);
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    }
  };
  return (
    <>
      <button type="button" className="herramienta" onClick={() => void abrir()}>
        Abrir en el lienzo
      </button>
      {error && <span className="paleta-nota">{error}</span>}
    </>
  );
}

function Validacion({ h }: { h: Hipotesis }) {
  const carpeta = h.validacion?.carpeta;
  if (!carpeta) return <>{nombreVeredicto(h)}</>;
  return (
    <Link to={`/resultados?ruta=${encodeURIComponent(`resultados/${carpeta}`)}`}>
      {nombreVeredicto(h)}
    </Link>
  );
}

/** Pantalla de una campaña: el embudo, las hipótesis y sus validaciones (plan de la fase 9). */
export function PantallaCampana({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "campana.json");
  const datos = useFichero<DatosCampana>(carpeta.carpeta, "campana.json", hay);
  const [todas, setTodas] = useState(false);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene campana.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const filas = todas ? d.hipotesis : d.hipotesis.filter((h) => h.confirmada && h.cubre_coste);
  const e = d.embudo;
  const candidatas = e.candidatas ?? 0;
  return (
    <>
      <Aviso nivel={candidatas ? "info" : "advertencia"} titulo={`Campaña ${d.huella.slice(0, 16)}`}>
        {d.activos.length} activos en {lista(d.tfs)}: {e.mirados} patrones mirados,{" "}
        {e.confirmadas} hipótesis confirmadas, {e.cubren_coste} cubren el coste y {candidatas}{" "}
        {candidatas === 1 ? "candidata" : "candidatas"} al examen. El holdout no se ha abierto.
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Panel titulo="Embudo">
        <Tabla
          columnas={[
            { clave: "e", titulo: "Etapa", celda: (f: [string, string]) => f[1] },
            { clave: "n", titulo: "Cuántos", numerica: true, celda: (f) => String(e[f[0]] ?? 0) },
          ]}
          filas={ETAPAS}
        />
        <p className="estres-nota">
          Descubrimiento en el primer {Math.round(100 * d.reparto)} % del tramo anterior al corte,
          con Benjamini-Hochberg sobre toda la campaña y estabilidad en tercios; confirmación, una
          sola vez, en el resto; la ventaja confirmada debe cubrir{" "}
          {String(d.margen_coste).replace(".", ",")} veces el coste de cada operación. Cada patrón
          mirado cuenta en la N de las estrategias.
        </p>
      </Panel>
      <Panel titulo={todas ? "Todas las hipótesis" : "Las que cubren el coste"}>
        <label className="paleta-nota">
          <input type="checkbox" checked={todas} onChange={(x) => setTodas(x.target.checked)} /> Ver
          también las que no se confirmaron o no cubren el coste
        </label>
        <Tabla
          columnas={[
            { clave: "a", titulo: "Activo", celda: (h: Hipotesis) => `${h.simbolo} ${h.tf}` },
            { clave: "p", titulo: "Patrón", celda: (h) => patronConHorizonte(h) },
            { clave: "l", titulo: "Lado", celda: (h) => lado(h) },
            {
              clave: "vd",
              titulo: "Ventaja (desc.)",
              numerica: true,
              celda: (h) => pct(h.descubrimiento.ventaja, 4, true),
            },
            {
              clave: "qc",
              titulo: "q (conf.)",
              numerica: true,
              celda: (h) => valorP(h.confirmacion.q),
            },
            {
              clave: "b",
              titulo: "Bruto",
              numerica: true,
              celda: (h) => pct(h.confirmacion.bruto, 4, true),
            },
            {
              clave: "c",
              titulo: "Coste",
              numerica: true,
              celda: (h) => pct(h.confirmacion.coste, 4),
            },
            {
              clave: "s",
              titulo: "Cotización",
              celda: (h) =>
                h.confirmacion.sospechosa
                  ? `sospechosa (${pct(h.confirmacion.anomalos, 0)} en barras de spread anómalo)`
                  : "",
            },
            { clave: "v", titulo: "Validación", celda: (h) => <Validacion h={h} /> },
            {
              clave: "x",
              titulo: "",
              celda: (h) => (h.estrategia ? <AbrirEnLienzo carpeta={carpeta.carpeta} h={h} /> : ""),
            },
          ]}
          filas={filas}
        />
        {!filas.length && <p className="estres-nota">Ninguna hipótesis llegó hasta aquí.</p>}
      </Panel>
      {d.coherentes.length > 0 && (
        <Panel titulo="El mismo patrón en varios activos">
          <Tabla
            columnas={[
              {
                clave: "p",
                titulo: "Patrón",
                celda: (g: DatosCampana["coherentes"][number]) =>
                  `${g.tf} · ${patronConHorizonte(g)}`,
              },
              { clave: "l", titulo: "Lado", celda: (g) => lado(g) },
              { clave: "a", titulo: "Activos", celda: (g) => g.activos.join(", ") },
            ]}
            filas={d.coherentes}
          />
          <p className="estres-nota">
            Como información: esos activos se mueven juntos, así que coincidir no suma significación.
          </p>
        </Panel>
      )}
    </>
  );
}
