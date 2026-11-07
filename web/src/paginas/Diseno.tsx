import {
  AnilloMetrica,
  Aviso,
  BarraProgreso,
  BarraSuperior,
  Cable,
  ETIQUETA_TIPO,
  InsigniaVeredicto,
  Logo,
  Panel,
  Pestanas,
  Puerto,
  Tabla,
  TarjetaNodo,
  TarjetaOrden,
  TIPOS_PUERTO,
  VEREDICTOS,
  useTema,
  type Columna,
  type Tema,
} from "../diseno";
import "./diseno.css";

interface FilaMetrica {
  metrica: string;
  entrenamiento: string;
  validacion: string;
}

const FILAS: FilaMetrica[] = [
  { metrica: "Operaciones", entrenamiento: "412", validacion: "187" },
  { metrica: "Factor de beneficio", entrenamiento: "1,34", validacion: "1,12" },
  { metrica: "Reducción máxima", entrenamiento: "-8,2 %", validacion: "-11,6 %" },
];

const COLUMNAS: Columna<FilaMetrica>[] = [
  { clave: "metrica", titulo: "Métrica", celda: (f) => f.metrica },
  {
    clave: "entrenamiento",
    titulo: "Entrenamiento",
    numerica: true,
    celda: (f) => f.entrenamiento,
  },
  { clave: "validacion", titulo: "Validación", numerica: true, celda: (f) => f.validacion },
];

function Escena() {
  return (
    <div className="escena">
      <svg className="escena-cables" width="560" height="190" aria-hidden="true">
        <Cable desde={{ x: 100, y: 45 }} hasta={{ x: 230, y: 125 }} tipo="serie" />
        <Cable desde={{ x: 340, y: 125 }} hasta={{ x: 460, y: 60 }} tipo="senal" />
        <Cable desde={{ x: 340, y: 140 }} hasta={{ x: 460, y: 90 }} tipo="orden" />
      </svg>
      <TarjetaNodo
        style={{ position: "absolute", left: 0, top: 0 }}
        titulo="EMA(50)"
        subtitulo="Media móvil"
        icono="tendencia"
        salidas={["serie"]}
      />
      <TarjetaNodo
        style={{ position: "absolute", left: 230, top: 80 }}
        titulo="EMA rápida > lenta"
        subtitulo="Comparación"
        icono="balanza"
        entradas={["serie", "serie"]}
        salidas={["senal", "orden"]}
      />
      <TarjetaNodo
        style={{ position: "absolute", left: 460, top: 20 }}
        titulo="Máx. caída"
        subtitulo="Gestión de riesgo"
        icono="escudo"
        entradas={["senal", "orden"]}
      />
    </div>
  );
}

function Muestra() {
  return (
    <div className="muestra">
      <BarraSuperior datos={{ salud: 74, riesgo: 34, regimen: "TENDENCIA", estilo: "POSITIVO" }} />

      <Panel titulo="Marca y puertos">
        <div className="fila">
          <Logo />
          <Logo conNombre={false} tamano={36} />
        </div>
        <div className="fila fila-puertos">
          {TIPOS_PUERTO.map((t) => (
            <span className="leyenda-puerto" key={t}>
              <Puerto tipo={t} conectado /> {ETIQUETA_TIPO[t]}
            </span>
          ))}
        </div>
      </Panel>

      <Panel titulo="Lienzo: nodos y cables">
        <Escena />
      </Panel>

      <div className="rejilla">
        <TarjetaOrden
          titulo="Venta a mercado"
          estado="Lista"
          campos={[
            {
              etiqueta: "Stop",
              valor: "Distancia (pts) sobre la entrada",
              origen: "cable",
              detalle: "← ATR Position Sizing · SL (puntos)",
            },
            {
              etiqueta: "Objetivo",
              valor: "1000 pts bajo la entrada",
              origen: "nodo",
              detalle: "Parámetro del nodo",
            },
          ]}
          chips={[
            { texto: "Lote ← ATR Position Sizing", origen: "cable" },
            { texto: "Máx. 5 ventas", origen: "nodo" },
            { texto: "Magic 12345", origen: "nodo" },
            { texto: "Spread ≤ 300 pts", origen: "nodo" },
          ]}
          nota="Así se ejecutará en MT4/MT5: las conexiones tienen prioridad sobre el nodo."
        />
        <div className="columna">
          <Panel titulo="Veredicto y métricas">
            <div className="fila">
              {VEREDICTOS.map((v) => (
                <InsigniaVeredicto key={v} veredicto={v} />
              ))}
            </div>
            <div className="fila fila-anillos">
              <AnilloMetrica valor={0.82} etiqueta="Robustez" />
              <AnilloMetrica valor={0.47} etiqueta="Estabilidad" />
              <AnilloMetrica valor={0.18} etiqueta="Superación" />
            </div>
          </Panel>
          <Panel titulo="Progreso">
            <BarraProgreso valor={0.62} etiqueta="Optimización: 620 de 1000 pruebas" />
          </Panel>
        </div>
      </div>

      <Panel titulo="Pestañas y tabla">
        <Pestanas
          pestanas={[
            {
              id: "resumen",
              titulo: "Resumen",
              contenido: <Tabla columnas={COLUMNAS} filas={FILAS} />,
            },
            {
              id: "operaciones",
              titulo: "Operaciones",
              contenido: <Tabla columnas={COLUMNAS} filas={[]} vacio="Aún no hay operaciones." />,
            },
            { id: "riesgo", titulo: "Riesgo", contenido: <p>Contenido de la pestaña Riesgo.</p> },
          ]}
        />
      </Panel>

      <Panel titulo="Avisos">
        <div className="columna">
          <Aviso nivel="info" titulo="Datos">
            Se usa el histórico M15 con bid y ask.
          </Aviso>
          <Aviso nivel="advertencia" titulo="Muestra corta">
            Hay pocas operaciones: el resultado es poco concluyente.
          </Aviso>
          <Aviso nivel="error" titulo="Grafo inválido">
            Hay una entrada sin conectar en «Comparación».
          </Aviso>
          <Aviso nivel="sinCostes">
            Este resultado no descuenta comisión, spread ni deslizamiento y no vale como validación.
          </Aviso>
        </div>
      </Panel>
    </div>
  );
}

function Seccion({ tema, titulo }: { tema: Tema; titulo: string }) {
  return (
    <section id={`tema-${tema}`} data-theme={tema} className="seccion-tema">
      <h2 className="seccion-titulo">{titulo}</h2>
      <Muestra />
    </section>
  );
}

export function Diseno() {
  const [tema, alternar] = useTema();
  return (
    <main className="pagina-diseno">
      <header className="pagina-cabecera">
        <h1>Sistema de diseño</h1>
        <button type="button" className="boton" onClick={alternar}>
          Tema de la aplicación: {tema === "oscuro" ? "oscuro" : "claro"}
        </button>
      </header>
      <Seccion tema="oscuro" titulo="Tema oscuro" />
      <Seccion tema="claro" titulo="Tema claro" />
    </main>
  );
}
