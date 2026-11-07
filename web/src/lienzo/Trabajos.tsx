import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Aviso, BarraProgreso } from "../diseno";
import { gestion } from "../gestion/api";
import { costesBacktest } from "../gestion/logica";
import { api, ESTADOS_FINALES, urlResultado, type PedidoTrabajo, type Trabajo } from "./api";

/** Nombre de cada tipo de trabajo, en el orden de los botones. */
export const TIPOS_TRABAJO: Record<string, string> = {
  backtest: "Backtest",
  optimizar: "Optimizar",
  autopro: "Auto-Pro",
  validar: "Validar",
  estres: "Estrés",
  exportar: "Exportar",
};

const ESTADOS: Record<string, string> = {
  en_cola: "En cola",
  corriendo: "Corriendo",
  cancelando: "Cancelando",
  hecho: "Hecho",
  fallido: "Falló",
  cancelado: "Cancelado",
  interrumpido: "Interrumpido",
};

export function versionDe(t: Trabajo): number | null {
  const m = /[\\/]v(\d+)\.json$/.exec(String(t.opciones.estrategia ?? ""));
  return m ? Number(m[1]) : null;
}

export type Lenguaje = "mql5" | "mql4";

/** Las opciones de cada trabajo de un clic. Son las del CLI con sus valores por defecto: la API las
 * pasa por el mismo analizador que `forja <comando>`. El backtest lleva además los costes por
 * defecto de los ajustes (`costes`), explícitos, para que el manifiesto los guarde. */
export function pedido(
  tipo: string,
  estrategia: number,
  version: number,
  op: { simbolo: string; tf: string; rapida: boolean; lenguaje: Lenguaje; compilar: boolean },
  costes: Record<string, unknown> = {},
): PedidoTrabajo {
  const v = { estrategia, numero: version };
  if (tipo === "exportar") {
    return {
      tipo,
      version: v,
      opciones: {
        [op.lenguaje]: true,
        compilar: op.compilar && op.lenguaje === "mql5",
      },
    };
  }
  const opciones: Record<string, unknown> = { data: op.simbolo, tf: op.tf };
  if (tipo === "backtest") Object.assign(opciones, costes);
  if (tipo === "validar" && op.rapida) opciones.rapida = true;
  return { tipo, version: v, opciones };
}

function Fila({ t, onCancelar }: { t: Trabajo; onCancelar: (id: string) => void }) {
  const final = ESTADOS_FINALES.includes(t.estado);
  const r = t.resultado ?? {};
  const reporte = typeof r.reporte === "string" ? r.reporte : null;
  const fichero = typeof r.fichero === "string" ? r.fichero : null;
  const version = versionDe(t);
  return (
    <li className={`trabajo trabajo-${t.estado}`}>
      <div className="trabajo-cabecera">
        <b>{TIPOS_TRABAJO[t.tipo] ?? t.tipo}</b>
        {version !== null && <span className="paleta-marca">v{version}</span>}
        {typeof t.opciones.data === "string" && <span>{t.opciones.data}</span>}
        <span className="trabajo-estado">{ESTADOS[t.estado] ?? t.estado}</span>
      </div>
      {!final && (
        <>
          <BarraProgreso
            valor={t.avance?.fraccion ?? 0}
            etiqueta={
              t.avance
                ? `${t.avance.etapa} ${t.avance.paso}/${t.avance.pasos}`
                : t.estado === "en_cola"
                  ? "En cola"
                  : "Empezando"
            }
          />
          <button type="button" className="prop-enlace" onClick={() => onCancelar(t.id)}>
            Cancelar
          </button>
        </>
      )}
      {t.error && <p className="prop-error">{t.error}</p>}
      {t.estado === "hecho" && (
        <div className="trabajo-enlaces">
          {typeof r.veredicto === "string" && (
            <span>
              Preveredicto: <b>{r.veredicto}</b>
            </span>
          )}
          {typeof r.prueba_id === "number" && <span className="cifras">prueba {r.prueba_id}</span>}
          {r.sin_costes === true && <span className="prop-error">sin costes</span>}
          {typeof r.carpeta === "string" && t.tipo !== "exportar" && (
            <a
              href={`/resultados?ruta=${encodeURIComponent(r.carpeta)}`}
              target="_blank"
              rel="noreferrer"
            >
              Ver resultado
            </a>
          )}
          {reporte && (
            <a href={urlResultado(reporte)} target="_blank" rel="noreferrer">
              Reporte
            </a>
          )}
          {fichero && (
            <a href={urlResultado(fichero)} target="_blank" rel="noreferrer">
              Código
            </a>
          )}
        </div>
      )}
    </li>
  );
}

interface Props {
  estrategia: number;
  version: number | null;
  sinGuardar: boolean;
  simboloPorDefecto: string | null;
  timeframe: string;
}

/** Lanzar con un clic los trabajos de siempre sobre la versión guardada, y seguir su avance.
 * Cada uno es el comando del CLI y suma al registro igual que si se lanzara desde allí. */
export function Trabajos({ estrategia, version, sinGuardar, simboloPorDefecto, timeframe }: Props) {
  const cliente = useQueryClient();
  const simbolos = useQuery({ queryKey: ["simbolos"], queryFn: api.simbolos, staleTime: 60_000 });
  const ajustes = useQuery({ queryKey: ["ajustes"], queryFn: gestion.ajustes, staleTime: 60_000 });
  const lista = useQuery({
    queryKey: ["trabajos", estrategia],
    queryFn: () => api.trabajos(estrategia),
    refetchInterval: (q) =>
      (q.state.data ?? []).some((t) => !ESTADOS_FINALES.includes(t.estado)) ? 1000 : 10_000,
  });
  const conFicha = (simbolos.data ?? []).filter((s) => s.ficha).map((s) => s.simbolo);
  const [elegido, setSimbolo] = useState<string | null>(null);
  const simbolo =
    elegido ??
    (simboloPorDefecto && conFicha.includes(simboloPorDefecto.toUpperCase())
      ? simboloPorDefecto.toUpperCase()
      : (conFicha[0] ?? null));
  const [rapida, setRapida] = useState(true);
  const [lenguaje, setLenguaje] = useState<Lenguaje>("mql5");
  const [compilar, setCompilar] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const lanzar = async (tipo: string) => {
    if (version === null) return;
    setError(null);
    try {
      await api.lanzar(
        pedido(
          tipo,
          estrategia,
          version,
          {
            simbolo: simbolo ?? "",
            tf: timeframe,
            rapida,
            lenguaje,
            compilar,
          },
          costesBacktest(ajustes.data?.ajustes),
        ),
      );
      await cliente.invalidateQueries({ queryKey: ["trabajos", estrategia] });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };
  const cancelar = async (id: string) => {
    await api.cancelar(id);
    await cliente.invalidateQueries({ queryKey: ["trabajos", estrategia] });
  };
  const bloqueo =
    version === null
      ? "Guarda una versión para lanzar trabajos: cada resultado queda ligado a ella."
      : sinGuardar
        ? `Hay cambios sin guardar: los trabajos corren sobre la v${version} guardada.`
        : null;

  return (
    <section className="trabajos" aria-label="Trabajos">
      <h3 className="prop-titulo">Trabajos</h3>
      {bloqueo && <p className="prop-ayuda">{bloqueo}</p>}
      <label className="prop-fila">
        <span>Símbolo</span>
        <select
          className="prop-campo"
          aria-label="Símbolo de los trabajos"
          value={simbolo ?? ""}
          onChange={(e) => setSimbolo(e.target.value)}
        >
          {simbolo === null && <option value="">Sin datos en el almacén</option>}
          {conFicha.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </label>
      <div className="trabajos-botones">
        {Object.entries(TIPOS_TRABAJO)
          .filter(([t]) => t !== "exportar")
          .map(([t, nombre]) => (
            <button
              key={t}
              type="button"
              className="herramienta"
              disabled={version === null || simbolo === null}
              onClick={() => void lanzar(t)}
            >
              {nombre}
            </button>
          ))}
      </div>
      <label className="prop-check">
        <input type="checkbox" checked={rapida} onChange={(e) => setRapida(e.target.checked)} />
        Validación rápida (para probar, no para decidir)
      </label>
      <div className="trabajos-exportar">
        <select
          className="prop-campo"
          aria-label="Lenguaje del EA"
          value={lenguaje}
          onChange={(e) => setLenguaje(e.target.value as Lenguaje)}
        >
          <option value="mql5">MQL5</option>
          <option value="mql4">MQL4</option>
        </select>
        <label className="prop-check" title="Solo MQL5: el MetaEditor de MT4 no está instalado">
          <input
            type="checkbox"
            checked={compilar && lenguaje === "mql5"}
            disabled={lenguaje === "mql4"}
            onChange={(e) => setCompilar(e.target.checked)}
          />
          Compilar
        </label>
        <button
          type="button"
          className="herramienta"
          disabled={version === null}
          onClick={() => void lanzar("exportar")}
        >
          Exportar
        </button>
      </div>
      {error && <Aviso nivel="error">{error}</Aviso>}
      <ol className="trabajos-lista">
        {(lista.data ?? []).map((t) => (
          <Fila key={t.id} t={t} onCancelar={(id) => void cancelar(id)} />
        ))}
        {lista.data?.length === 0 && <li className="paleta-nota">Aún no hay trabajos.</li>}
      </ol>
      <p className="prop-ayuda">
        Cada trabajo es el comando del CLI y cuenta en el registro igual. Ninguno promete
        rentabilidad.
      </p>
    </section>
  );
}
