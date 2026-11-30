"""Esquema de la ficha de una regla y de su revisión (plan de la fase 15, §2; ADR-0061).

La ficha describe la entrada de cada lado como un árbol de condición con vocabulario fijo, no
como texto libre: un generador determinista lo traducirá a un grafo pieza a pieza, y lo que no se
pueda montar se contará por la pieza que falta. El modelo que lee el código solo propone; las
fechas, el hash y la URL de la fuente las pone el lanzador desde el inventario.

Convenciones del árbol:
- `desplazamiento` 0 es la barra que se acaba de cerrar (la de la señal); 1, la anterior.
- `cruza_arriba(a, b)`: a[1] <= b[1] y a[0] > b[0]; `cruza_abajo`: a[1] >= b[1] y a[0] < b[0].
- `hora` / `dia_semana` sin valor son el reloj de la barra de la señal (su apertura); con valor,
  una constante. Días: 1 lunes ... 7 domingo.
- `maximo_n` / `minimo_n`: las N barras que terminan en `desplazamiento`, ambas incluidas; la
  serie interior se evalúa con desplazamiento 0.
"""

import json
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    ValidationError,
    field_validator,
    model_validator,
)

VERSION_ESQUEMA: Literal[1] = 1

Escalar = StrictInt | StrictFloat | StrictStr | StrictBool
Temporalidad = Literal[
    "M1", "M2", "M3", "M4", "M5", "M6", "M10", "M12", "M15", "M20", "M30",
    "H1", "H2", "H3", "H4", "H6", "H8", "H12", "D1", "W1", "MN1",
]  # fmt: skip
ClaseActivo = Literal[
    "divisas", "metales", "indices", "cripto", "acciones", "materias_primas", "cualquiera",
    "desconocida",
]  # fmt: skip
Ejecucion = Literal["cierre_barra", "dentro_barra", "orden_pendiente"]
Triple = Literal["si", "no", "duda"]
Unidad = Literal["precio", "pips", "puntos", "porcentaje", "ninguna"]
CampoPrecio = Literal["apertura", "maximo", "minimo", "cierre", "medio", "tipico"]
ZONAS_CLAVE = ("servidor", "utc", "local_pc", "desconocida")
_PATRON_LINEAS = re.compile(r"^\d+(-\d+)?(,\s*\d+(-\d+)?)*$")
_PATRON_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,150}$")
_PATRON_SHA = re.compile(r"^[0-9a-f]{64}$")

COMPROBACIONES = (
    "zona_horaria",
    "ejecucion_dentro_barra",
    "repintado",
    "parametros_por_defecto",
    "un_lado_o_dos",
    "evento_o_estado",
    "periodos_y_desplazamientos",
)


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


def nombres_catalogo() -> frozenset[str]:
    """Indicadores, niveles y estructuras del catálogo de nodos (nombre sin categoría)."""
    from core.graph.catalogo import CATALOGO

    return frozenset(
        t.split(".", 1)[1]
        for t in CATALOGO.tipos()
        if t.split(".", 1)[0] in _CATEGORIAS_SERIE and t.split(".", 1)[1] not in _NO_INDICADORES
    )


_CATEGORIAS_SERIE = ("indicador", "nivel", "estructura")
# Ya son operandos propios (maximo_n, minimo_n) o son genéricos (fijo, dia).
_NO_INDICADORES = frozenset({"maximo_n", "minimo_n", "fijo", "dia"})


def _fecha_iso(valor: str) -> str:
    try:
        datetime.fromisoformat(valor)
    except ValueError as e:
        raise ValueError(f"fecha no ISO 8601: {valor!r}") from e
    return valor


def _zona(valor: str) -> str:
    if valor in ZONAS_CLAVE:
        return valor
    try:
        ZoneInfo(valor)
    except Exception as e:  # ZoneInfoNotFoundError, ValueError
        raise ValueError(
            f"zona horaria desconocida: {valor!r} (usa {', '.join(ZONAS_CLAVE)} o un nombre IANA)"
        ) from e
    return valor


# --- Operandos ---------------------------------------------------------------------------------


class _Nodo(_M):
    fuente_lineas: str | None = None

    @field_validator("fuente_lineas")
    @classmethod
    def _lineas(cls, v: str | None) -> str | None:
        if v is not None and not _PATRON_LINEAS.match(v):
            raise ValueError("fuente_lineas: usa '12', '12-15' o '12-15,20'")
        return v


class OpIndicador(_Nodo):
    tipo: Literal["indicador"]
    nombre: str = Field(min_length=1, max_length=80)
    en_catalogo: bool
    parametros: dict[str, Escalar] = Field(default_factory=dict)
    salida: str | None = None
    desplazamiento: int = Field(default=0, ge=0, le=5000)
    temporalidad: Temporalidad | None = None

    @model_validator(mode="after")
    def _catalogo(self) -> OpIndicador:
        existe = self.nombre in nombres_catalogo()
        if self.en_catalogo and not existe:
            raise ValueError(
                f"indicador {self.nombre!r} marcado en_catalogo y no está en el catálogo"
            )
        if not self.en_catalogo and existe:
            raise ValueError(f"indicador {self.nombre!r} está en el catálogo: en_catalogo true")
        return self


class OpPrecio(_Nodo):
    tipo: Literal["precio"]
    campo: CampoPrecio
    desplazamiento: int = Field(default=0, ge=0, le=5000)
    temporalidad: Temporalidad | None = None


class OpConstante(_Nodo):
    tipo: Literal["constante"]
    valor: StrictInt | StrictFloat
    unidad: Unidad = "ninguna"


class OpHora(_Nodo):
    tipo: Literal["hora"]
    hora: int | None = Field(default=None, ge=0, le=23)
    minuto: int | None = Field(default=None, ge=0, le=59)
    zona_horaria: str

    @field_validator("zona_horaria")
    @classmethod
    def _z(cls, v: str) -> str:
        return _zona(v)

    @model_validator(mode="after")
    def _par(self) -> OpHora:
        if self.minuto is not None and self.hora is None:
            raise ValueError("minuto sin hora")
        return self


class OpDiaSemana(_Nodo):
    tipo: Literal["dia_semana"]
    dia: int | None = Field(default=None, ge=1, le=7)
    zona_horaria: str

    @field_validator("zona_horaria")
    @classmethod
    def _z(cls, v: str) -> str:
        return _zona(v)


class OpAritmetica(_Nodo):
    tipo: Literal["suma", "resta", "producto", "cociente"]
    a: Operando
    b: Operando


class OpExtremo(_Nodo):
    tipo: Literal["maximo_n", "minimo_n"]
    serie: Operando
    n: int = Field(ge=1, le=5000)
    desplazamiento: int = Field(default=0, ge=0, le=5000)

    @model_validator(mode="after")
    def _interior_sin_desplazar(self) -> OpExtremo:
        for o in _operandos(self.serie):
            if isinstance(o, OpIndicador | OpPrecio) and o.desplazamiento != 0:
                raise ValueError("la serie interior de maximo_n/minimo_n va con desplazamiento 0")
        return self


Operando = Annotated[
    OpIndicador | OpPrecio | OpConstante | OpHora | OpDiaSemana | OpAritmetica | OpExtremo,
    Field(discriminator="tipo"),
]


# --- Condiciones -------------------------------------------------------------------------------


class CondLogica(_Nodo):
    op: Literal["y", "o"]
    args: list[Condicion] = Field(min_length=2)


class CondNo(_Nodo):
    op: Literal["no"]
    arg: Condicion


class CondComparacion(_Nodo):
    op: Literal["mayor", "menor", "mayor_igual", "menor_igual", "cruza_arriba", "cruza_abajo"]
    a: Operando
    b: Operando


class CondEntre(_Nodo):
    op: Literal["entre"]
    valor: Operando
    minimo: Operando
    maximo: Operando
    inclusivo: bool = True


Condicion = Annotated[CondLogica | CondNo | CondComparacion | CondEntre, Field(discriminator="op")]

for _c in (OpAritmetica, OpExtremo, CondLogica, CondNo, CondComparacion, CondEntre):
    _c.model_rebuild()


def _operandos(o: Any) -> Iterator[Any]:
    """El operando y todos los que lleva dentro."""
    yield o
    if isinstance(o, OpAritmetica):
        yield from _operandos(o.a)
        yield from _operandos(o.b)
    elif isinstance(o, OpExtremo):
        yield from _operandos(o.serie)


def recorrer_arbol(c: Any) -> Iterator[Any]:
    """Todas las condiciones y operandos del árbol, en preorden."""
    yield c
    if isinstance(c, CondLogica):
        for h in c.args:
            yield from recorrer_arbol(h)
    elif isinstance(c, CondNo):
        yield from recorrer_arbol(c.arg)
    elif isinstance(c, CondComparacion):
        yield from _operandos(c.a)
        yield from _operandos(c.b)
    elif isinstance(c, CondEntre):
        for o in (c.valor, c.minimo, c.maximo):
            yield from _operandos(o)


# --- Ficha -------------------------------------------------------------------------------------


class TextoLigero(_Nodo):
    """Salida, stop, objetivo o filtro: no se usan en esta fase (son para la 16)."""

    descripcion: str = Field(min_length=1, max_length=600)
    parametros: dict[str, Escalar] = Field(default_factory=dict)


class Parametro(_Nodo):
    nombre: str = Field(min_length=1, max_length=80)
    valor: Escalar | None
    nota: str | None = None


class Marca(_M):
    valor: Triple
    motivo: str = Field(max_length=400)

    @model_validator(mode="after")
    def _motivo(self) -> Marca:
        if self.valor != "no" and not self.motivo.strip():
            raise ValueError("una marca 'si' o 'duda' necesita su motivo")
        return self


class Montable(_M):
    propuesta: Triple
    falta: str = Field(default="", max_length=600)
    decision: Literal["si", "no"] | None = None
    decidido_por: str | None = None

    @model_validator(mode="after")
    def _coherente(self) -> Montable:
        if self.propuesta != "si" and not self.falta.strip():
            raise ValueError("si no es 'si', di qué falta")
        if (self.decision is None) != (self.decidido_por is None):
            raise ValueError("decision y decidido_por van juntas")
        return self


# --- Salidas estructuradas (esquema 2, fase 23 parte B, ADR-0072) ---------------------------


class Escalon(_M):
    minutos: int = Field(ge=0, le=1_000_000)
    pct: float = Field(ge=-1.0, le=100.0)  # fracción (0,02 = 2 %); -1 = salir a cualquier precio


class StopAutor(_M):
    tipo: Literal["pct", "atr", "nivel", "ninguno"]
    valor: float | None = Field(default=None, gt=0.0)  # pct: fracción (0,10 = 10 %); atr: múltiplo
    periodo_atr: int | None = Field(default=None, ge=1, le=1000)
    nivel_largo: Operando | None = None  # tipo nivel: el precio del stop de los largos
    nivel_corto: Operando | None = None

    @model_validator(mode="after")
    def _coherente(self) -> StopAutor:
        if self.tipo == "nivel":
            if self.nivel_largo is None and self.nivel_corto is None:
                raise ValueError("el stop en un nivel necesita el nivel de algún lado")
        elif self.nivel_largo is not None or self.nivel_corto is not None:
            raise ValueError("nivel_largo y nivel_corto solo van con el stop en un nivel")
        if self.tipo in ("pct", "atr") and self.valor is None:
            raise ValueError("el stop necesita su valor")
        if self.tipo == "atr" and self.periodo_atr is None:
            raise ValueError("el stop en ATR necesita su periodo")
        return self


class ObjetivoAutor(_M):
    tipo: Literal["roi", "atr", "r", "ninguno"]
    escalones: list[Escalon] = Field(default_factory=list, max_length=6)
    neto: bool = False
    valor: float | None = Field(default=None, gt=0.0)
    periodo_atr: int | None = Field(default=None, ge=1, le=1000)

    @model_validator(mode="after")
    def _coherente(self) -> ObjetivoAutor:
        if self.tipo == "roi":
            if not self.escalones:
                raise ValueError("el ROI necesita al menos un escalón")
            m = [e.minutos for e in self.escalones]
            if m != sorted(m) or len(set(m)) != len(m):
                raise ValueError("los minutos de los escalones crecen estrictamente")
        elif self.tipo in ("atr", "r") and self.valor is None:
            raise ValueError("el objetivo necesita su valor")
        if self.tipo == "atr" and self.periodo_atr is None:
            raise ValueError("el objetivo en ATR necesita su periodo")
        return self


class TrailingAutor(_M):
    pct: float = Field(gt=0.0, le=1.0)  # distancia tras activar (fracción)
    activar_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    solo_tras_activar: bool = False


class SalidaPorSenal(_M):
    arbol_largo: Condicion | None = None  # cierra los largos
    arbol_corto: Condicion | None = None  # cierra los cortos
    solo_con_beneficio: bool = False
    margen_pct: float = Field(default=0.0, ge=-1.0, le=100.0)
    ignorar_roi_con_entrada: bool = False


class Salidas(_M):
    """Las salidas del autor, estructuradas. `otras` (texto) bloquea el montaje: es lo que no
    encaja (una salida personalizada por código, un stop dinámico) con la pieza que falta."""

    stop: StopAutor = StopAutor(tipo="ninguno")
    objetivo: ObjetivoAutor = ObjetivoAutor(tipo="ninguno")
    trailing: TrailingAutor | None = None
    salida_por_senal: SalidaPorSenal | None = None
    tiempo_barras: int | None = Field(default=None, ge=1, le=100_000)
    otras: list[str] = Field(default_factory=list)


class FichaBase(_M):
    """Lo que escribe el modelo (sin id, fuente ni procedencia, que pone el lanzador)."""

    nombre: str = Field(min_length=1, max_length=200)
    descripcion: str = Field(min_length=1, max_length=900)
    lados_fuente: Literal["largo", "corto", "ambos"]
    entrada_larga: Condicion | None = None
    entrada_corta: Condicion | None = None
    tipo_senal: Literal["evento", "estado"] | None = None
    salida: TextoLigero | None = None
    stop: TextoLigero | None = None
    objetivo: TextoLigero | None = None
    salidas: Salidas | None = None  # esquema 2 (ADR-0072): manda sobre salida, stop y objetivo
    filtros: list[TextoLigero] = Field(default_factory=list)
    temporalidad: Temporalidad | None = None
    clase_activo: ClaseActivo
    simbolos: list[str] = Field(default_factory=list)
    zona_horaria: str | None = None
    ejecucion: Ejecucion
    parametros: list[Parametro] = Field(default_factory=list)
    rejilla: Marca
    martingala: Marca
    promedia_a_la_baja: Marca
    arbitraje: Marca
    usa_ticks: Marca
    repinta: Marca
    cambios: list[str] = Field(default_factory=list)
    ambiguedades: list[str] = Field(default_factory=list)
    ambiguedades_resueltas: list[str] = Field(default_factory=list)
    montable_binaria: Montable
    montable_spot: Montable
    aviso_inyeccion: str | None = None

    @field_validator("zona_horaria")
    @classmethod
    def _zona_ficha(cls, v: str | None) -> str | None:
        return None if v is None else _zona(v)

    @model_validator(mode="after")
    def _coherente(self) -> FichaBase:
        if self.lados_fuente == "largo" and self.entrada_corta is not None:
            raise ValueError("la fuente solo opera largos: entrada_corta debe ser null")
        if self.lados_fuente == "corto" and self.entrada_larga is not None:
            raise ValueError("la fuente solo opera cortos: entrada_larga debe ser null")
        hay_entrada = self.entrada_larga is not None or self.entrada_corta is not None
        if hay_entrada and self.tipo_senal is None:
            raise ValueError("con entrada hace falta tipo_senal (evento o estado)")
        nombres = [p.nombre for p in self.parametros]
        if len(nombres) != len(set(nombres)):
            raise ValueError("parámetros repetidos")
        for lado, mont in (("binaria", self.montable_binaria), ("spot", self.montable_spot)):
            for motivo in self.bloqueos_duros(lado):
                if mont.propuesta == "si" or mont.decision == "si":
                    raise ValueError(f"montable_{lado} no puede ser 'si': {motivo}")
            if mont.propuesta == "si":
                for nombre, marca in self._marcas().items():
                    if marca.valor == "duda" and not (lado == "binaria" and nombre in GESTION):
                        raise ValueError(
                            f"montable_{lado}: propuesta 'si' con la marca {nombre} en duda"
                        )
        return self

    def _marcas(self) -> dict[str, Marca]:
        return {
            "rejilla": self.rejilla,
            "martingala": self.martingala,
            "promedia_a_la_baja": self.promedia_a_la_baja,
            "arbitraje": self.arbitraje,
            "usa_ticks": self.usa_ticks,
            "repinta": self.repinta,
        }

    def bloqueos_duros(self, lado: str = "spot") -> list[str]:
        """Motivos por los que la regla no se monta en esta fase, decida quien decida.

        Las marcas de gestión de la posición (rejilla, martingala, promediar a la baja) solo
        bloquean el spot: una binaria mide la primera entrada y no usa esa gestión.
        """
        out = [
            f"marca {n} = si"
            for n, m in self._marcas().items()
            if m.valor == "si" and not (lado == "binaria" and n in GESTION)
        ]
        if self.ambiguedades:
            out.append("tiene ambigüedades")
        if self.ejecucion == "orden_pendiente":
            out.append("entra con orden pendiente en un nivel (no equivalente)")
        if self.entrada_larga is None and self.entrada_corta is None:
            out.append("sin árbol de entrada")
        if lado == "spot" and self.salidas is not None and self.salidas.otras:
            out.append("salidas que no encajan (otras)")
        return out


GESTION = frozenset({"rejilla", "martingala", "promedia_a_la_baja"})


class Fuente(_M):
    repo_id: str = Field(min_length=1)
    ruta: str = Field(min_length=1)
    url: str = Field(min_length=1)
    licencia: str = Field(min_length=1)
    sha256: str
    primer_commit: str
    ultimo_commit: str
    fecha_publicacion: str
    repo_commit: str | None = None
    licencia_cabecera: str | None = None

    @field_validator("sha256")
    @classmethod
    def _sha(cls, v: str) -> str:
        if not _PATRON_SHA.match(v):
            raise ValueError("sha256: 64 hexadecimales en minúscula")
        return v

    @field_validator("primer_commit", "ultimo_commit", "fecha_publicacion")
    @classmethod
    def _fechas(cls, v: str) -> str:
        return _fecha_iso(v)


class Procedencia(_M):
    modelo: str
    instruccion_sha256: str
    fecha: str

    @field_validator("fecha")
    @classmethod
    def _f(cls, v: str) -> str:
        return _fecha_iso(v)


class Ficha(FichaBase):
    version_esquema: Literal[1, 2] = VERSION_ESQUEMA
    id: str
    fuente: Fuente
    procedencia: Procedencia | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not _PATRON_ID.match(v):
            raise ValueError("id: letras, dígitos, punto, guion y guion bajo (3 a 151)")
        return v

    @model_validator(mode="after")
    def _version(self) -> Ficha:
        # Esquema 2 (ADR-0072) si y solo si trae las salidas estructuradas.
        if (self.salidas is not None) != (self.version_esquema == 2):
            raise ValueError("version_esquema 2 si y solo si hay bloque salidas")
        return self


def version_de(f: FichaBase) -> Literal[1, 2]:
    """La versión del esquema que corresponde a la ficha: 2 si trae el bloque `salidas`."""
    return 2 if f.salidas is not None else 1


class RespuestaFichas(_M):
    """Lo que devuelve el modelo por fichero fuente: cero, una o varias reglas."""

    fichas: list[FichaBase]
    motivo_sin_fichas: str | None = None
    aviso_inyeccion: str | None = None

    @model_validator(mode="after")
    def _vacia(self) -> RespuestaFichas:
        if not self.fichas and not (self.motivo_sin_fichas or "").strip():
            raise ValueError("lista vacía sin motivo_sin_fichas")
        return self


# --- Revisión ----------------------------------------------------------------------------------


class Comprobacion(_M):
    id: Literal[
        "zona_horaria",
        "ejecucion_dentro_barra",
        "repintado",
        "parametros_por_defecto",
        "un_lado_o_dos",
        "evento_o_estado",
        "periodos_y_desplazamientos",
    ]
    resultado: Literal["ok", "discrepancia"]
    detalle: str = Field(max_length=1200)

    @model_validator(mode="after")
    def _detalle(self) -> Comprobacion:
        if not self.detalle.strip():
            raise ValueError(f"comprobación {self.id}: el detalle no puede ir vacío")
        return self


class Discrepancia(_M):
    campo: str = Field(min_length=1)
    detalle: str = Field(min_length=1, max_length=1200)
    gravedad: Literal["baja", "media", "alta"] = "media"
    fuente_lineas: str | None = None


class Resolucion(_M):
    decidido_por: str = Field(min_length=1)
    fecha: str
    texto: str = Field(min_length=1)

    @field_validator("fecha")
    @classmethod
    def _f(cls, v: str) -> str:
        return _fecha_iso(v)


class RevisionBase(_M):
    """Lo que escribe el revisor (el lanzador añade ficha_id, revisor y huella)."""

    comprobaciones: list[Comprobacion]
    otras_discrepancias: list[Discrepancia] = Field(default_factory=list)
    aviso_inyeccion: str | None = None

    @model_validator(mode="after")
    def _todas(self) -> RevisionBase:
        ids = [c.id for c in self.comprobaciones]
        if sorted(ids) != sorted(COMPROBACIONES):
            falta = sorted(set(COMPROBACIONES) - set(ids))
            raise ValueError(
                f"hace falta exactamente una entrada por comprobación; faltan {falta}, "
                f"repetidas {sorted({i for i in ids if ids.count(i) > 1})}"
            )
        return self

    @property
    def hay_discrepancias(self) -> bool:
        return bool(self.otras_discrepancias) or any(
            c.resultado == "discrepancia" for c in self.comprobaciones
        )


class Revision(RevisionBase):
    version_esquema: Literal[1] = VERSION_ESQUEMA
    ficha_id: str
    revisor: str = Field(min_length=1)
    instruccion_sha256: str | None = None
    fecha: str | None = None
    resolucion: Resolucion | None = None

    @field_validator("ficha_id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not _PATRON_ID.match(v):
            raise ValueError("ficha_id no válido")
        return v


# --- Validadores y esquemas --------------------------------------------------------------------


class ErrorFicha(ValueError):
    """La ficha o la revisión no valida; el mensaje resume cada error con su ruta."""


def resumen_errores(e: ValidationError, maximo: int = 12) -> str:
    lineas = []
    for er in e.errors()[:maximo]:
        ruta = ".".join(str(p) for p in er["loc"])
        lineas.append(f"- {ruta}: {er['msg']}")
    if len(e.errors()) > maximo:
        lineas.append(f"- ... y {len(e.errors()) - maximo} errores más")
    return "\n".join(lineas)


def _validar[T: BaseModel](modelo: type[T], datos: Any) -> T:
    if not isinstance(datos, dict):
        raise ErrorFicha(f"se esperaba un objeto JSON, llegó {type(datos).__name__}")
    try:
        return modelo.model_validate(datos)
    except ValidationError as e:
        raise ErrorFicha(resumen_errores(e)) from e


def validar_ficha(datos: Any) -> Ficha:
    return _validar(Ficha, datos)


def validar_revision(datos: Any) -> Revision:
    return _validar(Revision, datos)


def validar_respuesta_fichas(datos: Any) -> RespuestaFichas:
    return _validar(RespuestaFichas, datos)


def validar_respuesta_revision(datos: Any) -> RevisionBase:
    return _validar(RevisionBase, datos)


def tabla_catalogo() -> str:
    """Una línea por indicador, nivel y estructura del catálogo: parámetros con su valor por
    defecto y salidas. Es el bloque que lleva `docs/banco/instrucciones/ficha.md` (hay una prueba
    que lo compara, para que no se desfase)."""
    from core.graph.catalogo import CATALOGO

    lineas = []
    for tipo in sorted(CATALOGO.tipos()):
        categoria, nombre = tipo.split(".", 1)
        if categoria not in _CATEGORIAS_SERIE or nombre in _NO_INDICADORES:
            continue
        t = CATALOGO.obtener(tipo)
        params = []
        for k, v in t.params.items():
            if k == "precio":  # lo decide Forja (medio), no la regla
                continue
            if v.tipo == "opcion":
                params.append(f"{k}={{{'|'.join(v.opciones or ())}}}")
            else:
                params.append(f"{k}" + (f"={v.por_defecto}" if v.por_defecto is not None else ""))
        salidas = ", ".join(t.salidas)
        detalle = ", ".join(params) or "sin parámetros"
        lineas.append(f"- `{nombre}` ({categoria}): {detalle}; salidas: {salidas}")
    return "\n".join(lineas)


ESQUEMAS: dict[str, type[BaseModel]] = {
    "ficha": Ficha,
    "revision": Revision,
    "respuesta_fichas": RespuestaFichas,
    "respuesta_revision": RevisionBase,
}


def escribir_esquemas(destino: Path | None = None) -> list[Path]:
    """Escribe el JSON Schema de cada modelo en `docs/banco/esquemas/<nombre>.schema.json`."""
    destino = destino or Path(__file__).resolve().parents[2] / "docs" / "banco" / "esquemas"
    destino.mkdir(parents=True, exist_ok=True)
    rutas = []
    for nombre, modelo in ESQUEMAS.items():
        ruta = destino / f"{nombre}.schema.json"
        texto = json.dumps(modelo.model_json_schema(), ensure_ascii=False, indent=2, sort_keys=True)
        ruta.write_text(texto + "\n", encoding="utf-8")
        rutas.append(ruta)
    return rutas


if __name__ == "__main__":
    for r in escribir_esquemas():
        print(r)
