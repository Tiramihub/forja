"""`PerfilEmpresa` (plan de la fase 16, §1): datos con estado, un solo precio, `perfil_prop`, y las
huellas fijas de `PerfilProp`, que no puede cambiar porque su contenido entra en la identidad de
pruebas ya registradas."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from core.canonico import sha256_canonico
from core.propfirm import PerfilProp
from core.propfirm.empresa import (
    Dato,
    ErrorEmpresa,
    PerfilEmpresa,
    cargar_empresa,
    perfil_prop,
    validar_carpeta,
)

FONDEO = Path(__file__).resolve().parents[2] / "docs" / "fondeo"
EMPRESAS = FONDEO / "empresas"

# Huellas copiadas de `fase-16` (= `main` 757716a) ANTES de escribir `empresa.py`:
# sha256_canonico(PerfilProp.model_validate(json).model_dump()) y del esquema JSON.
HUELLAS_PERFILES = {
    "perfiles/ftmo-1-step-100k.json": (
        "6c1386b8bf1b7c7f98673bee6de7dca32179674e1fca0157efb62725ed0bebbc"
    ),
    "perfiles/ftmo-2-step-100k.json": (
        "44af949c5bf3272155e15c85e6f67ae57244790b47421328431c9b507b610fcf"
    ),
    "perfiles/fundednext-stellar-2-step-25k.json": (
        "22c5b3481da085f931f34a91a21263ce705e2781c57140ffefbd8fdbeb2def82"
    ),
    "perfiles/fxify-two-phase-standard-100k.json": (
        "786227a8cf596c9516c42a852a06e0140803b7c107b653304cb47eec776328a0"
    ),
    "perfiles/the5ers-high-stakes-100k.json": (
        "b7fd5a7f9925594e2a8ae4876c7777548b8a14f294199c61b85ae89570a22b05"
    ),
    "perfil-generico-2-fases.json": (
        "29e5a86f9f72d1544e4d92fc00ef69675a9a4dbdec2a839b4b2bb1bc46d146ae"
    ),
}
HUELLA_ESQUEMA = "a090b065b065c8a28c126ab19b9d68925d03b12f84c07fe4916e9f47d6bf368d"

# Al cerrar la fase 16, aquí va la lista aprobada por Adrián (nombres de fichero sin `.json`) y
# la prueba comprueba que `docs/fondeo/empresas/` tiene exactamente esos. Mientras sea None, solo
# se comprueba que lo que haya valide.
LISTA_APROBADA: set[str] | None = None

URL = "https://ficticia-capital.example/ayuda/reglas"
FECHA = "2026-11-16"


def ver(valor: Any, extracto: str = "Lo dice la página de reglas.") -> dict[str, Any]:
    return {
        "estado": "verificado",
        "valor": valor,
        "url": URL,
        "fecha": FECHA,
        "extracto": extracto,
    }


def sin_ver() -> dict[str, Any]:
    return {"estado": "sin_verificar", "valor": None, "url": URL}


def no_aplica() -> dict[str, Any]:
    return {"estado": "no_aplica", "valor": None}


def perfil_json(capital: float = 25_000.0, tarifa: float = 199.99) -> dict[str, Any]:
    return {
        "nombre": "Ficticia Reto 25K",
        "capital": capital,
        "fases": [
            {"objetivo_pct": 8.0, "dias_min": 5, "dias_max": 0},
            {"objetivo_pct": 5.0, "dias_min": 5, "dias_max": 0},
        ],
        "perdida_diaria_pct": 5.0,
        "perdida_total_pct": 10.0,
        "tarifa": tarifa,
    }


def programa_json() -> dict[str, Any]:
    return {
        "nombre": "Reto 2 fases",
        "ea": {
            "permitido": ver(True),
            "aprobacion_previa": ver(False),
            "codigo_fuente": no_aplica(),
            "tarifa": sin_ver(),
            "tamano_max": ver(50_000.0),
        },
        "mt5": ver(True),
        "cobro": {
            "primer_dia": ver(14),
            "frecuencia_dias": ver(14),
            "minimo": sin_ver(),
            "reparto": ver(80.0),
        },
        "devolucion_cuota": ver("Con el primer cobro"),
        "inactividad_dias": ver(30),
        "lote_max": sin_ver(),
        "riesgo_max_operacion": sin_ver(),
        "noticias": ver(False),
        "fin_de_semana": ver(False),
        "comision_por_lote": sin_ver(),
        "aproximaciones": [],
        "tamanos": [
            {"capital": 25_000.0, "precio": ver(199.99), "perfil": perfil_json()},
            {"capital": 100_000.0, "precio": sin_ver(), "perfil": None},
        ],
    }


def empresa_json() -> dict[str, Any]:
    p = programa_json()
    p["aproximaciones"] = ["El tamaño de 100.000 no tiene perfil: precio sin verificar."]
    return {
        "nombre": "Empresa Ficticia",
        "moneda": "USD",
        "dominios_oficiales": ["ficticia-capital.example"],
        "tope_operador": ver(400_000.0),
        "tope_incluye_retos": ver(False),
        "max_cuentas_retos": sin_ver(),
        "max_cuentas_fondeadas": ver(5),
        "tope_por_estrategia": sin_ver(),
        "copia_cuentas_propias": {
            "estado": "verificado",
            "valor": True,
            "url": "correo de soporte, 2026-11-15",
            "fecha": "2026-11-15",
            "extracto": "Soporte confirma que se pueden copiar operaciones entre cuentas propias.",
        },
        "misma_estrategia_otra_empresa": sin_ver(),
        "paises_excluidos": ver(["IR", "KP"]),
        "metodos_cobro": ver(["transferencia", "cripto"]),
        "programas": [p],
    }


def validar(d: dict[str, Any]) -> PerfilEmpresa:
    return PerfilEmpresa.model_validate(d)


# --- 1. un perfil válido y varios inválidos -------------------------------------------------


def test_perfil_de_ejemplo_valido() -> None:
    e = validar(empresa_json())
    assert e.nombre == "Empresa Ficticia"
    assert e.programas[0].tamanos[1].perfil is None
    assert e.tope_operador.valor == 400_000.0


def test_ida_y_vuelta_por_json() -> None:
    e = validar(empresa_json())
    assert PerfilEmpresa.model_validate_json(e.model_dump_json()) == e


def cambiar(ruta: list[str | int], valor: Any) -> dict[str, Any]:
    d = copy.deepcopy(empresa_json())
    nodo: Any = d
    for k in ruta[:-1]:
        nodo = nodo[k]
    nodo[ruta[-1]] = valor
    return d


def sin_clave(ruta: list[str | int]) -> dict[str, Any]:
    d = copy.deepcopy(empresa_json())
    nodo: Any = d
    for k in ruta[:-1]:
        nodo = nodo[k]
    del nodo[ruta[-1]]
    return d


TAM = ["programas", 0, "tamanos", 0]
INVALIDOS: dict[str, dict[str, Any]] = {
    "verificado sin URL": sin_clave(["tope_operador", "url"]),
    "verificado sin extracto": sin_clave(["tope_operador", "extracto"]),
    "verificado sin fecha": sin_clave(["tope_operador", "fecha"]),
    "verificado sin valor": cambiar(["tope_operador", "valor"], None),
    "extracto vacío": cambiar(["tope_operador", "extracto"], ""),
    "extracto larguísimo": cambiar(["tope_operador", "extracto"], "x" * 1000),
    "fecha mal escrita": cambiar(["tope_operador", "fecha"], "16/11/2026"),
    "fecha imposible": cambiar(["tope_operador", "fecha"], "2026-02-30"),
    "sin verificar con valor": cambiar(["max_cuentas_retos", "valor"], 0),
    "sin verificar sin URL": sin_clave(["max_cuentas_retos", "url"]),
    "no aplica con valor": cambiar(["programas", 0, "ea", "codigo_fuente", "valor"], True),
    "URL que no es URL": cambiar(["tope_operador", "url"], "la web"),
    "correo sin fecha": cambiar(["tope_operador", "url"], "correo de soporte"),
    "verificado fuera de dominios": cambiar(["tope_operador", "url"], "https://afiliado.example/x"),
    "estado desconocido": cambiar(["tope_operador", "estado"], "quizá"),
    "precio distinto de la tarifa": cambiar([*TAM, "precio", "valor"], 249.0),
    "capital distinto": cambiar([*TAM, "capital"], 50_000.0),
    "perfil vacío sin aproximaciones": cambiar(["programas", 0, "aproximaciones"], []),
    "perfil con tarifa y precio sin verificar": cambiar(
        [*TAM, "precio"], sin_ver()
    ),  # la tarifa del perfil es 199,99: no se inventa un precio
    "tamaño repetido": cambiar(
        ["programas", 0, "tamanos", 1], {"capital": 25_000.0, "precio": sin_ver(), "perfil": None}
    ),
    "programa repetido": cambiar(["programas"], [programa_json(), programa_json()]),
    "sin programas": cambiar(["programas"], []),
    "sin dominios": cambiar(["dominios_oficiales"], []),
    "dominio con esquema": cambiar(["dominios_oficiales"], ["https://ficticia-capital.example"]),
    "moneda en minúsculas": cambiar(["moneda"], "usd"),
    "campo extra en la empresa": cambiar(["inventado"], 1),
    "campo extra en un dato": cambiar(["tope_operador", "inventado"], 1),
    "campo extra en el perfil": cambiar([*TAM, "perfil", "inventado"], 1),
}


@pytest.mark.parametrize("caso", list(INVALIDOS))
def test_perfil_invalido(caso: str) -> None:
    d = INVALIDOS[caso]
    if caso == "programa repetido":
        d["programas"][0]["aproximaciones"] = ["x"]
        d["programas"][1]["aproximaciones"] = ["x"]
    with pytest.raises(ValidationError):
        validar(d)


def test_correo_de_soporte_vale_como_verificado_y_sin_verificar() -> None:
    d = cambiar(["max_cuentas_retos"], {**sin_ver(), "url": "correo de soporte, 2026-11-15"})
    assert validar(d).max_cuentas_retos.estado == "sin_verificar"
    d = cambiar(["tope_operador", "url"], "correo de soporte, 2026-11-15")
    assert validar(d).tope_operador.estado == "verificado"


def test_sin_verificar_no_es_un_cero() -> None:
    e = validar(empresa_json())
    assert e.max_cuentas_retos.valor is None
    with pytest.raises(ValidationError):
        Dato[int].model_validate({"estado": "sin_verificar", "valor": 0, "url": URL})


def test_subdominio_oficial_vale() -> None:
    d = cambiar(["tope_operador", "url"], "https://help.ficticia-capital.example/a")
    assert validar(d).tope_operador.estado == "verificado"


def test_el_ejemplo_no_es_modificable() -> None:
    e = validar(empresa_json())
    with pytest.raises(ValidationError):
        e.nombre = "otra"  # type: ignore[misc]


# --- 2. los JSON reales de docs/fondeo/empresas/ ----------------------------------------------


def test_los_json_de_empresas_validan() -> None:
    # La carpeta puede no existir o estar vacía todavía (se llena en la fase 16, F1).
    if not EMPRESAS.is_dir():
        assert validar_carpeta(EMPRESAS) == {}
        return
    empresas = validar_carpeta(EMPRESAS)
    for nombre, e in empresas.items():
        assert isinstance(e, PerfilEmpresa), nombre
    if LISTA_APROBADA is not None:  # al cerrar la fase
        assert set(empresas) == LISTA_APROBADA


def test_validar_carpeta_junta_los_errores(tmp_path: Path) -> None:
    (tmp_path / "buena.json").write_text(json.dumps(empresa_json()), encoding="utf-8")
    (tmp_path / "mala.json").write_text(json.dumps(INVALIDOS["fecha mal escrita"]), "utf-8")
    (tmp_path / "README.md").write_text("no es una empresa", encoding="utf-8")
    with pytest.raises(ErrorEmpresa, match=r"mala\.json"):
        validar_carpeta(tmp_path)
    (tmp_path / "mala.json").unlink()
    assert list(validar_carpeta(tmp_path)) == ["buena"]


def test_cargar_empresa(tmp_path: Path) -> None:
    ruta = tmp_path / "ficticia.json"
    ruta.write_text(json.dumps(empresa_json(), ensure_ascii=False), encoding="utf-8")
    assert cargar_empresa(ruta) == validar(empresa_json())


# --- 3. huellas fijas ---------------------------------------------------------------------------


@pytest.mark.parametrize("fichero", list(HUELLAS_PERFILES))
def test_huella_de_los_perfiles_actuales(fichero: str) -> None:
    datos = json.loads((FONDEO / fichero).read_text(encoding="utf-8"))
    perfil = PerfilProp.model_validate(datos)
    assert sha256_canonico(perfil.model_dump()) == HUELLAS_PERFILES[fichero]


def test_huella_del_esquema_de_perfil_prop() -> None:
    assert sha256_canonico(PerfilProp.model_json_schema()) == HUELLA_ESQUEMA


# --- 4. un PerfilProp dentro de un PerfilEmpresa --------------------------------------------------


def test_perfil_dentro_de_empresa_da_el_mismo_dump() -> None:
    crudo = json.loads((FONDEO / "perfiles/the5ers-high-stakes-100k.json").read_text("utf-8"))
    d = empresa_json()
    d["programas"][0]["tamanos"] = [
        {"capital": crudo["capital"], "precio": ver(crudo["tarifa"]), "perfil": crudo}
    ]
    d["programas"][0]["aproximaciones"] = []
    dentro = validar(d).programas[0].tamanos[0].perfil
    assert dentro is not None
    assert dentro.model_dump() == PerfilProp.model_validate(crudo).model_dump()
    assert (
        sha256_canonico(dentro.model_dump())
        == HUELLAS_PERFILES["perfiles/the5ers-high-stakes-100k.json"]
    )
    # y tras pasar por JSON
    de_nuevo = PerfilEmpresa.model_validate_json(validar(d).model_dump_json())
    assert de_nuevo.programas[0].tamanos[0].perfil == dentro


# --- 5. perfil_prop -----------------------------------------------------------------------------


def test_perfil_prop_devuelve_el_del_tamano() -> None:
    e = validar(empresa_json())
    p = perfil_prop(e, "Reto 2 fases", 25_000.0)
    assert p.model_dump() == PerfilProp.model_validate(perfil_json()).model_dump()
    assert p.tarifa == 199.99


def test_perfil_prop_tamano_o_programa_inexistente() -> None:
    e = validar(empresa_json())
    with pytest.raises(ErrorEmpresa, match="tamaño"):
        perfil_prop(e, "Reto 2 fases", 5_000.0)
    with pytest.raises(ErrorEmpresa, match="programa"):
        perfil_prop(e, "No existe", 25_000.0)


def test_perfil_prop_con_perfil_vacio() -> None:
    e = validar(empresa_json())
    with pytest.raises(ErrorEmpresa, match="no tiene perfil"):
        perfil_prop(e, "Reto 2 fases", 100_000.0)


def test_perfil_prop_con_precio_sin_verificar() -> None:
    d = empresa_json()
    d["programas"][0]["tamanos"][0] = {
        "capital": 25_000.0,
        "precio": sin_ver(),
        "perfil": perfil_json(tarifa=0.0),
    }
    e = validar(d)  # el perfil existe, con tarifa 0: nunca un precio inventado
    with pytest.raises(ErrorEmpresa, match="sin verificar"):
        perfil_prop(e, "Reto 2 fases", 25_000.0)


def test_un_programa_puede_no_tener_tamanos_y_las_cuentas_pueden_no_tener_limite() -> None:
    """Si no se leyó ningún tamaño, la lista va vacía (no se inventa uno); y «sin límite de
    cuentas» es una respuesta real, no un dato sin verificar."""
    d = empresa_json()
    d["programas"][0]["tamanos"] = []
    d["max_cuentas_fondeadas"] = {**d["max_cuentas_fondeadas"], "valor": "sin_limite"}
    e = validar(d)
    assert e.programas[0].tamanos == [] and e.max_cuentas_fondeadas.valor == "sin_limite"
