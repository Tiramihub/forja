"""Tipos de puerto del grafo y su compatibilidad (regla G05)."""

from enum import StrEnum


class TipoPuerto(StrEnum):
    SERIE = "serie"  # serie numérica por barra
    SENAL = "senal"  # booleana por barra
    EVENTO = "evento"  # pulso: True solo en la barra en que ocurre
    PRECIO = "precio"  # serie numérica en unidades de precio; subtipo de SERIE
    TAMANO = "tamano"  # lotes
    ENTERO = "entero"
    ORDEN = "orden"  # une salidas y riesgo a su orden


def compatible(*, salida: TipoPuerto, entrada: TipoPuerto) -> bool:
    """Si una salida de tipo `salida` puede conectarse a una entrada de tipo `entrada`.

    - Igual con igual.
    - SENAL y EVENTO se convierten en los dos sentidos.
    - PRECIO es un subtipo de SERIE: una entrada SERIE admite PRECIO, pero una entrada
      PRECIO solo admite PRECIO (un oscilador nunca alimenta un precio de stop).
    - El resto, exacto.
    """
    if salida is entrada:
        return True
    if {salida, entrada} == {TipoPuerto.SENAL, TipoPuerto.EVENTO}:
        return True
    return entrada is TipoPuerto.SERIE and salida is TipoPuerto.PRECIO
