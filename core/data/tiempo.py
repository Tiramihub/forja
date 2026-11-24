"""Calendario del bróker: día de negociación con cierre configurable y horario de verano.

El día del bróker cierra a `cierre` en la zona `zona` (por defecto, 17:00 de Nueva York,
§4). La "hora del bróker" es la hora local desplazada para que ese cierre caiga a las
00:00: con 17:00 NY es NY+7, como el servidor de un bróker EET-NY (nota 86).
"""

from dataclasses import dataclass

import numpy as np
import polars as pl

# 0 = lunes, como `dia_semana` de las series.
DIAS_SEMANA = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")

DIA_NS = 86_400 * 10**9


@dataclass(frozen=True)
class Calendario:
    zona: str = "America/New_York"
    cierre: str = "17:00"
    # El mercado cotiza también el sábado y el domingo (el cripto; ADR-0067, fase 21): el remuestreo
    # no los quita. Opcional y explícito: por defecto, como siempre, se quitan.
    siete_dias: bool = False

    @property
    def desplazamiento_ns(self) -> int:
        h, m = (int(x) for x in self.cierre.split(":"))
        return (DIA_NS - (h * 3600 + m * 60) * 10**9) % DIA_NS

    def local(self, ts_ns: np.ndarray) -> np.ndarray:
        """ns UTC -> ns de reloj local (sin zona), respetando el horario de verano."""
        s = pl.Series(np.asarray(ts_ns, dtype=np.int64)).cast(pl.Datetime("ns", "UTC"))
        local = s.dt.convert_time_zone(self.zona).dt.replace_time_zone(None)
        resultado: np.ndarray = local.cast(pl.Int64).to_numpy()
        return resultado

    def broker(self, ts_ns: np.ndarray) -> np.ndarray:
        """ns UTC -> ns de reloj del bróker (el día cierra a las 00:00 de este reloj)."""
        return self.local(ts_ns) + self.desplazamiento_ns

    def dia(self, ts_ns: np.ndarray) -> np.ndarray:
        """Día del bróker de cada instante (días desde 1970-01-01)."""
        dia: np.ndarray = np.floor_divide(self.broker(ts_ns), DIA_NS)
        return dia

    def dia_semana(self, ts_ns: np.ndarray) -> np.ndarray:
        """Día de la semana del bróker: 0 = lunes ... 6 = domingo."""
        return (self.dia(ts_ns) + 3) % 7  # 1970-01-01 fue jueves

    def fin_de_semana(self, ts_ns: np.ndarray) -> np.ndarray:
        """Las barras que quita el remuestreo: sábado y domingo del bróker, salvo `siete_dias`."""
        if self.siete_dias:
            return np.zeros(len(np.asarray(ts_ns)), bool)
        return np.asarray(self.dia_semana(ts_ns) >= 5)
