import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { nivelIndicador } from "../diseno";
import { api } from "./api";
import { canonicoLogica, type Grafo } from "./modelo";
import { useDiferido } from "./PanelSenales";
import { ESTILOS } from "./senales";

function cifra(pct: number): string {
  return `${Number.isInteger(pct) ? pct : pct.toFixed(1).replace(".", ",")} %`;
}

/** La barra superior del lienzo (§6): salud, riesgo por operación, régimen y estilo. Salen del
 * núcleo (`core/graph/salud.py`), no de la web. */
/** Los 7 estados del clasificador (core/regime/clasificador.py). */
export const NOMBRE_REGIMEN: Record<string, string> = {
  tendencia_alcista: "tendencia alcista",
  tendencia_bajista: "tendencia bajista",
  rango_tranquilo: "rango tranquilo",
  rango_volatil: "rango volátil",
  choque: "choque",
  reversivo: "reversivo",
  paseo_aleatorio: "paseo aleatorio",
};

export const PERFILES: Record<string, string> = {
  tendencia: "tendencia",
  reversion: "reversión",
  mixto: "mixto",
  sin_perfil: "sin perfil",
};

export const COMPATIBILIDAD: Record<string, string> = {
  a_favor: "a favor",
  en_contra: "a contrapelo",
  neutra: "neutro",
  sin_lectura: "",
};

export function Indicadores({
  grafo,
  simbolo = null,
  onElegir,
}: {
  grafo: Grafo;
  simbolo?: string | null;
  onElegir: (id: string) => void;
}) {
  const logica = useDiferido(canonicoLogica(grafo), 300);
  const [abierto, setAbierto] = useState(false);
  const q = useQuery({
    queryKey: ["salud", logica, simbolo],
    queryFn: ({ signal }) => api.salud(grafo, signal, simbolo),
    enabled: grafo.nodos.length > 0,
    placeholderData: keepPreviousData,
    retry: false,
  });
  // La huella (perfil, Hurst del activo sin el holdout y compatibilidad): no es un backtest.
  const huella = useQuery({
    queryKey: ["huella", logica, simbolo],
    queryFn: ({ signal }) => api.huella(grafo, simbolo, signal),
    enabled: grafo.nodos.length > 0,
    placeholderData: keepPreviousData,
    retry: false,
  });
  const d = q.data;
  const h = huella.data;
  if (!d || !grafo.nodos.length) return <div className="barra-salud indicadores" />;
  const riesgo = d.riesgo.pct;
  return (
    <div className="barra-salud indicadores" aria-label="Estado del flujo">
      <button
        type="button"
        className="barra-dato indicador"
        aria-expanded={abierto}
        onClick={() => setAbierto((a) => !a)}
        title={`${d.salud.comprobaciones} comprobaciones: G01-G12 y la auditoría fija de §6`}
      >
        SALUD{" "}
        <b className={`cifras nivel-${nivelIndicador("salud", d.salud.pct)}`}>
          {cifra(d.salud.pct)}
        </b>
      </button>
      <span
        className="barra-dato"
        title={
          riesgo === null
            ? "Con lote fijo, el riesgo depende del precio y del stop: no se da"
            : "Capital en riesgo por operación, por el máximo de posiciones a la vez"
        }
      >
        RIESGO{" "}
        <b
          className={`cifras ${riesgo === null ? "" : `nivel-${nivelIndicador("riesgo", riesgo * 20)}`}`}
        >
          {riesgo === null ? "—" : cifra(riesgo)}
        </b>
      </span>
      <span
        className="barra-dato"
        title="Pruebas registradas de la familia de este grafo (principio 9): cada backtest u optimización con la misma estructura suma a la N"
      >
        PRUEBAS <b className="cifras">{d.pruebas ?? "—"}</b>
      </span>
      <span className="barra-dato" title={d.regimen_aviso}>
        RÉGIMEN <b>{d.regimen ? (NOMBRE_REGIMEN[d.regimen] ?? d.regimen) : "—"}</b>
      </span>
      <span className="barra-dato" title="Por el timeframe y la salida por tiempo">
        ESTILO <b>{ESTILOS[d.estilo] ?? d.estilo}</b>
      </span>
      {h && (
        <span
          className="barra-dato"
          title={[h.explicacion, ...h.notas, h.aviso].filter(Boolean).join(" ")}
        >
          HUELLA{" "}
          <b className={h.compatibilidad === "en_contra" ? "nivel-mal" : undefined}>
            {PERFILES[h.perfil] ?? h.perfil}
            {h.hurst !== null && ` · H ${h.hurst.toFixed(2).replace(".", ",")}`}
            {COMPATIBILIDAD[h.compatibilidad] ? ` · ${COMPATIBILIDAD[h.compatibilidad]}` : ""}
          </b>
        </span>
      )}
      {abierto && (
        <div className="indicadores-fallos" role="dialog" aria-label="Comprobaciones que fallan">
          {d.salud.fallos.length === 0 ? (
            <p className="prop-ayuda">Pasa las {d.salud.comprobaciones} comprobaciones.</p>
          ) : (
            <ul className="prop-errores">
              {d.salud.fallos.map((f, i) => (
                <li key={i}>
                  <b>{f.codigo}</b>{" "}
                  {f.nodo && (
                    <button
                      type="button"
                      className="prop-enlace-error"
                      onClick={() => {
                        onElegir(f.nodo ?? "");
                        setAbierto(false);
                      }}
                    >
                      {f.nodo}
                    </button>
                  )}{" "}
                  {f.mensaje}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
