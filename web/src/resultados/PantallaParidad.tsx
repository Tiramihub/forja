import { Aviso, Panel, Tabla } from "../diseno";
import { tiene, useFichero, type Carpeta } from "./datos";
import { numero } from "./estres";
import { criteriosParidad, fechaNs, UMBRALES, type DatosParidad } from "./paridad";
import "./estres.css";

const MAX_DIVERGENCIAS = 50;

/** Pantalla de paridad: el motor frente al Strategy Tester de MT5 (§11 y ADR-0030). */
export function PantallaParidad({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "paridad.json");
  const datos = useFichero<DatosParidad>(carpeta.carpeta, "paridad.json", hay);
  if (!hay) return <Aviso nivel="error">Este resultado no tiene paridad.json.</Aviso>;
  if (datos.isError) {
    return (
      <Aviso nivel="error">
        {datos.error instanceof Error ? datos.error.message : String(datos.error)}
      </Aviso>
    );
  }
  const d = datos.data;
  if (!d) return <p>Cargando la paridad…</p>;
  const r = d.resultado;
  const criterios = criteriosParidad(r);
  const divergencias = [
    ...r.solo_motor.map((ns) => ({ ns, donde: "Solo en el motor" })),
    ...r.solo_mt5.map((ns) => ({ ns, donde: "Solo en MT5" })),
  ].sort((a, b) => a.ns - b.ns);
  return (
    <>
      <Aviso
        nivel={r.pasa ? "info" : "error"}
        titulo={r.pasa ? "Paridad conseguida" : "No hay paridad"}
      >
        {r.pasa
          ? "El motor y el Strategy Tester coinciden dentro de los criterios. Es lo que permite fiarse de lo que mide el motor sobre este EA, no una promesa de rentabilidad."
          : `El EA y el motor no hacen lo mismo: no se da por bueno. ${r.primera_divergencia ?? ""}`}
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Panel titulo="Criterios">
        <ul className="estres-criterios">
          {criterios.map((c) => (
            <li key={c.clave}>
              <span className={`estado ${c.pasa ? "ok" : "falla"}`}>
                {c.pasa ? "Pasa" : "Falla"}
              </span>
              <span>
                {c.nombre}
                <small>{c.detalle}</small>
              </span>
            </li>
          ))}
        </ul>
      </Panel>
      <Panel titulo="Motor frente a MetaTrader 5">
        <Tabla
          columnas={[
            { clave: "m", titulo: "Medida", celda: (f) => f.nombre },
            { clave: "motor", titulo: "Motor", numerica: true, celda: (f) => f.motor },
            { clave: "mt5", titulo: "MT5", numerica: true, celda: (f) => f.mt5 },
          ]}
          filas={[
            { nombre: "Posiciones", motor: String(r.n_motor), mt5: String(r.n_mt5) },
            {
              nombre: "Coincidentes",
              motor: `${r.coincidentes} (${numero(r.pct_coincidencia, 1)} %, mínimo ${UMBRALES.coincidencia} %)`,
              mt5: "",
            },
            { nombre: "Beneficio neto", motor: numero(r.neto_motor), mt5: numero(r.neto_mt5) },
            {
              nombre: "Diferencia del neto",
              motor: r.dif_neto_pct === null ? "—" : `${numero(r.dif_neto_pct)} % del neto`,
              mt5:
                r.dif_movido_pct === null
                  ? "—"
                  : `${numero(r.dif_movido_pct)} % del dinero movido (${numero(r.dinero_movido)})`,
            },
          ]}
        />
      </Panel>
      <Panel titulo="Prueba">
        <dl className="estres-ficha">
          <div>
            <dt>Estrategia</dt>
            <dd className="cifras">{d.estrategia}</dd>
          </div>
          <div>
            <dt>Símbolo</dt>
            <dd>{d.simbolo}</dd>
          </div>
          <div>
            <dt>Periodo</dt>
            <dd className="cifras">
              {d.desde} a {d.hasta}
            </dd>
          </div>
          <div>
            <dt>Modelo de ticks</dt>
            <dd>{d.modelo}</dd>
          </div>
          <div>
            <dt>Datos del bróker</dt>
            <dd className="cifras">{d.dataset_id}</dd>
          </div>
        </dl>
        <p className="estres-nota">
          Los dos lados usan los mismos datos del bróker, sin slippage (el tester no lo pone). La
          paridad se registra, pero no suma a la N.
        </p>
      </Panel>
      {divergencias.length > 0 && (
        <Panel titulo="Posiciones sin pareja">
          <Tabla
            columnas={[
              { clave: "t", titulo: "Entrada (UTC)", celda: (f) => fechaNs(f.ns) },
              { clave: "d", titulo: "Dónde", celda: (f) => f.donde },
            ]}
            filas={divergencias.slice(0, MAX_DIVERGENCIAS)}
          />
          {divergencias.length > MAX_DIVERGENCIAS && (
            <p className="estres-nota">
              Se muestran las primeras {MAX_DIVERGENCIAS} de {divergencias.length}.
            </p>
          )}
        </Panel>
      )}
    </>
  );
}
