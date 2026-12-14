"""Unifica las fuentes crudas y normaliza nombres y notas.

* Si un periodo existe como página capturada (HTML) y como exportación (.xls),
  se usa el HTML porque incluye los enlaces a los informes.
* Las clasificadoras se identifican por palabras clave (sus nombres cambian entre años:
  p. ej. Equilibrium pasó a ser Moody's Local). `data/ref/aliases_clasificadoras.csv`
  permite corregir casos no previstos.
* Las entidades solo se unen mediante `data/ref/aliases_entidades.csv`, revisado a mano.
  `propuestas_alias()` sugiere candidatos, pero nunca los aplica sola.
"""
from __future__ import annotations

import csv
import difflib
import re
import unicodedata
from pathlib import Path

import pandas as pd

from . import escalas, parse
from .config import RAW_HTML, RAW_XLS, REF

CLASIFICADORAS = {
    # código: (nombre corto, palabras clave en el encabezado de la SBS)
    "apoyo": ("Apoyo & Asociados", ("APOYO",)),
    "class": ("Class & Asociados", ("CLASS",)),
    "jcr": ("JCR Latino América", ("JCR",)),
    "microrate": ("MicroRate", ("MICRORATE",)),
    "moodys": ("Moody's Local", ("MOODY", "EQUILIBRIUM")),
    "pcr": ("PCR", ("PCR", "PACIFIC CREDIT")),
}


def sin_acentos(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c))


def clave(texto: str) -> str:
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", sin_acentos(texto).upper()).split())


def slug(texto: str) -> str:
    return clave(texto).lower().replace(" ", "-")


def _leer_alias(nombre: str) -> dict[str, str]:
    ruta = REF / nombre
    if not ruta.exists():
        return {}
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        return {clave(r["alias"]): r["canonico"].strip() for r in csv.DictReader(f) if r.get("alias")}


def codigo_clasificadora(encabezado: str, alias: dict[str, str] | None = None) -> str:
    k = clave(encabezado)
    if alias and k in alias:
        return alias[k]
    for codigo, (_, palabras) in CLASIFICADORAS.items():
        if any(p in k for p in palabras):
            return codigo
    return slug(encabezado)  # clasificadora nueva: se conserva con su propio código


def fuentes_crudas(html_dir: Path = RAW_HTML, xls_dir: Path = RAW_XLS) -> dict[str, Path]:
    fuentes: dict[str, Path] = {}
    for ruta in sorted(xls_dir.glob("*.xls")):
        m = re.search(r"(\d{4}0[12])", ruta.stem)
        if m:
            fuentes[m.group(1)] = ruta
    for ruta in sorted(html_dir.glob("*.html")):
        m = re.search(r"(\d{4}0[12])", ruta.stem)
        if m:
            fuentes[m.group(1)] = ruta  # el HTML reemplaza a la exportación
    return dict(sorted(fuentes.items()))


def cargar(html_dir: Path = RAW_HTML, xls_dir: Path = RAW_XLS) -> pd.DataFrame:
    filas: list[dict] = []
    for _, ruta in fuentes_crudas(html_dir, xls_dir).items():
        filas.extend(parse.leer_archivo(ruta))
    if not filas:
        raise FileNotFoundError("No hay fuentes en data/raw/html ni data/raw/xls")
    return normalizar(pd.DataFrame(filas))


def normalizar(df: pd.DataFrame) -> pd.DataFrame:
    alias_ecr = _leer_alias("aliases_clasificadoras.csv")
    alias_ent = _leer_alias("aliases_entidades.csv")
    df = df.copy()
    df["clasificadora_original"] = df["clasificadora"]
    df["ecr"] = df["clasificadora"].map(lambda c: codigo_clasificadora(c, alias_ecr))
    df["ecr_nombre"] = df["ecr"].map(lambda c: CLASIFICADORAS.get(c, (c,))[0])
    df["entidad_original"] = df["entidad"]
    df["entidad"] = df["entidad"].map(lambda e: alias_ent.get(clave(e), " ".join(e.split())))
    df["entidad_id"] = df["entidad"].map(slug)

    notas = df["nota_original"].map(escalas.interpretar)
    df["nota"] = notas.map(lambda n: n.canonica)
    df["rango"] = notas.map(lambda n: n.rango).astype("Int64")
    df["letra"] = notas.map(lambda n: n.letra)
    df["especial"] = notas.map(lambda n: n.especial)

    # Tipo de entidad vigente: el del periodo más reciente en que aparece.
    ultimo = df.sort_values("periodo").groupby("entidad_id")["tipo_entidad"].last()
    df["tipo_actual"] = df["entidad_id"].map(ultimo)

    dup = df.duplicated(["periodo", "entidad_id", "ecr"], keep=False)
    if dup.any():
        ejemplos = df.loc[dup, ["periodo", "entidad_original", "clasificadora_original"]].head(10)
        raise ValueError(f"Un alias une dos registros del mismo periodo y clasificadora:\n{ejemplos}")
    return df.sort_values(["entidad_id", "ecr", "periodo"]).reset_index(drop=True)


def propuestas_alias(df: pd.DataFrame, umbral: float = 0.8) -> pd.DataFrame:
    """Pares de nombres con periodos que no se solapan y nombres parecidos: candidatos a revisar."""
    rangos = df.groupby("entidad_original").agg(
        tipo=("tipo_entidad", "last"), desde=("periodo", "min"), hasta=("periodo", "max"),
        periodos=("periodo", "nunique"))
    nombres = list(rangos.index)
    propuestas = []
    for i, a in enumerate(nombres):
        for b in nombres[i + 1:]:
            ra, rb = rangos.loc[a], rangos.loc[b]
            if ra.tipo != rb.tipo:
                continue
            solapan = not (ra.hasta < rb.desde or rb.hasta < ra.desde)
            if solapan:
                continue
            sim = difflib.SequenceMatcher(None, clave(a), clave(b)).ratio()
            if sim >= umbral:
                viejo, nuevo = (a, b) if ra.hasta < rb.desde else (b, a)
                propuestas.append(dict(alias=viejo, canonico=nuevo, similitud=round(sim, 3),
                                       tipo=ra.tipo, hasta_alias=rangos.loc[viejo].hasta,
                                       desde_canonico=rangos.loc[nuevo].desde))
    return pd.DataFrame(propuestas).sort_values("similitud", ascending=False) if propuestas else pd.DataFrame()
