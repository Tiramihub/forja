import { useState } from "react";
import { Aviso, Panel, Tabla, type Columna } from "../diseno";
import { tiene, useFichero, type Carpeta } from "./datos";
import {
  NOMBRE_CLASE,
  cifra,
  esAutoPro,
  etiquetaExclusion,
  exclusionesOptimizadas,
  nombreMetodo,
  ordenarMapas,
  porcentaje,
  tituloMapa,
  valoresDeParametros,
  type Candidato,
  type ResultadosOptimizacion,
} from "./OptimizacionDatos";
import { MapaDeCalor, Superficie } from "./OptimizacionMapa";
import "./optimizacion.css";

const COLUMNAS: Columna<{ c: Candidato; n: number }>[] = [
  { clave: "n", titulo: "#", numerica: true, celda: ({ n }) => n },
  {
    clave: "clase",
    titulo: "Zona",
    celda: ({ c }) => (
      <span className={`opt-clase opt-clase-${c.meseta.clase}`}>
        {NOMBRE_CLASE[c.meseta.clase]}
      </span>
    ),
  },
  {
    clave: "p10",
    titulo: "p10 de la vecindad",
    numerica: true,
    celda: ({ c }) => cifra(c.meseta.p10),
  },
  {
    clave: "med",
    titulo: "Mediana",
    numerica: true,
    celda: ({ c }) => cifra(c.meseta.mediana),
  },
  {
    clave: "pct",
    titulo: "Vecinos rentables",
    numerica: true,
    celda: ({ c }) => `${porcentaje(c.meseta.pct_rentables)} de ${c.meseta.vecinos}`,
  },
  { clave: "obj", titulo: "Objetivo", numerica: true, celda: ({ c }) => cifra(c.puntuacion) },
  {
    clave: "valores",
    titulo: "Valores",
    celda: ({ c }) => (
      <span className="opt-valores">
        {valoresDeParametros(c).map((v) => (
          <span key={v.clave} className="opt-valor">
            {v.clave} <b>{v.texto}</b>
          </span>
        ))}
      </span>
    ),
  },
];

function Resumen({ r }: { r: ResultadosOptimizacion }) {
  const datos: [string, string][] = [
    ["Combinaciones evaluadas", `${r.evaluadas} (${r.evaluadas_busqueda} en la búsqueda)`],
    ["Método", nombreMetodo(r.config.metodo)],
    ["Presupuesto", String(r.config.presupuesto)],
    ["Objetivo", r.objetivo.metrica ?? "—"],
    ["Entrenamiento", `${r.tramo.desde.slice(0, 10)} → ${r.tramo.hasta.slice(0, 10)}`],
    ["Holdout desde", `${r.tramo.corte_holdout.slice(0, 10)} (sin usar)`],
  ];
  return (
    <Panel titulo="Resumen">
      <dl className="opt-resumen">
        {datos.map(([t, v]) => (
          <div key={t}>
            <dt>{t}</dt>
            <dd className="cifras">{v}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

function Mapas({ r }: { r: ResultadosOptimizacion }) {
  const [sel, setSel] = useState(0);
  const mapas = ordenarMapas(r.mapas);
  const mapa = mapas[sel];
  if (!mapa) {
    return (
      <Panel titulo="Mapa de calor y superficie">
        <p className="opt-nota">
          Hace falta al menos un par de parámetros numéricos para dibujar el mapa.
        </p>
      </Panel>
    );
  }
  return (
    <Panel
      titulo="Mapa de calor y superficie"
      acciones={
        mapas.length > 1 ? (
          <select
            className="opt-selector"
            aria-label="Par de parámetros"
            value={sel}
            onChange={(e) => setSel(Number(e.target.value))}
          >
            {mapas.map((m, i) => (
              <option key={tituloMapa(m)} value={i}>
                {tituloMapa(m)}
              </option>
            ))}
          </select>
        ) : undefined
      }
    >
      <p className="opt-nota">
        Cada celda es la mejor puntuación con ese par de valores, sobre el resto de parámetros. Las
        celdas vacías no se evaluaron.
      </p>
      <div className="opt-mapas">
        <div>
          <h4 className="opt-subtitulo">Mapa de calor · {tituloMapa(mapa)}</h4>
          <MapaDeCalor mapa={mapa} />
        </div>
        <div>
          <h4 className="opt-subtitulo">Superficie, vista en cortes · {tituloMapa(mapa)}</h4>
          <Superficie mapa={mapa} />
        </div>
      </div>
    </Panel>
  );
}

function Exclusiones({ r }: { r: ResultadosOptimizacion }) {
  const ex = exclusionesOptimizadas(r);
  return (
    <Panel titulo="Exclusiones optimizadas (Auto-Pro)">
      {ex.length === 0 ? (
        <p className="opt-nota">Esta ejecución no pidió exclusiones.</p>
      ) : (
        <>
          <p className="opt-nota">
            Lo que eligió la mejor combinación. Cada exclusión es un parámetro más del espacio y
            suma a las pruebas que corrige el veredicto.
          </p>
          <ul className="opt-exclusiones">
            {ex.map((e) => (
              <li key={e.clave}>
                <span>{etiquetaExclusion(e.clave)}</span> <b>{e.texto}</b>
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}

function Cuerpo({ r }: { r: ResultadosOptimizacion }) {
  const filas = r.top.map((c, i) => ({ c, n: i + 1 }));
  return (
    <>
      <Aviso nivel="info" titulo="Solo se ha visto el entrenamiento">
        La optimización solo vio el tramo de entrenamiento: la prueba y el holdout no se usaron. Lo
        que sale aquí todavía hay que validarlo antes de fiarse de ello. {r.aviso}
      </Aviso>
      {(r.avisos ?? []).map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Resumen r={r} />
      <Panel titulo="Top 5 diverso, por el p10 de su vecindad">
        <Tabla
          columnas={COLUMNAS}
          filas={filas}
          vacio="La optimización no dejó ninguna combinación."
        />
        <p className="opt-nota">
          Una meseta es una zona donde los vecinos (±1 y ±2 pasos y 50 al azar dentro del ±10 %)
          también funcionan. Un pico aislado suele ser sobreajuste: el Top 5 se ordena por lo peor
          de su vecindad, no por lo mejor de un punto.
        </p>
      </Panel>
      {esAutoPro(r) && <Exclusiones r={r} />}
      <Mapas r={r} />
    </>
  );
}

/** Pantalla de optimización y Auto-Pro: lo que dejó `resultados.json`, sin cálculos nuevos. */
export function PantallaOptimizacion({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "resultados.json");
  const datos = useFichero<ResultadosOptimizacion>(carpeta.carpeta, "resultados.json", hay);
  if (!hay) return <Aviso nivel="error">Esta carpeta no trae resultados.json.</Aviso>;
  if (datos.isError) return <Aviso nivel="error">{datos.error.message}</Aviso>;
  if (!datos.data) return <p className="opt-nota">Cargando…</p>;
  return <Cuerpo r={datos.data} />;
}
