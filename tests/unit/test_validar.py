"""`forja validar` y `forja examen` (capas 1-10): el flujo con el almacén, el reporte, el
examen de un solo uso y que ninguna capa 1-8 lee el holdout."""

import json
from pathlib import Path
from typing import Any

import pyarrow as pa
import pytest

from cli.main import main
from core.data.almacen import Almacen
from core.flujos.backtest import a_ns
from core.flujos.validar import examinar_en_almacen, resumen, validar_en_almacen
from core.trials.registro import FamiliaVetada, HoldoutYaAbierto, Registro
from core.validate.config import ConfigValidacion
from core.validate.examen import ExamenNoPermitido
from core.validate.sensibilidad import con_valores
from core.validate.sinteticas import Ventaja, serie_sintetica
from core.validate.suite import validar
from tests.calibration import estrategias as e
from tests.unit.test_backtest_cli import entorno  # noqa: F401  (fixture)

CFG = ConfigValidacion.rapida()
# Los mismos tamaños pequeños, pero sin la marca de reducida: el examen rechaza las rápidas.
CFG_EXAMEN = CFG.model_copy(update={"reducida": False})
FICHAS = {"SINT": e.ficha_sintetica()}
VENTAJA = Ventaja(hora=10, barras=4, delta=0.0008)  # 4 veces el coste


def con_ventaja(semilla: int = 8, anios: int = 10) -> Any:
    return serie_sintetica(dias=anios * 260, semilla=semilla, vol_diaria=0.005, ventaja=VENTAJA)


def almacen_con(tmp_path: Path, tabla: Any) -> Almacen:
    a = Almacen(tmp_path / "almacen")
    a.escribir({("SINT", "H1"): tabla}, fuente="dukascopy")
    return a


def test_validar_y_examen(tmp_path: Path) -> None:
    almacen = almacen_con(tmp_path, con_ventaja())
    cfg = CFG_EXAMEN.model_copy(update={"cementerio": True})
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        v = validar_en_almacen(
            e.ventaja(), "SINT", "H1", almacen=almacen, registro=reg, config=cfg, fichas=FICHAS
        )
        assert v.veredicto in ("moderado", "robusto"), v.informe.explicacion
        assert v.informe.preveredicto and reg.aperturas("SINT") == 0  # el holdout sigue cerrado
        for f in ("informe.json", "reporte.html", "estrategia.json", "manifest.json"):
            assert (v.carpeta / f).exists(), f
        datos = json.loads((v.carpeta / "informe.json").read_text(encoding="utf-8"))
        assert [c["clave"] for c in datos["capas"]][:2] == ["embudo", "beta"]
        assert all(c["estado"] != "no_evaluada" for c in datos["capas"])
        assert len(datos["cementerio"]) == len(v.informe.optimizacion.resultado.evaluados)  # type: ignore[union-attr]
        assert sum(c["elegida"] for c in datos["cementerio"]) == 1
        html = (v.carpeta / "reporte.html").read_text(encoding="utf-8")
        assert "preveredicto" in html and "datos pasados" in html
        # El cementerio se mide sin elegir: no suma a la N.
        fila = reg._con.execute(
            "SELECT count(*), sum(cuenta_seleccion) FROM prueba WHERE tramo = 'oos'"
        ).fetchone()
        assert fila[0] > 0 and fila[1] == 0

        ex = examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS)
        r = ex.resultado
        assert r.pasa and r.veredicto == v.veredicto and r.aperturas == 1 and not r.gastado
        assert r.dsr.n_efectiva == v.informe.dsr.n_efectiva + 1  # type: ignore[union-attr]
        assert (v.carpeta / "examen.json").exists()
        assert reg.aperturas("SINT") == 1
        assert reg.apertura(r.apertura_id)["veredicto"] == v.veredicto
        # De un solo uso.
        with pytest.raises(HoldoutYaAbierto):
            examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS)


def test_un_examen_cortado_no_gasta_el_holdout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Si el backtest del examen falla, el holdout sigue sin abrir; y si una apertura de la misma
    combinación quedó sin veredicto (un examen cortado), se completa esa en vez de abrir otra.
    La carpeta puede venir relativa al directorio de trabajo."""
    import core.validate.examen as ex_mod
    from core.graph.hash import hash_familia, hash_logica
    from core.graph.migrar import cargar_fichero

    almacen = almacen_con(tmp_path, con_ventaja())
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        v = validar_en_almacen(
            e.ventaja(), "SINT", "H1", almacen=almacen, registro=reg, config=CFG_EXAMEN,
            fichas=FICHAS,
        )  # fmt: skip
        assert v.veredicto in ("moderado", "robusto"), v.informe.explicacion
        original = ex_mod.ejecutar

        def roto(*a: Any, **k: Any) -> Any:
            raise RuntimeError("el motor se cayó")

        monkeypatch.setattr(ex_mod, "ejecutar", roto)
        with pytest.raises(RuntimeError):
            examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS)
        assert reg.aperturas("SINT") == 0
        monkeypatch.setattr(ex_mod, "ejecutar", original)

        g = cargar_fichero(v.carpeta / "estrategia.json")
        reg.abrir_holdout("SINT", "H1", hash_logica(g), familia=hash_familia(g))  # a medias
        monkeypatch.chdir(almacen.raiz)
        ex = examinar_en_almacen(
            v.carpeta.relative_to(almacen.raiz), almacen=almacen, registro=reg, fichas=FICHAS
        )
        assert ex.resultado.aperturas == 1 and reg.aperturas("SINT") == 1
        assert [a["veredicto"] for a in reg.aperturas_de("SINT")] == [ex.resultado.veredicto]
        with pytest.raises(HoldoutYaAbierto):
            examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS)


def _empalme(antes: Any, despues: Any, corte: int) -> Any:
    """`antes` hasta el corte y `despues` desde él, reescalada para que empalme."""
    ts = antes.column("ts").to_numpy()
    a = antes.filter(pa.array(ts < corte))
    b = despues.filter(pa.array(ts >= corte))
    k = a.column("close")[-1].as_py() / b.column("open")[0].as_py()
    cols = {"ts": b.column("ts")}
    for c in b.column_names:
        if c != "ts":
            x = b.column(c).to_numpy()
            cols[c] = pa.array(x * k if c != "tick_volume" else x)
    return pa.concat_tables([a, pa.table(cols).select(a.column_names).cast(a.schema)])


def test_holdout_sin_ventaja_rechaza_en_el_examen(tmp_path: Path) -> None:
    base = con_ventaja()
    ts = base.column("ts").to_numpy()
    corte = int(ts[0] + (ts[-1] - ts[0]) * 0.8)
    tabla = _empalme(base, serie_sintetica(dias=10 * 260, semilla=99, vol_diaria=0.005), corte)
    almacen = almacen_con(tmp_path, tabla)
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        v = validar_en_almacen(
            e.ventaja(), "SINT", "H1", almacen=almacen, registro=reg, config=CFG_EXAMEN,
            fichas=FICHAS,
        )  # fmt: skip
        # El holdout (el 20 % final) cae dentro del tramo sin ventaja.
        assert a_ns(reg.corte("SINT") or "") >= corte
        assert v.veredicto in ("moderado", "robusto"), v.informe.explicacion
        r = examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS).resultado
        assert not r.pasa and r.veredicto == "rechazado" and "holdout" in r.motivos
        assert "no se reoptimiza" in r.explicacion
        # Una hermana de la familia (otro stop fijo: otra estrategia, la misma familia) ya no
        # puede examinarse en este activo: sería reoptimizar con el holdout a la vista.
        otro_stop = {"stop_largo.distancia": 2.5, "stop_corto.distancia": 2.5}
        hermana = validar_en_almacen(
            con_valores(e.ventaja(), otro_stop), "SINT", "H1", almacen=almacen, registro=reg,
            config=CFG_EXAMEN, fichas=FICHAS,
        )  # fmt: skip
        if hermana.veredicto != "rechazado":
            with pytest.raises(FamiliaVetada):
                examinar_en_almacen(hermana.carpeta, almacen=almacen, registro=reg, fichas=FICHAS)


def test_no_se_examina_una_rechazada(tmp_path: Path) -> None:
    almacen = almacen_con(tmp_path, serie_sintetica(dias=4 * 260, semilla=5))
    with Registro(almacen.raiz / "forja.sqlite") as reg:
        v = validar_en_almacen(
            e.azar(1, "ambos"),
            "SINT",
            "H1",
            almacen=almacen,
            registro=reg,
            config=CFG,
            fichas=FICHAS,
        )
        assert v.veredicto == "rechazado"
        with pytest.raises(ExamenNoPermitido):
            examinar_en_almacen(v.carpeta, almacen=almacen, registro=reg, fichas=FICHAS)
        assert reg.aperturas("SINT") == 0


def test_ninguna_capa_lee_el_holdout(tmp_path: Path) -> None:
    """Con los precios del holdout cambiados por completo, la validación da lo mismo."""
    base = con_ventaja(anios=6)
    ts = base.column("ts").to_numpy()
    otra = _empalme(base, serie_sintetica(dias=6 * 260, semilla=50), int(ts[int(len(ts) * 0.85)]))
    resultados = []
    for i, t in enumerate((base, otra)):
        with Registro(tmp_path / f"r{i}" / "forja.sqlite") as reg:
            inf = validar(
                e.ventaja(),
                t,
                simbolo="SINT",
                ficha=e.ficha_sintetica(),
                tf_base="H1",
                tf="H1",
                registro=reg,
                config=CFG,
            )
            d = resumen(inf)
            resultados.append((d["veredicto"], d["tramos"], d["dsr"], d["capas"]))
    assert resultados[0] == resultados[1]
    # Y llega hasta el final: todas las capas se evalúan.
    assert all(c["estado"] != "no_evaluada" for c in resultados[0][3])


def test_validar_y_examen_por_cli(
    entorno: Path,  # noqa: F811
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = ["validar", "cruce.json", "--data", "XAUUSD", "--tf", "H1", "--rapida"]
    assert main([*args, "--procesos", "1"]) == 0
    salida = capsys.readouterr().out
    assert "Preveredicto:" in salida and "holdout" in salida.lower()
    assert "Configuración reducida" in salida
    carpeta = next((entorno / "almacen" / "resultados").glob("validacion-*"))
    datos = json.loads((carpeta / "informe.json").read_text(encoding="utf-8"))
    # Con --rapida (o rechazada) no se gasta el holdout.
    assert datos["config"]["reducida"]
    # `forja validar` mide con lotes exactos por defecto (fase 14, ADR-0060).
    assert datos["motor"]["lotes"] == "exactos"
    assert main(["examen", str(carpeta)]) == 1
    assert "holdout" in capsys.readouterr().err
    assert main(["examen", str(entorno)]) == 2
    assert main(["validar", "no.json", "--data", "XAUUSD"]) == 2
