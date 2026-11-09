import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnilloMetrica, Aviso, Panel, Pestanas, Tabla } from "../diseno";
import { BacktestGrafico, ejeBase, tooltipBase, type PaletaGrafico } from "./BacktestGrafico";
import { tiene, useFichero, versionDeRuta, type Carpeta } from "./datos";
import {
  DIAS,
  filasRadar,
  leerMarcas,
  NOMBRE_VEREDICTO,
  nivelVeredicto,
  pct,
  principal,
  serieHoras,
  valorP,
  type DatosEstudio,
  type DatosInversa,
  type Estudio,
  type Tramo,
} from "./quantlab";
import "./estres.css";

function Cargando({ hay, nombre, error }: { hay: boolean; nombre: string; error: unknown }) {
  if (!hay) return <Aviso nivel="error">Este resultado no tiene {nombre}.</Aviso>;
  if (error) return <Aviso nivel="error">{error instanceof Error ? error.message : String(error)}</Aviso>;
  return <p>Cargando…</p>;
}

// --- pestañas ------------------------------------------------------------------------------

function Contexto({ d }: { d: DatosEstudio }) {
  const c = d.estudio.contexto;
  const horas = serieHoras(c.por_hora);
  const opcion = useMemo(
    () => (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 40, right: 12, top: 16, bottom: 28 },
      tooltip: { trigger: "axis", ...tooltipBase(p) },
      xAxis: { type: "category", data: horas.map((_, h) => `${h}h`), ...ejeBase(p) },
      yAxis: { type: "value", name: "señales", ...ejeBase(p) },
      series: [{ type: "bar", data: horas, itemStyle: { color: p.azul } }],
    }),
    [horas],
  );
  return (
    <>
      <Panel titulo="La señal">
        <dl className="estres-ficha">
          <div>
            <dt>Puertos</dt>
            <dd className="cifras">{d.puertos.join(" · ")}</dd>
          </div>
          {d.modo && (
            <div>
              <dt>Fusión</dt>
              <dd>{d.modo}</dd>
            </div>
          )}
          <div>
            <dt>Dirección</dt>
            <dd>{d.direccion}</dd>
          </div>
          <div>
            <dt>Señales</dt>
            <dd className="cifras">
              {c.senales} de {c.barras} barras ({c.frecuencia_pct.toFixed(2).replace(".", ",")} %)
            </dd>
          </div>
          <div>
            <dt>Datos</dt>
            <dd className="cifras">
              {d.simbolo} {d.timeframe}, hasta el corte del holdout ({d.corte.slice(0, 10)})
            </dd>
          </div>
        </dl>
        {d.diversidad && (
          <p className="estres-nota">
            Nota de diversidad: las {d.diversidad.n_senales} señales equivalen a{" "}
            {d.diversidad.n_efectivo.toFixed(2).replace(".", ",")} independientes.
          </p>
        )}
      </Panel>
      <Panel titulo="Señales por hora del bróker">
        <BacktestGrafico opcion={opcion} etiqueta="Señales por hora del bróker" alto={200} />
      </Panel>
      <Panel titulo="Señales por día de la semana">
        <Tabla
          columnas={[
            { clave: "d", titulo: "Día", celda: (f) => f.dia },
            { clave: "n", titulo: "Señales", numerica: true, celda: (f) => String(f.n) },
          ]}
          filas={Object.entries(d.estudio.contexto.por_dia_semana).map(([k, n]) => ({
            dia: DIAS[Number(k)] ?? k,
            n,
          }))}
        />
      </Panel>
    </>
  );
}

function Senales({ e }: { e: Estudio }) {
  return (
    <Panel titulo="Retorno tras la señal">
      <Tabla
        columnas={[
          { clave: "h", titulo: "Barras", numerica: true, celda: (h) => String(h.barras) },
          { clave: "n", titulo: "Señales", numerica: true, celda: (h) => String(h.senal.n) },
          { clave: "m", titulo: "Media", numerica: true, celda: (h) => pct(h.senal.media, 3, true) },
          { clave: "md", titulo: "Mediana", numerica: true, celda: (h) => pct(h.senal.mediana, 3, true) },
          { clave: "a", titulo: "Acierto", numerica: true, celda: (h) => pct(h.senal.acierto, 1) },
          { clave: "r", titulo: "P25 a P75", numerica: true,
            celda: (h) => `${pct(h.senal.p25, 3, true)} a ${pct(h.senal.p75, 3, true)}` },
        ]}
        filas={e.horizontes}
      />
      <p className="estres-nota">
        Entra en la apertura de la barra siguiente a la señal y sale al cierre de la barra h, como
        el motor. El acierto solo no dice nada: compáralo con la tasa base en el Radar.
      </p>
    </Panel>
  );
}

function Radar({ e }: { e: Estudio }) {
  return (
    <>
      <Panel titulo="Frente a la tasa base">
        <Tabla
          columnas={[
            { clave: "h", titulo: "Barras", numerica: true,
              celda: (f) => (f.principal ? `${f.barras} (veredicto)` : String(f.barras)) },
            { clave: "a", titulo: "Acierto", numerica: true, celda: (f) => pct(f.acierto, 1) },
            { clave: "b", titulo: "Tasa base", numerica: true, celda: (f) => pct(f.base, 1) },
            { clave: "d", titulo: "Diferencia", numerica: true, celda: (f) => pct(f.diferencia, 1, true) },
            { clave: "v", titulo: "Ventaja media", numerica: true, celda: (f) => pct(f.ventaja, 3, true) },
            { clave: "p", titulo: "p (azar)", numerica: true, celda: (f) => valorP(f.p) },
          ]}
          filas={filasRadar(e)}
        />
        <p className="estres-nota">
          La tasa base es el retorno de todas las barras del activo a la misma hora del bróker, con
          el peso de las horas de la señal. El valor p sale de señales al azar con las mismas
          barras por hora. Corregido por {e.n_variantes} variante(s) de la familia y por los
          horizontes: {valorP(e.p_corregido)}.
        </p>
      </Panel>
      <Panel titulo="Dentro y fuera de muestra">
        <TablaTramos filas={e.is_oos} conP nombres={{ is: "Dentro (70 %)", oos: "Fuera (30 %)" }} />
      </Panel>
      <Panel titulo="Por año">
        <TablaTramos filas={e.por_anio} />
        <p className="estres-nota">
          Estable en el {pct(e.estabilidad, 0)} de los años con al menos 5 señales (mínimo 70 %).
        </p>
      </Panel>
      {e.por_regimen.length > 0 && (
        <Panel titulo="Por régimen">
          <TablaTramos filas={e.por_regimen} />
        </Panel>
      )}
    </>
  );
}

function TablaTramos({ filas, conP, nombres }: {
  filas: Tramo[];
  conP?: boolean;
  nombres?: Record<string, string>;
}) {
  return (
    <Tabla
      columnas={[
        { clave: "n0", titulo: "Tramo", celda: (t) => nombres?.[t.nombre] ?? t.nombre.replace("_", " ") },
        { clave: "n", titulo: "Señales", numerica: true, celda: (t) => String(t.n) },
        { clave: "m", titulo: "Media", numerica: true, celda: (t) => pct(t.media, 3, true) },
        { clave: "b", titulo: "Tasa base", numerica: true, celda: (t) => pct(t.base_media, 3, true) },
        { clave: "v", titulo: "Ventaja", numerica: true, celda: (t) => pct(t.ventaja, 3, true) },
        ...(conP ? [{ clave: "p", titulo: "p (azar)", numerica: true, celda: (t: Tramo) => valorP(t.p) }] : []),
      ]}
      filas={filas}
    />
  );
}

function Proyeccion({ e }: { e: Estudio }) {
  const pr = e.proyeccion;
  const opcion = useMemo(
    () => (p: PaletaGrafico) => {
      const en = (xs: (number | null)[]) => xs.map((x) => (x === null ? null : 100 * x));
      return {
        animation: false,
        grid: { left: 56, right: 12, top: 24, bottom: 32 },
        tooltip: {
          trigger: "axis",
          valueFormatter: (v: unknown) => (typeof v === "number" ? `${v.toFixed(3)} %` : "—"),
          ...tooltipBase(p),
        },
        legend: { show: false },
        xAxis: { type: "category", name: "barras", data: pr.barras, ...ejeBase(p) },
        yAxis: { type: "value", name: "%", ...ejeBase(p) },
        series: [
          { name: "Señal (media)", type: "line", data: en(pr.senal_media), lineStyle: { color: p.acento }, itemStyle: { color: p.acento }, showSymbol: false },
          { name: "P25", type: "line", data: en(pr.senal_p25), lineStyle: { color: p.suave, type: "dashed" }, itemStyle: { color: p.suave }, showSymbol: false },
          { name: "P75", type: "line", data: en(pr.senal_p75), lineStyle: { color: p.suave, type: "dashed" }, itemStyle: { color: p.suave }, showSymbol: false },
          { name: "Tasa base", type: "line", data: en(pr.base_media), lineStyle: { color: p.azul }, itemStyle: { color: p.azul }, showSymbol: false },
        ],
      };
    },
    [pr],
  );
  return (
    <Panel titulo="Trayectoria media tras la señal">
      <BacktestGrafico opcion={opcion} etiqueta="Retorno medio tras la señal y tasa base" alto={300} />
      <p className="estres-nota">
        Naranja: la media de la señal; discontinuas: sus percentiles 25 y 75; azul: la tasa base a
        la misma hora. Es lo que pasó de media, no una previsión.
      </p>
    </Panel>
  );
}

function EdgeScore({ d, carpeta }: { d: DatosEstudio; carpeta: Carpeta }) {
  const e = d.estudio;
  const h = principal(e);
  const navegar = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const origen = versionDeRuta(d.estrategia_ruta);
  const recrear = async () => {
    setError(null);
    setOcupado(true);
    try {
      const r = await fetch("/api/quantlab/recrear", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          grafo: d.grafo,
          puerto: d.puertos[0],
          direccion: d.direccion,
          salidas: e.salidas,
          estrategia_origen: origen?.estrategia ?? null,
        }),
      });
      const cuerpo = (await r.json()) as { detail?: unknown; estrategia?: { id: number } };
      if (!r.ok) throw new Error(typeof cuerpo.detail === "string" ? cuerpo.detail : `la API respondió ${r.status}`);
      if (cuerpo.estrategia) navegar(`/lienzo/${cuerpo.estrategia.id}`);
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    } finally {
      setOcupado(false);
    }
  };
  return (
    <>
      <Panel titulo="Edge Score">
        <div className="estres-anillos">
          <AnilloMetrica valor={e.edge_score / 100} etiqueta="Edge Score" texto={String(e.edge_score)} />
          <AnilloMetrica valor={e.estabilidad} etiqueta="Estabilidad por años" />
          <AnilloMetrica valor={1 - e.p_corregido} etiqueta="1 − p corregido" />
        </div>
        <p className="estres-nota">
          100 × (1 − p corregido) × estabilidad × cuánto cubre la ventaja el coste de ida y vuelta (
          {pct(e.coste, 3)}; lleno a partir del doble). Horizonte del veredicto: {h?.barras} barras.
        </p>
        <ul className="estres-criterios">
          {e.explicacion.map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      </Panel>
      <Panel titulo="Stop y objetivo propuestos">
        {e.salidas ? (
          <dl className="estres-ficha">
            <div>
              <dt>Stop</dt>
              <dd className="cifras">{e.salidas.stop_atr} ATR (lo que aguanta el 75 % de las ganadoras)</dd>
            </div>
            <div>
              <dt>Objetivo</dt>
              <dd className="cifras">{e.salidas.objetivo_atr} ATR (lo que alcanza la mitad de las ganadoras)</dd>
            </div>
            <div>
              <dt>MAE mediano de las perdedoras</dt>
              <dd className="cifras">{e.salidas.mae_perdedoras_p50.toFixed(2)} ATR</dd>
            </div>
          </dl>
        ) : (
          <p className="estres-nota">No hay señales suficientes para proponer salidas.</p>
        )}
      </Panel>
      <Panel titulo="Recrear como EA">
        <p className="estres-nota">
          La señal pasa a ser la entrada de una orden a mercado, con un lote fijo de 0,01 y el stop y
          el objetivo propuestos. Se guarda como una estrategia nueva del proyecto; complétala en el
          lienzo y valídala antes de nada.
        </p>
        <button type="button" className="herramienta" disabled={ocupado || !origen} onClick={() => void recrear()}
          title={origen ? undefined : "Solo con estudios lanzados sobre una versión guardada"}>
          Recrear como EA
        </button>
        {error && <Aviso nivel="error">{error}</Aviso>}
      </Panel>
      <p className="estres-nota">Carpeta: {carpeta.carpeta}</p>
    </>
  );
}

/** Pantalla del Quant Lab: las cinco pestañas de StratOS (ADR-0019) sobre `estudio.json`. */
export function PantallaQuantLab({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "estudio.json");
  const datos = useFichero<DatosEstudio>(carpeta.carpeta, "estudio.json", hay);
  const d = datos.data;
  if (!d) return <Cargando hay={hay} nombre="estudio.json" error={datos.error} />;
  const e = d.estudio;
  return (
    <>
      <Aviso nivel={nivelVeredicto(e.veredicto)} titulo={`Veredicto: ${NOMBRE_VEREDICTO[e.veredicto]}`}>
        {e.explicacion[0]} {d.aviso}
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Pestanas
        pestanas={[
          { id: "contexto", titulo: "Contexto", contenido: <Contexto d={d} /> },
          { id: "senales", titulo: "Señales", contenido: <Senales e={e} /> },
          { id: "radar", titulo: "Radar", contenido: <Radar e={e} /> },
          { id: "proyeccion", titulo: "Proyección", contenido: <Proyeccion e={e} /> },
          { id: "edge", titulo: "Edge Score", contenido: <EdgeScore d={d} carpeta={carpeta} /> },
        ]}
      />
    </>
  );
}

/** Pantalla de la ingeniería inversa: las combinaciones más cercanas a las marcas. */
export function PantallaInversa({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "inversa.json");
  const datos = useFichero<DatosInversa>(carpeta.carpeta, "inversa.json", hay);
  const d = datos.data;
  if (!d) return <Cargando hay={hay} nombre="inversa.json" error={datos.error} />;
  return (
    <>
      <Aviso nivel="advertencia" titulo="Ingeniería inversa">
        {d.aviso} Se probaron {d.probadas} combinaciones; la familia del indicador suma ya{" "}
        {d.pruebas_en_familia} pruebas.
      </Aviso>
      <Panel titulo={`Las más cercanas a las ${leerMarcas(d.marcas.join(" ")).length} marcas`}>
        <Tabla
          columnas={[
            { clave: "p", titulo: "Parámetros", celda: (c) => Object.entries(c.params).map(([k, v]) => `${k} = ${v}`).join(", ") },
            { clave: "f", titulo: "F1", numerica: true, celda: (c) => c.f1.toFixed(2) },
            { clave: "pr", titulo: "Precisión", numerica: true, celda: (c) => c.precision.toFixed(2) },
            { clave: "ex", titulo: "Exhaustividad", numerica: true, celda: (c) => c.exhaustividad.toFixed(2) },
            { clave: "s", titulo: "Señales", numerica: true, celda: (c) => String(c.senales) },
          ]}
          filas={d.mejores}
        />
        <p className="estres-nota">
          Precisión: las señales con una marca a menos de {d.tolerancia} barras. Exhaustividad: las
          marcas con una señal cerca. Unos parámetros que dibujan bien unas señales elegidas a mano
          no tienen por qué tener ventaja: estúdialos en el Quant Lab.
        </p>
      </Panel>
    </>
  );
}
