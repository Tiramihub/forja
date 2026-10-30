"""Espacio de búsqueda: los parámetros optimizables del grafo y su rejilla (§5, §8).

Una combinación es una tupla de índices, uno por dimensión. Las dimensiones van ordenadas
por `nodo.param`, así que la misma estrategia da siempre el mismo espacio.
"""

from dataclasses import dataclass

from core.graph.catalogo import CATALOGO, Catalogo
from core.graph.esquema import Grafo, ParamNumerico, ParamOpcion

Valor = int | float | str
Indice = tuple[int, ...]

# Los valores de la rejilla se redondean a tantos decimales: min + k·paso con pasos como
# 0,1 da 0,30000000000000004, que no es el número que escribiría una persona.
DECIMALES = 10


@dataclass(frozen=True)
class Dimension:
    nodo: str
    param: str
    valores: tuple[Valor, ...]
    numerica: bool

    @property
    def clave(self) -> str:
        return f"{self.nodo}.{self.param}"


@dataclass(frozen=True)
class Espacio:
    dims: tuple[Dimension, ...]
    actual: Indice  # la combinación que trae el grafo

    @classmethod
    def desde_grafo(cls, grafo: Grafo, catalogo: Catalogo = CATALOGO) -> Espacio:
        dims: list[Dimension] = []
        for n in grafo.nodos:
            tipo = catalogo.obtener(n.tipo)
            for nombre, p in n.params.items():
                if not getattr(p, "optimizable", False):
                    continue
                if isinstance(p, ParamOpcion):
                    valores: tuple[Valor, ...] = tuple(p.candidatos or ())
                    dims.append(Dimension(n.id, nombre, valores, numerica=False))
                else:
                    assert isinstance(p, ParamNumerico)
                    assert p.min is not None and p.max is not None and p.paso is not None
                    entero = tipo.params[nombre].tipo == "int"
                    pasos = round((p.max - p.min) / p.paso)
                    vals = [round(p.min + k * p.paso, DECIMALES) for k in range(pasos + 1)]
                    valores = tuple(int(v) if entero else float(v) for v in vals)
                    dims.append(Dimension(n.id, nombre, valores, numerica=True))
        dims.sort(key=lambda d: d.clave)
        valores_grafo = {(n.id, k): p.valor for n in grafo.nodos for k, p in n.params.items()}
        actual = tuple(cls._indice_de(d, valores_grafo[(d.nodo, d.param)]) for d in dims)
        return cls(tuple(dims), actual)

    @staticmethod
    def _indice_de(d: Dimension, valor: Valor) -> int:
        if not d.numerica:
            return d.valores.index(valor)
        return min(range(len(d.valores)), key=lambda i: abs(float(d.valores[i]) - float(valor)))

    @property
    def tamano(self) -> int:
        t = 1
        for d in self.dims:
            t *= len(d.valores)
        return t

    def comprobar(self, idx: Indice) -> None:
        if len(idx) != len(self.dims) or any(
            not 0 <= i < len(d.valores) for i, d in zip(idx, self.dims, strict=False)
        ):
            raise ValueError(f"la combinación {idx} no está en el espacio")

    def valores(self, idx: Indice) -> dict[str, Valor]:
        self.comprobar(idx)
        return {d.clave: d.valores[i] for i, d in zip(idx, self.dims, strict=True)}

    def aplicar(self, grafo: Grafo, idx: Indice) -> Grafo:
        """El grafo con los valores de la combinación (los rangos no cambian)."""
        nuevos = {
            (d.nodo, d.param): v for d, v in zip(self.dims, self.valores(idx).values(), strict=True)
        }
        nodos = []
        for n in grafo.nodos:
            params = {
                k: p.model_copy(update={"valor": nuevos[(n.id, k)]}) if (n.id, k) in nuevos else p
                for k, p in n.params.items()
            }
            nodos.append(n.model_copy(update={"params": params}))
        return grafo.model_copy(update={"nodos": nodos})
