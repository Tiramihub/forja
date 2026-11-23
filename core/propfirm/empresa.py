"""`PerfilEmpresa`: lo que una empresa de fondeo permite de verdad (plan de la fase 16, §1).

Va aparte de `PerfilProp` (`core/propfirm/__init__.py`), que no se toca: su contenido entra en la
identidad de pruebas ya registradas. Aquí `PerfilProp` solo se usa dentro de cada tamaño.

Decisiones de diseño:
- **Cada dato es un `Dato[T]`** con estado (`verificado`, `sin_verificar`, `no_aplica`), valor, URL,
  fecha y extracto. Verificado exige las cuatro cosas. Sin verificar exige el valor vacío (un dato
  sin verificar nunca se convierte en un cero) y la URL de la página donde se buscó. No aplica va
  sin valor. La URL puede ser `correo de soporte, AAAA-MM-DD` en verificado y en sin verificar.
- **`valor` vacío es `None`**, no un valor neutro: `False`, `0` y `[]` son respuestas reales.
- **Un verificado con URL web tiene que estar en los `dominios_oficiales`** (o un subdominio): el
  plan prohíbe seguir enlaces fuera de ellos. Los sin verificar pueden apuntar a donde se buscó.
- **Sentido de las banderas:** `noticias` y `fin_de_semana` son `True` cuando está *prohibido*
  (igual que en `PerfilProp`); lo que no cabe va en `aproximaciones`.
- **Unidades:** capitales, precios, comisiones y topes en la moneda de la empresa (`moneda`);
  `reparto` y `riesgo_max_operacion` en %; `lote_max` en lotes; la comisión es por lote.
- **Permiso de EA y precio, por programa y tamaño**, no por empresa. La `tarifa` del EA es el pago
  aparte por usarlo (p. ej. FundedNext), distinta de la cuota del reto.
- **Un solo precio:** si un tamaño trae `perfil`, su `capital` y su `tarifa` coinciden con los del
  tamaño. Con el precio sin verificar la tarifa del perfil es 0: nunca se inventa un precio, y
  `perfil_prop` se niega a darlo. Si las reglas no caben en `PerfilProp`, `perfil` va vacío y el
  programa lleva al menos una aproximación que lo explica.
- **Todos los campos son obligatorios** (sin valores por defecto): cada dato se declara con su
  estado, aunque sea `sin_verificar`.
"""

import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from core.propfirm import PerfilProp

MAX_EXTRACTO = 300

_URL_WEB = re.compile(r"^https?://([^/\s:?#]+)\S*$")
_URL_CORREO = re.compile(r"^correo de soporte, (\d{4}-\d{2}-\d{2})$")
_DIA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DOMINIO = re.compile(
    r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,}$"
)


class ErrorEmpresa(ValueError):
    """Un perfil de empresa que no se puede usar, con el motivo."""


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _dia_valido(texto: str) -> bool:
    if not _DIA.match(texto):
        return False
    try:
        date.fromisoformat(texto)
    except ValueError:
        return False
    return True


def _url_valida(url: str) -> bool:
    if _URL_WEB.match(url):
        return True
    m = _URL_CORREO.match(url)
    return bool(m and _dia_valido(m.group(1)))


class Dato[T](_Modelo):
    """Un dato con su estado y de dónde sale."""

    estado: Literal["verificado", "sin_verificar", "no_aplica"]
    valor: T | None = None
    url: str | None = None
    fecha: str | None = None
    extracto: str | None = Field(default=None, min_length=1, max_length=MAX_EXTRACTO)

    @model_validator(mode="after")
    def _reglas(self) -> Self:
        if self.url is not None and not _url_valida(self.url):
            raise ValueError("la url es una dirección http(s) o «correo de soporte, AAAA-MM-DD»")
        if self.fecha is not None and not _dia_valido(self.fecha):
            raise ValueError("la fecha va como AAAA-MM-DD y tiene que existir")
        if self.estado == "verificado":
            if self.valor is None or not self.url or not self.fecha or not self.extracto:
                raise ValueError("un dato verificado lleva valor, url, fecha y extracto")
        elif self.estado == "sin_verificar":
            if self.valor is not None:
                raise ValueError("un dato sin verificar no lleva valor")
            if not self.url:
                raise ValueError("un dato sin verificar lleva la url de la página donde se buscó")
        elif self.valor is not None:
            raise ValueError("un dato que no aplica no lleva valor")
        return self


class EA(_Modelo):
    permitido: Dato[bool]
    aprobacion_previa: Dato[bool]
    codigo_fuente: Dato[bool]  # piden el código fuente para aprobarlo
    tarifa: Dato[float]  # pago aparte por usar EA
    tamano_max: Dato[float]  # capital máximo de cuenta con EA


class Cobro(_Modelo):
    primer_dia: Dato[int]  # días de cuenta financiada hasta el primer cobro
    frecuencia_dias: Dato[int]
    minimo: Dato[float]
    reparto: Dato[float]  # % del beneficio para el operador


class Tamano(_Modelo):
    capital: float = Field(gt=0)
    precio: Dato[float]
    perfil: PerfilProp | None = None


class Programa(_Modelo):
    nombre: str = Field(min_length=1)
    ea: EA
    mt5: Dato[bool]
    cobro: Cobro
    devolucion_cuota: Dato[str]  # cuándo se devuelve la cuota
    inactividad_dias: Dato[int]
    lote_max: Dato[float]
    riesgo_max_operacion: Dato[float]  # %
    noticias: Dato[bool]  # True: prohibido operar alrededor de las noticias
    fin_de_semana: Dato[bool]  # True: prohibido mantener posiciones el fin de semana
    comision_por_lote: Dato[float]
    aproximaciones: list[str] = Field(description="Lo que no cabe en PerfilProp")
    tamanos: list[Tamano]  # vacía si no se ha leído ningún tamaño: no se inventa uno

    @model_validator(mode="after")
    def _tamanos(self) -> Self:
        if any(not a.strip() for a in self.aproximaciones):
            raise ValueError("una aproximación no puede estar vacía")
        capitales = [t.capital for t in self.tamanos]
        if len(set(capitales)) != len(capitales):
            raise ValueError(f"{self.nombre}: hay tamaños repetidos")
        for t in self.tamanos:
            if t.perfil is None:
                if not self.aproximaciones:
                    raise ValueError(
                        f"{self.nombre} {t.capital:g}: sin perfil hace falta una aproximación "
                        "que explique por qué no cabe en PerfilProp"
                    )
                continue
            if t.perfil.capital != t.capital:
                raise ValueError(
                    f"{self.nombre} {t.capital:g}: el capital del perfil ({t.perfil.capital:g}) "
                    "no coincide con el del tamaño"
                )
            if t.precio.estado == "verificado":
                if abs(t.perfil.tarifa - (t.precio.valor or 0.0)) > 1e-9:
                    raise ValueError(
                        f"{self.nombre} {t.capital:g}: la tarifa del perfil ({t.perfil.tarifa:g}) "
                        f"no coincide con el precio ({t.precio.valor:g})"
                    )
            elif t.perfil.tarifa != 0:
                raise ValueError(
                    f"{self.nombre} {t.capital:g}: con el precio sin verificar la tarifa del "
                    "perfil tiene que ser 0, no un precio inventado"
                )
        return self


def _datos(obj: object) -> list[Dato[Any]]:
    """Todos los `Dato` que cuelgan de un modelo."""
    if isinstance(obj, Dato):
        return [obj]
    if isinstance(obj, PerfilProp):
        return []
    if isinstance(obj, BaseModel):
        return [d for nombre in type(obj).model_fields for d in _datos(getattr(obj, nombre))]
    if isinstance(obj, list):
        return [d for x in obj for d in _datos(x)]
    return []


class LimiteCuentas(_Modelo):
    """Cuántas cuentas a la vez (retos y fondeadas sumados) admite la empresa de unos tamaños.

    `programas` vacío: cuenta en todos los programas de la empresa. Una cuenta cuenta en todos los
    límites con los que casa (p. ej. FXIFY: una por tamaño en toda la empresa; The5ers: tres de 5k
    en High Stakes NEW). Varios capitales en un límite: «una de 50k o de 100k»."""

    programas: list[str] = Field(default_factory=list)
    capitales: list[float] = Field(min_length=1)
    maximo: int = Field(ge=1)


class PerfilEmpresa(_Modelo):
    nombre: str = Field(min_length=1)
    moneda: str = Field(pattern=r"^[A-Z]{3}$")
    dominios_oficiales: list[str] = Field(min_length=1)
    tope_operador: Dato[float]  # capital máximo por operador
    tope_incluye_retos: Dato[bool]  # True: el tope cuenta también los retos, no solo lo fondeado
    max_cuentas_retos: Dato[int | Literal["sin_limite"]]
    max_cuentas_fondeadas: Dato[int | Literal["sin_limite"]]
    tope_por_estrategia: Dato[float]
    copia_cuentas_propias: Dato[bool]
    misma_estrategia_otra_empresa: Dato[bool]
    paises_excluidos: Dato[list[str]]
    metodos_cobro: Dato[list[str]]
    programas: list[Programa] = Field(min_length=1)
    # Cuentas a la vez por programa y tamaño; None si no se ha leído (la escalera no limita).
    limites_cuentas: Dato[list[LimiteCuentas]] | None = None

    @model_validator(mode="after")
    def _coherencia(self) -> Self:
        for dom in self.dominios_oficiales:
            if not _DOMINIO.match(dom):
                raise ValueError(f"dominio oficial «{dom}»: solo el nombre, en minúsculas")
        nombres = [p.nombre for p in self.programas]
        if len(set(nombres)) != len(nombres):
            raise ValueError("hay programas con el mismo nombre")
        if self.limites_cuentas is not None and self.limites_cuentas.valor:
            for lim in self.limites_cuentas.valor:
                for nombre in lim.programas:
                    if nombre not in nombres:
                        raise ValueError(
                            f"límite de cuentas de un programa que no existe: «{nombre}»"
                        )
        for d in _datos(self):
            if d.estado != "verificado" or d.url is None:
                continue
            m = _URL_WEB.match(d.url)
            if m is None:
                continue  # correo de soporte
            host = m.group(1).lower()
            if not any(host == o or host.endswith("." + o) for o in self.dominios_oficiales):
                raise ValueError(f"dato verificado fuera de los dominios oficiales: {d.url}")
        return self


def perfil_prop(empresa: PerfilEmpresa, programa: str, capital: float) -> PerfilProp:
    """El `PerfilProp` de un tamaño de un programa, para `forja fondeo`."""
    prog = next((p for p in empresa.programas if p.nombre == programa), None)
    if prog is None:
        existentes = ", ".join(p.nombre for p in empresa.programas)
        raise ErrorEmpresa(f"{empresa.nombre}: no hay programa «{programa}» (hay: {existentes})")
    t = next((t for t in prog.tamanos if t.capital == capital), None)
    if t is None:
        existentes = ", ".join(f"{t.capital:g}" for t in prog.tamanos)
        raise ErrorEmpresa(
            f"{empresa.nombre} / {programa}: no hay tamaño {capital:g} (hay: {existentes})"
        )
    if t.perfil is None:
        raise ErrorEmpresa(
            f"{empresa.nombre} / {programa} {capital:g}: no tiene perfil "
            f"({'; '.join(prog.aproximaciones)})"
        )
    if t.precio.estado != "verificado":
        raise ErrorEmpresa(
            f"{empresa.nombre} / {programa} {capital:g}: el precio está sin verificar"
        )
    return t.perfil


def cargar_empresa(ruta: str | Path) -> PerfilEmpresa:
    return PerfilEmpresa.model_validate(json.loads(Path(ruta).read_text(encoding="utf-8")))


def validar_carpeta(carpeta: str | Path) -> dict[str, PerfilEmpresa]:
    """Todos los `*.json` de la carpeta, por nombre de fichero sin extensión. Una carpeta que no
    existe o está vacía da `{}`. Si alguno no valida, un solo `ErrorEmpresa` los recoge todos."""
    base = Path(carpeta)
    if not base.is_dir():
        return {}
    empresas: dict[str, PerfilEmpresa] = {}
    errores: list[str] = []
    for ruta in sorted(base.glob("*.json")):
        try:
            empresas[ruta.stem] = cargar_empresa(ruta)
        except (ValidationError, json.JSONDecodeError, OSError) as e:
            errores.append(f"{ruta.name}: {e}")
    if errores:
        raise ErrorEmpresa("empresas que no validan:\n" + "\n".join(errores))
    return empresas
