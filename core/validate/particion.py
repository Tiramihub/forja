"""Capa 1 de la suite (§9): partición temporal en tiempo de calendario.

El holdout es el 20 % final del activo, con el corte ya fijado en el registro (ADR-0003,
ADR-0015). El tramo anterior se parte en entrenamiento (el primer 75 %) y prueba (el 25 %
restante): 60/20/20 del total. Una barra base solo entra en un tramo si termina dentro de
él, así que ningún tramo ve minutos del siguiente.
"""

from dataclasses import dataclass

import numpy as np
import pyarrow as pa

FRACCION_IS = 0.75


@dataclass(frozen=True)
class Particion:
    desde: int  # ns UTC
    corte_is: int  # fin del entrenamiento, inicio de la prueba
    corte: int  # inicio del holdout

    @classmethod
    def calcular(cls, desde_ns: int, corte_ns: int, fraccion_is: float = FRACCION_IS) -> Particion:
        if corte_ns <= desde_ns:
            raise ValueError("el corte del holdout es anterior a los datos")
        return cls(desde_ns, desde_ns + int((corte_ns - desde_ns) * fraccion_is), corte_ns)

    @property
    def is_(self) -> tuple[int, int]:
        return self.desde, self.corte_is

    @property
    def oos(self) -> tuple[int, int]:
        return self.corte_is, self.corte


def recortar(tabla: pa.Table, desde_ns: int, hasta_ns: int, paso_ns: int) -> pa.Table:
    """Las barras base que empiezan en `desde_ns` o después y terminan en `hasta_ns` o antes."""
    ts = tabla.column("ts").to_numpy()
    sel = (ts >= desde_ns) & (ts + paso_ns <= hasta_ns)
    return tabla.filter(pa.array(np.asarray(sel)))
