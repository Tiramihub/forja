import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Aviso, Panel, Tabla } from "../diseno";
import { lado } from "./campana";
import { tiene, useFichero, type Carpeta } from "./datos";
import { pct, valorP } from "./quantlab";
import "./estres.css";

/** Lo que lee la pantalla de una campaña binaria (`binarias.json`, plan de la fase 10). */
interface MedidaBinaria {
  n: number;
  aciertos: number;
  acierto: number | null;
  base: number | null;
  exigido: number;
  p: number;
  rendimiento: number | null;
  q: number;
}

interface HipotesisBinaria {
  id: string;
  simbolo: string;
  tf: string;
  seccion: string;
  patron: string;
  vencimiento: number;
  direccion: number;
  descubrimiento: MedidaBinaria;
  confirmacion: MedidaBinaria;
  confirmada: boolean;
  estrategia?: string;
}

interface DatosBinarias {
  huella: string;
  activos: string[];
  tfs: string[];
  vencimientos: number[];
  pago: number;
  equilibrio: number;
  embudo: Record<string, number>;
  hipotesis: HipotesisBinaria[];
  avisos: string[];
}

export const ETAPAS_BINARIAS: [string, string][] = [
  ["mirados", "Contratos mirados (patrón × vencimiento × dirección)"],
  ["hipotesis", "Hipótesis: por encima de lo exigido, tras Benjamini-Hochberg y estables"],
  ["parejas", "Parejas de hipótesis medidas"],
  ["hipotesis_parejas", "Parejas que son hipótesis"],
  ["confirmadas", "Confirmadas en el tramo siguiente"],
  ["rentables", "Confirmadas con rendimiento esperado positivo"],
];

/** Un acierto en %, con un decimal. */
export function acierto(x: number | null | undefined): string {
  return pct(x, 1);
}

function Abrir({ carpeta, h }: { carpeta: string; h: HipotesisBinaria }) {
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

/** Pantalla de una campaña binaria: el embudo y cada contrato frente al punto de equilibrio. */
export function PantallaBinarias({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "binarias.json");
  const datos = useFichero<DatosBinarias>(carpeta.carpeta, "binarias.json", hay);
  const [todas, setTodas] = useState(false);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene binarias.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const e = d.embudo;
  const filas = todas ? d.hipotesis : d.hipotesis.filter((h) => h.confirmada);
  return (
    <>
      <Aviso nivel={e.rentables ? "info" : "advertencia"} titulo={`Campaña binaria ${d.huella.slice(0, 16)}`}>
        {d.activos.length} activos en {d.tfs.join(" y ")}, vencimientos de{" "}
        {d.vencimientos.join(", ")} barras, pago del {Math.round(100 * d.pago)} % (equilibrio{" "}
        {acierto(d.equilibrio)}): {e.mirados} contratos mirados, {e.confirmadas} confirmados y{" "}
        {e.rentables} con rendimiento esperado positivo. Medido sobre el precio medio de Dukascopy,
        sin los contratos que entran o vencen en una barra de spread anómalo (desde el contrato 3):
        cada bróker liquida a su precio. Forja no ejecuta contratos.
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
          filas={ETAPAS_BINARIAS}
        />
        <p className="estres-nota">
          Lo exigido es el mayor de el punto de equilibrio y el acierto de entrar en todas las
          barras del mismo lado y vencimiento. Un empate cuenta como pérdida. Cada contrato mirado
          cuenta en el registro de pruebas.
        </p>
      </Panel>
      <Panel titulo={todas ? "Todas las hipótesis" : "Las confirmadas"}>
        <label className="paleta-nota">
          <input type="checkbox" checked={todas} onChange={(x) => setTodas(x.target.checked)} /> Ver
          también las que no se confirmaron
        </label>
        <Tabla
          columnas={[
            { clave: "a", titulo: "Activo", celda: (h: HipotesisBinaria) => `${h.simbolo} ${h.tf}` },
            { clave: "p", titulo: "Patrón", celda: (h) => h.patron },
            { clave: "l", titulo: "Lado", celda: (h) => lado(h) },
            { clave: "v", titulo: "Vence", numerica: true, celda: (h) => `${h.vencimiento}` },
            {
              clave: "ad",
              titulo: "Acierto (desc.)",
              numerica: true,
              celda: (h) => acierto(h.descubrimiento.acierto),
            },
            {
              clave: "ac",
              titulo: "Acierto (conf.)",
              numerica: true,
              celda: (h) => acierto(h.confirmacion.acierto),
            },
            {
              clave: "x",
              titulo: "Exigido",
              numerica: true,
              celda: (h) => acierto(h.confirmacion.exigido),
            },
            { clave: "q", titulo: "q", numerica: true, celda: (h) => valorP(h.confirmacion.q) },
            {
              clave: "r",
              titulo: "Rendimiento",
              numerica: true,
              celda: (h) => pct(h.confirmacion.rendimiento, 1, true),
            },
            { clave: "n", titulo: "Contratos", numerica: true, celda: (h) => `${h.confirmacion.n}` },
            {
              clave: "o",
              titulo: "",
              celda: (h) => (h.estrategia ? <Abrir carpeta={carpeta.carpeta} h={h} /> : ""),
            },
          ]}
          filas={filas}
        />
        {!filas.length && <p className="estres-nota">Ningún contrato llegó hasta aquí.</p>}
      </Panel>
    </>
  );
}

interface DatosBinaria {
  simbolo: string;
  tf: string;
  vencimiento: number;
  pago: number;
  equilibrio: number;
  direccion: number;
  corte: string;
  medidas: Record<Tramo, MedidaBinaria>;
  /** Fase 11: la medida sin los contratos de barras de spread anómalo, y el pago. */
  cotizacion?: {
    anomalos: number;
    sospechosa: boolean;
    umbral: number;
    dias: number;
    medidas: Record<Tramo, MedidaBinaria>;
  };
  sensibilidad_pago?: {
    equilibrio: number | null;
    minimo: number | null;
    tabla: FilaPago[];
  };
  pruebas_familia: number;
  examen?: { veredicto: string; medida: MedidaBinaria; aperturas: number };
}

type Tramo = "descubrimiento" | "confirmacion" | "todo";

interface FilaPago {
  pago: number;
  equilibrio: number;
  p: number;
  rendimiento: number | null;
}

const TRAMOS: [Tramo, string][] = [
  ["descubrimiento", "Primer 60 %"],
  ["confirmacion", "Último 40 %"],
  ["todo", "Todo (hasta el corte)"],
];

/** Pantalla de una regla propia medida como opción binaria. */
export function PantallaBinaria({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "binaria.json");
  const datos = useFichero<DatosBinaria>(carpeta.carpeta, "binaria.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene binaria.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const todo = d.medidas.todo;
  const supera = todo.p < 0.05;
  return (
    <>
      <Aviso
        nivel={supera ? "info" : "advertencia"}
        titulo={`${d.simbolo} ${d.tf} · ${lado(d)} a ${d.vencimiento} barras`}
      >
        Acierta el {acierto(todo.acierto)} en {todo.n} contratos frente al {acierto(todo.exigido)}{" "}
        exigido (pago del {Math.round(100 * d.pago)} %): rendimiento esperado{" "}
        {pct(todo.rendimiento, 1, true)} por contrato. Datos hasta el corte del holdout (
        {d.corte.slice(0, 10)}); {d.pruebas_familia} pruebas en la familia de la regla.
      </Aviso>
      <Panel titulo="Por tramos">
        <Tabla
          columnas={[
            { clave: "t", titulo: "Tramo", celda: (f: [Tramo, string]) => f[1] },
            { clave: "n", titulo: "Contratos", numerica: true, celda: (f) => `${d.medidas[f[0]].n}` },
            { clave: "a", titulo: "Acierto", numerica: true, celda: (f) => acierto(d.medidas[f[0]].acierto) },
            { clave: "b", titulo: "Base", numerica: true, celda: (f) => acierto(d.medidas[f[0]].base) },
            { clave: "x", titulo: "Exigido", numerica: true, celda: (f) => acierto(d.medidas[f[0]].exigido) },
            { clave: "p", titulo: "p", numerica: true, celda: (f) => valorP(d.medidas[f[0]].p) },
          ]}
          filas={TRAMOS}
        />
        <p className="estres-nota">
          La base es el acierto de entrar en todas las barras del mismo lado y vencimiento: lo
          exigido es el mayor de ella y el punto de equilibrio. Un empate cuenta como pérdida.
        </p>
      </Panel>
      {d.cotizacion && (
        <Panel titulo="La cotización">
          <Aviso nivel={d.cotizacion.sospechosa ? "advertencia" : "info"}>
            {pct(d.cotizacion.anomalos, 1)} de sus contratos entran o vencen en una barra con el
            spread más de {d.cotizacion.umbral} veces lo normal (la mediana de los{" "}
            {d.cotizacion.dias} días anteriores).{" "}
            {d.cotizacion.sospechosa
              ? "Es sospechosa: puede depender de la cotización y no del mercado."
              : "No depende de esas barras."}{" "}
            Sin ellas acierta el {acierto(d.cotizacion.medidas.todo.acierto)} en{" "}
            {d.cotizacion.medidas.todo.n} contratos (p {valorP(d.cotizacion.medidas.todo.p)}).
          </Aviso>
        </Panel>
      )}
      {d.sensibilidad_pago && (
        <Panel titulo="El pago">
          <p>
            Con su acierto, el pago de equilibrio es el {pct(d.sensibilidad_pago.equilibrio, 1)}. El
            mínimo con el que sigue superando la prueba (p &lt; 0,05) es{" "}
            {d.sensibilidad_pago.minimo === null
              ? "ninguno"
              : `el ${pct(d.sensibilidad_pago.minimo, 0)}`}
            : compáralo con lo que paga tu bróker en ese activo y vencimiento.
          </p>
          <Tabla
            columnas={[
              { clave: "g", titulo: "Pago", numerica: true, celda: (f: FilaPago) => pct(f.pago, 0) },
              { clave: "e", titulo: "Equilibrio", numerica: true, celda: (f) => acierto(f.equilibrio) },
              { clave: "p", titulo: "p", numerica: true, celda: (f) => valorP(f.p) },
              {
                clave: "r",
                titulo: "Rendimiento",
                numerica: true,
                celda: (f) => pct(f.rendimiento, 1, true),
              },
            ]}
            filas={d.sensibilidad_pago.tabla}
          />
        </Panel>
      )}
      {d.examen ? (
        <Panel titulo="Examen del holdout">
          <p>
            {d.examen.veredicto === "superado" ? "Superado" : "Rechazado"}: acierta el{" "}
            {acierto(d.examen.medida.acierto)} en {d.examen.medida.n} contratos frente al{" "}
            {acierto(d.examen.medida.exigido)} (apertura {d.examen.aperturas} del holdout de{" "}
            {d.simbolo}).
          </p>
        </Panel>
      ) : (
        <p className="estres-nota">
          El holdout sigue cerrado. Se abre una sola vez por activo con{" "}
          <code>forja binaria --examen {carpeta.carpeta}</code>, y solo si antes del corte ya supera
          lo exigido.
        </p>
      )}
    </>
  );
}
