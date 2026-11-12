import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Aviso, BarraProgreso } from "../diseno";
import { gestion } from "../gestion/api";
import { costesBacktest } from "../gestion/logica";
import { leerMarcas } from "../resultados/quantlab";
import { api, ESTADOS_FINALES, urlResultado, type PedidoTrabajo, type Trabajo } from "./api";
import type { Grafo } from "./modelo";

/** Nombre de cada tipo de trabajo, en el orden de los botones. */
export const TIPOS_TRABAJO: Record<string, string> = {
  backtest: "Backtest",
  optimizar: "Optimizar",
  autopro: "Auto-Pro",
  validar: "Validar",
  estres: "Estrés",
  exportar: "Exportar",
  paridad: "Paridad",
  quantlab: "Quant Lab",
  inversa: "Ingeniería inversa",
  propfirm: "Prop firm",
  portafolio: "Portafolio",
  vigilar: "Watchdog",
  genoma: "GenomeLab",
  multiregimen: "Multi-régimen",
  binaria: "Binaria (1 barra, 80 %)",
};

/** Los que tienen su propio bloque en el panel: no salen en la fila de botones. */
const CON_BLOQUE = ["exportar", "paridad", "quantlab", "inversa"];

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

/** El periodo de paridad por defecto: los seis meses que terminan el día antes del corte del
 * holdout del activo (ADR-0037: su pantalla enseña beneficio). Sin corte aún, los seis meses
 * cerrados antes del mes en curso; la API comprueba igualmente que no entre en el holdout. */
export function periodoParidad(
  hoy: Date = new Date(),
  corte: string | null = null,
): { desde: string; hasta: string } {
  const iso = (d: Date) => d.toISOString().slice(0, 10);
  if (!corte) {
    const fin = new Date(Date.UTC(hoy.getUTCFullYear(), hoy.getUTCMonth(), 0));
    const ini = new Date(Date.UTC(fin.getUTCFullYear(), fin.getUTCMonth() - 5, 1));
    return { desde: iso(ini), hasta: iso(fin) };
  }
  const fin = new Date(Date.parse(`${corte.slice(0, 10)}T00:00:00Z`) - 86_400_000);
  const ini = new Date(Date.UTC(fin.getUTCFullYear(), fin.getUTCMonth() - 6, fin.getUTCDate() + 1));
  return { desde: iso(ini), hasta: iso(fin) };
}

/** Las opciones de cada trabajo de un clic. Son las del CLI con sus valores por defecto: la API las
 * pasa por el mismo analizador que `forja <comando>`. El backtest lleva además los costes por
 * defecto de los ajustes (`costes`), explícitos, para que el manifiesto los guarde. */
export function pedido(
  tipo: string,
  estrategia: number,
  version: number,
  op: {
    simbolo: string;
    tf: string;
    rapida: boolean;
    lenguaje: Lenguaje;
    compilar: boolean;
    desde?: string;
    hasta?: string;
    puerto?: string;
    direccion?: "largo" | "corto";
    marcas?: string[];
  },
  costes: Record<string, unknown> = {},
): PedidoTrabajo {
  const v = { estrategia, numero: version };
  if (tipo === "quantlab") {
    return {
      tipo,
      version: v,
      opciones: { data: op.simbolo, tf: op.tf, puerto: [op.puerto], direccion: op.direccion },
    };
  }
  if (tipo === "inversa") {
    return {
      tipo,
      version: v,
      opciones: { data: op.simbolo, tf: op.tf, puerto: op.puerto, marca: op.marcas ?? [] },
    };
  }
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
  if (tipo === "paridad") {
    // Con los datos del bróker que exporta el terminal, no con los del almacén (§11).
    return { tipo, version: v, opciones: { data: op.simbolo, desde: op.desde, hasta: op.hasta } };
  }
  if (tipo === "genoma") {
    // GenomeLab muta el grafo en su timeframe: no lleva --tf (plan de la fase 7, §1).
    return { tipo, version: v, opciones: { data: op.simbolo } };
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
              {t.tipo === "quantlab" ? "Veredicto" : "Preveredicto"}: <b>{r.veredicto}</b>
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
  /** El grafo del lienzo, para elegir el puerto de señal del Quant Lab. */
  grafo?: Grafo;
}

/** Lanzar con un clic los trabajos de siempre sobre la versión guardada, y seguir su avance.
 * Cada uno es el comando del CLI y suma al registro igual que si se lanzara desde allí. */
export function Trabajos({
  estrategia,
  version,
  sinGuardar,
  simboloPorDefecto,
  timeframe,
  grafo,
}: Props) {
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
  // El corte del holdout del símbolo: lo fija el primer trabajo, así que se vuelve a mirar
  // mientras no lo haya.
  const catalogo = useQuery({
    queryKey: ["datos", "catalogo"],
    queryFn: gestion.catalogo,
    refetchInterval: (q) =>
      q.state.data?.find((s) => s.simbolo === simbolo)?.corte ? false : 5000,
  });
  const corte = catalogo.data?.find((s) => s.simbolo === simbolo)?.corte ?? null;
  const [periodoElegido, setPeriodo] = useState<{ desde: string; hasta: string } | null>(null);
  const periodo = periodoElegido ?? periodoParidad(new Date(), corte);
  const [error, setError] = useState<string | null>(null);
  const puertos = useQuery({
    queryKey: ["quantlab", "puertos", grafo],
    queryFn: () => api.puertosSenal(grafo as Grafo),
    enabled: !!grafo,
    staleTime: 60_000,
  });
  const [puertoElegido, setPuerto] = useState<string | null>(null);
  const puerto = puertoElegido ?? puertos.data?.puertos[0] ?? null;
  const [direccion, setDireccion] = useState<"largo" | "corto">("largo");
  const [marcas, setMarcas] = useState("");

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
            desde: periodo.desde,
            hasta: periodo.hasta,
            puerto: puerto ?? undefined,
            direccion,
            marcas: leerMarcas(marcas),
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
          .filter(([t]) => !CON_BLOQUE.includes(t))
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
      <div className="trabajos-exportar">
        <input
          className="prop-campo"
          type="date"
          aria-label="Paridad desde"
          value={periodo.desde}
          onChange={(e) => setPeriodo({ ...periodo, desde: e.target.value })}
        />
        <input
          className="prop-campo"
          type="date"
          aria-label="Paridad hasta"
          value={periodo.hasta}
          onChange={(e) => setPeriodo({ ...periodo, hasta: e.target.value })}
        />
        <button
          type="button"
          className="herramienta"
          disabled={version === null || simbolo === null || !periodo.desde || !periodo.hasta}
          title="Pasa el EA por el Strategy Tester de MT5 y lo compara con el motor (necesita el terminal de este PC)"
          onClick={() => void lanzar("paridad")}
        >
          Paridad
        </button>
      </div>
      <div className="trabajos-quantlab">
        <h4 className="prop-titulo">Quant Lab</h4>
        <label className="prop-fila">
          <span>Señal</span>
          <select
            className="prop-campo"
            aria-label="Puerto de señal del Quant Lab"
            value={puerto ?? ""}
            onChange={(e) => setPuerto(e.target.value)}
          >
            {!puertos.data?.puertos.length && <option value="">Sin señales en el grafo</option>}
            {puertos.data?.puertos.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        <div className="trabajos-exportar">
          <select
            className="prop-campo"
            aria-label="Dirección del Quant Lab"
            value={direccion}
            onChange={(e) => setDireccion(e.target.value as "largo" | "corto")}
          >
            <option value="largo">Largo</option>
            <option value="corto">Corto</option>
          </select>
          <button
            type="button"
            className="herramienta"
            disabled={version === null || simbolo === null || puerto === null}
            title="Qué pasa tras la señal, frente a la tasa base del activo (cuenta en la N)"
            onClick={() => void lanzar("quantlab")}
          >
            Estudiar
          </button>
        </div>
        <textarea
          className="prop-campo"
          aria-label="Marcas de la ingeniería inversa"
          placeholder="Ingeniería inversa: horas de apertura de las barras donde quieres señales (ISO, una por línea)"
          rows={3}
          value={marcas}
          onChange={(e) => setMarcas(e.target.value)}
        />
        <button
          type="button"
          className="herramienta"
          disabled={
            version === null || simbolo === null || puerto === null || !leerMarcas(marcas).length
          }
          title="Busca los parámetros que dan señales en esas barras; cada combinación cuenta en la N"
          onClick={() => void lanzar("inversa")}
        >
          Buscar parámetros
        </button>
      </div>
      {corte && (
        <p className="prop-ayuda">
          La paridad termina antes del holdout de {simbolo} (desde {corte.slice(0, 10)}): su
          pantalla enseña beneficio.
        </p>
      )}
      {error && <Aviso nivel="error">{error}</Aviso>}
      <ol className="trabajos-lista">
        {(lista.data ?? []).map((t) => (
          <Fila key={t.id} t={t} onCancelar={(id) => void cancelar(id)} />
        ))}
        {lista.data?.length === 0 && <li className="paleta-nota">Aún no hay trabajos.</li>}
      </ol>
      <p className="prop-ayuda">
        Cada trabajo es el comando del CLI y cuenta en el registro igual.
      </p>
    </section>
  );
}
