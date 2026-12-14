"""Escala ordinal de las categorías de riesgo.

La Resolución SBS N° 18400-2010 fija para empresas del sistema financiero y de seguros
categorías de fortaleza financiera A, B, C, D y E, con modificadores "+" y "-".
Se mapean a un rango numérico (mayor = menor riesgo) para que la serie de tiempo
tenga un eje con sentido. Valores no reconocidos (p. ej. RET = clasificación retirada)
se marcan como especiales y nunca reciben un rango inventado.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

LETRAS = "ABCDE"
MODIFICADORES = ["+", "", "-"]

# A+ = 15 … E- = 1
ESCALA: list[str] = [f"{l}{m}" for l in LETRAS for m in MODIFICADORES]
RANGO: dict[str, int] = {nota: len(ESCALA) - i for i, nota in enumerate(ESCALA)}

ESPECIALES = {
    "RET": "Clasificación retirada",
    "NC": "No clasificada",
    "SC": "Sin clasificación",
    "EP": "En proceso",
}

# Agrupación de lectura (no es una equivalencia oficial de grado de inversión).
GRUPOS = {
    "A": "Muy alta fortaleza",
    "B": "Buena fortaleza",
    "C": "Fortaleza aceptable",
    "D": "Fortaleza débil",
    "E": "Muy débil / sin información suficiente",
}

_NOTA = re.compile(r"^([A-E])\s*([+-]?)(?:\s*\(?\s*PE\s*\)?|\.PE)?$")


@dataclass(frozen=True)
class Nota:
    original: str
    canonica: str
    rango: int | None
    especial: str  # descripción si no es una categoría ordinal; "" si lo es
    letra: str

    @property
    def ordinal(self) -> bool:
        return self.rango is not None


def interpretar(original: str) -> Nota:
    limpio = " ".join(original.upper().replace("−", "-").replace("–", "-").split())
    if limpio in ESPECIALES:
        return Nota(original, limpio, None, ESPECIALES[limpio], "")
    m = _NOTA.match(limpio)
    if m:
        canonica = m.group(1) + m.group(2)
        return Nota(original, canonica, RANGO[canonica], "", m.group(1))
    return Nota(original, limpio, None, "Valor no reconocido", "")


def escalones(desde: str, hasta: str) -> int | None:
    """Diferencia en escalones (positivo = mejora). None si alguna nota no es ordinal."""
    a, b = interpretar(desde), interpretar(hasta)
    if a.rango is None or b.rango is None:
        return None
    return b.rango - a.rango
