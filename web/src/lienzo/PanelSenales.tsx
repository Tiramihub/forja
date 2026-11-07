import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Aviso, type Tema } from "../diseno";
import { api, ErrorApi, type FlujoSenales, type Simbolo, type VistaPrevia } from "./api";
import { GraficoSenales } from "./GraficoSenales";
import { canonicoLogica, type Grafo } from "./modelo";
import { direcciones, textoPct } from "./senales";

export type Pestana = "vista" | "calor";

/** El valor, pero solo cuando lleva `ms` sin cambiar. */
export function useDiferido<T>(valor: T, ms: number): T {
  const [diferido, setDiferido] = useState(valor);
  useEffect(() => {
    const t = setTimeout(() => setDiferido(valor), ms);
    return () => clearTimeout(t);
  }, [valor, ms]);
  return diferido;
}

/** Colores de las órdenes en las velas: tokens del sistema de diseño, por orden de aparición. */
const COLORES = ["--acento", "--azul", "--morado", "--aviso", "--puerto-precio", "--puerto-tamano"];

export function coloresDeOrdenes(grafo: Grafo): Record<string, string> {
  const ordenes = grafo.nodos.filter((n) => n.tipo.startsWith("orden.")).map((n) => n.id);
  return Object.fromEntries(ordenes.map((o, i) => [o, COLORES[i % COLORES.length] ?? "--acento"]));
}

export interface Senales {
  vista: VistaPrevia | undefined;
  flujo: FlujoSenales | undefined;
  cargando: boolean;
  error: string | null;
}

/** Pide la vista previa o el flujo solo con el panel abierto y el grafo válido. Mover un nodo
 * no vuelve a pedir nada: la clave es la lógica del grafo. */
export function useSenales(op: {
  grafo: Grafo;
  valido: boolean;
  simbolo: string | null;
  ventana: number;
  pestana: Pestana | null;
}): Senales {
  const logica = useDiferido(canonicoLogica(op.grafo), 400);
  const grafo = op.grafo;
  const activo = op.valido && op.simbolo !== null;
  const peticion = { grafo, simbolo: op.simbolo ?? "", ventana: op.ventana };
  const vista = useQuery({
    queryKey: ["vista-previa", logica, op.simbolo, op.ventana],
    queryFn: ({ signal }) => api.vistaPrevia(peticion, signal),
    enabled: activo && op.pestana === "vista",
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    retry: false,
  });
  const flujo = useQuery({
    queryKey: ["flujo", logica, op.simbolo],
    queryFn: ({ signal }) => api.flujo(peticion, signal),
    enabled: activo && op.pestana === "calor",
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    retry: false,
  });
  const actual = op.pestana === "calor" ? flujo : vista;
  const e = actual.error;
  return {
    vista: vista.data,
    flujo: flujo.data,
    cargando: actual.isFetching,
    error: e ? (e instanceof ErrorApi ? e.message : String(e)) : null,
  };
}

interface Props {
  grafo: Grafo;
  valido: boolean;
  pestana: Pestana;
  simbolos: Simbolo[] | undefined;
  simbolo: string | null;
  ventana: number;
  senales: Senales;
  tema: Tema;
  onPestana: (p: Pestana) => void;
  onSimbolo: (s: string) => void;
  onVentana: (n: number) => void;
  onCerrar: () => void;
  onElegir: (id: string) => void;
}

function fechaCorte(iso: string): string {
  return iso.slice(0, 16).replace("T", " ");
}

function Diagnostico({ flujo, onElegir }: { flujo: FlujoSenales; onElegir: (id: string) => void }) {
  return (
    <div className="senales-diagnostico">
      <section>
        <h4 className="prop-subtitulo">Señales que llegan a cada orden</h4>
        <ul className="prop-entradas">
          {flujo.ordenes.map((o) => (
            <li key={o.orden} className="prop-entrada">
              <button type="button" className="prop-enlace-error" onClick={() => onElegir(o.orden)}>
                {o.orden}
              </button>
              <span className="cifras">{o.senales.toLocaleString("es-ES")} señales</span>
              <span className="prop-entrada-tipo cifras">{textoPct(o.pct)} de las barras</span>
            </li>
          ))}
        </ul>
      </section>
      <section>
        <h4 className="prop-subtitulo">Qué bloquea cada «y»</h4>
        {!flujo.diagnostico.length && <p className="prop-ayuda">El grafo no tiene nodos «y».</p>}
        <ul className="prop-entradas">
          {flujo.diagnostico.map((d) => (
            <li key={d.nodo} className="senales-y">
              <button type="button" className="prop-enlace-error" onClick={() => onElegir(d.nodo)}>
                {d.nodo}
              </button>{" "}
              lo bloquea sobre todo <b>{d.entradas[d.bloquea] ?? d.bloquea}</b>
              <span className="prop-ayuda">
                {" "}
                (entrada {d.bloquea}). Barras en que cada entrada lo apaga ella sola:{" "}
                {Object.entries(d.apaga_sola)
                  .map(([k, v]) => `${k} ${textoPct(v)}`)
                  .join(" · ")}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

/** Panel inferior del lienzo: la vista previa de señales y el Flow Heatmap con su diagnóstico.
 * Ninguno da resultados ni cuenta en la N (ADR-0036); los dos terminan en el corte (ADR-0037). */
export function PanelSenales(p: Props) {
  const { senales, grafo } = p;
  const corte = (p.pestana === "vista" ? senales.vista : senales.flujo)?.corte_holdout;
  const sinDatos = p.simbolos !== undefined && p.simbolos.length === 0;
  return (
    <section className="senales" aria-label="Señales del grafo">
      <header className="senales-cabecera">
        <div role="tablist" className="senales-pestanas">
          {(
            [
              ["vista", "Vista previa"],
              ["calor", "Flow Heatmap"],
            ] as const
          ).map(([id, texto]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={p.pestana === id}
              className={`senales-pestana${p.pestana === id ? " senales-pestana-activa" : ""}`}
              onClick={() => p.onPestana(id)}
            >
              {texto}
            </button>
          ))}
        </div>
        <label className="senales-control">
          Símbolo
          <select
            className="prop-campo"
            aria-label="Símbolo de la vista previa"
            value={p.simbolo ?? ""}
            onChange={(e) => p.onSimbolo(e.target.value)}
          >
            {p.simbolo === null && <option value="">—</option>}
            {p.simbolos?.map((s) => (
              <option key={s.simbolo} value={s.simbolo} disabled={!s.ficha}>
                {s.simbolo}
                {s.ficha ? "" : " (sin ficha)"}
              </option>
            ))}
          </select>
        </label>
        {p.pestana === "vista" && (
          <label className="senales-control">
            Barras
            <select
              className="prop-campo"
              aria-label="Barras de la vista previa"
              value={p.ventana}
              onChange={(e) => p.onVentana(Number(e.target.value))}
            >
              {[200, 500, 1000, 2000].map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
        )}
        <span className="senales-corte">
          {senales.cargando
            ? "Calculando…"
            : corte
              ? `Hasta el corte del holdout: ${fechaCorte(corte)} UTC`
              : ""}
        </span>
        <button
          type="button"
          className="herramienta"
          onClick={p.onCerrar}
          aria-label="Cerrar el panel"
        >
          ×
        </button>
      </header>
      <div className="senales-cuerpo">
        {sinDatos ? (
          <p className="prop-ayuda">No hay datos en el almacén: impórtalos con «forja datos».</p>
        ) : !p.valido ? (
          <p className="prop-ayuda">Corrige los errores del grafo para ver sus señales.</p>
        ) : senales.error ? (
          <Aviso nivel="error">{senales.error}</Aviso>
        ) : p.pestana === "vista" ? (
          senales.vista ? (
            <>
              <GraficoSenales
                vista={senales.vista}
                direcciones={direcciones(grafo)}
                colores={coloresDeOrdenes(grafo)}
                tema={p.tema}
              />
              <p className="senales-aviso">
                Solo señales: el punto es la señal al cierre de la barra; la flecha, la entrada en
                la apertura de la siguiente. Sin operaciones ni resultados, así que no cuenta como
                prueba.
              </p>
            </>
          ) : (
            <p className="prop-ayuda">Calculando las señales…</p>
          )
        ) : senales.flujo ? (
          <>
            <Diagnostico flujo={senales.flujo} onElegir={p.onElegir} />
            <p className="senales-aviso">
              Cada cable booleano lleva el % de las {senales.flujo.barras.toLocaleString("es-ES")}{" "}
              barras anteriores al corte en que llega encendido: verde fluye, rojo está bloqueado.
              Cuenta señales, no operaciones.
            </p>
          </>
        ) : (
          <p className="prop-ayuda">Calculando el flujo…</p>
        )}
      </div>
    </section>
  );
}
