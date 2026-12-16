"""Panel entidad × clasificadora × semestre, con variables que se conocían en cada corte.

Regla de tiempo. En el corte t (marzo o septiembre) se conocen:
  * las notas publicadas en el informe t y en los anteriores;
  * los indicadores financieros de hasta t - REZAGO_MESES (la SBS los publica unas 6-8 semanas después).
El objetivo es la nota de la MISMA clasificadora en t + HORIZONTE semestres.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from collector.analytics import cambios
from collector.config import PROCESSED
from collector.indicadores import RATIOS

HORIZONTE = 2      # semestres = 12 meses
REZAGO_MESES = 2   # marzo -> enero; septiembre -> julio
TIPOS = {"Banco": "Bancos", "Financiera": "Financieras",
         "Caja Municipal de Ahorro y Crédito": "Cajas municipales",
         "Caja Rural de Ahorro y Crédito": "Cajas rurales"}
CLASES = ["baja", "mantiene", "sube"]
LETRAS4 = ["A", "B", "C", "D/E"]
LOG = ["apalancamiento", "provisiones", "liquidez_mn", "liquidez_me", "gastos_margen"]  # muy asimétricas
PASOS, SALTO = 8, 3  # secuencia de la GRU: 8 trimestres

FAMILIAS = {  # para la ablación y la importancia
    "Nota actual": ["rango"],
    "Historial de la nota": ["d_rango_6m", "d_rango_12m", "sem_sin_cambio", "bajas_3a", "subidas_3a", "antiguedad"],
    "Otras clasificadoras": ["brecha_ecr", "n_ecr", "mov_otras"],
}


def num_mes(m: str) -> int:
    return int(m[:4]) * 12 + int(m[5:7]) - 1


def mes_corte(periodo: str) -> int:
    """Último mes de indicadores utilizable en el corte."""
    return int(periodo[:4]) * 12 + (2 if periodo.endswith("01") else 8) - REZAGO_MESES


def etiqueta_mes(n: int) -> str:
    return f"{n // 12}-{n % 12 + 1:02d}"


def letra4(rango) -> int:
    return 0 if rango >= 13 else 1 if rango >= 10 else 2 if rango >= 7 else 3


def _notas(df: pd.DataFrame) -> pd.DataFrame:
    periodos = sorted(df["periodo"].unique())
    d = cambios(df)
    d = d[d["rango"].notna()].copy()
    d["i"] = d["periodo"].map({p: i for i, p in enumerate(periodos)})
    d["rango"] = d["rango"].astype(float)
    k = d.set_index(["entidad_id", "ecr", "i"])["rango"]
    def en(salto):
        idx = pd.MultiIndex.from_arrays([d["entidad_id"], d["ecr"], d["i"] + salto])
        return k.reindex(idx).to_numpy()
    d["rango_futuro"] = en(HORIZONTE)
    d["d_rango_6m"] = d["rango"] - en(-1)
    d["d_rango_12m"] = d["rango"] - en(-2)
    d["paso"] = d["d_rango_6m"].fillna(0)
    sin, baj, sub, ant = [], [], [], []
    for _, g in d.groupby(["entidad_id", "ecr"], sort=False):
        ii, pp = g["i"].to_numpy(), g["paso"].to_numpy()
        for a in range(len(g)):
            prev = slice(0, a + 1)
            camb = ii[prev][pp[prev] != 0]
            sin.append(ii[a] - (camb[-1] if len(camb) else ii[0]))
            rec = ii[prev] > ii[a] - 6
            baj.append(int((pp[prev][rec] < 0).sum())); sub.append(int((pp[prev][rec] > 0).sum()))
            ant.append(ii[a] - ii[0])
    d["sem_sin_cambio"], d["bajas_3a"], d["subidas_3a"], d["antiguedad"] = sin, baj, sub, ant
    g = d.groupby(["entidad_id", "i"])
    n = g["rango"].transform("size")
    d["n_ecr"] = n
    d["brecha_ecr"] = np.where(n > 1, d["rango"] - (g["rango"].transform("sum") - d["rango"]) / (n - 1).clip(lower=1), 0.0)
    d["mov_otras"] = np.where(n > 1, (g["paso"].transform("sum") - d["paso"]) / (n - 1).clip(lower=1), 0.0)
    return d


def _indicadores(ind: pd.DataFrame):
    ind = ind.copy()
    ind["m"] = ind["mes"].map(num_mes)
    for c in LOG:
        ind[c] = np.log1p(ind[c].clip(lower=0))
    med = ind.groupby(["tipo", "m"])[RATIOS].median()
    m0, m1 = ind["m"].min(), ind["m"].max()
    cubos = {e: g.set_index("m")[RATIOS].reindex(range(m0, m1 + 1)) for e, g in ind.groupby("entidad_id")}
    tipos = {(r.entidad_id, r.m): r.tipo for r in ind[["entidad_id", "m", "tipo"]].itertuples()}
    return cubos, med, tipos


def _ventana(cubo: pd.DataFrame, corte: int, n: int) -> np.ndarray:
    """Últimos n meses hasta el corte inclusive; nunca posteriores."""
    return cubo.reindex(range(corte - n + 1, corte + 1)).to_numpy(float)


def construir(df=None, ind=None) -> tuple[pd.DataFrame, np.ndarray, dict]:
    df = pd.read_parquet(PROCESSED / "clasificaciones.parquet") if df is None else df
    ind = pd.read_parquet(PROCESSED / "indicadores.parquet") if ind is None else ind
    notas = _notas(df[df["tipo_entidad"].isin(TIPOS)])
    cubos, med, tipos = _indicadores(ind)
    filas, secs, fuera = [], [], []
    t12 = np.arange(13) - 6.0
    for r in notas.to_dict("records"):
        c = mes_corte(r["periodo"])
        cubo = cubos.get(r["entidad_id"])
        # se acepta un retraso de hasta 3 meses en la publicación de una entidad
        ult = next((c - j for j in range(4) if (r["entidad_id"], c - j) in tipos), None)
        if cubo is None or ult is None:
            fuera.append(dict(entidad=r["entidad"], periodo=r["periodo"],
                              motivo="sin indicadores en la fuente" if cubo is None else "sin indicadores recientes"))
            continue
        tipo = tipos[(r["entidad_id"], ult)]
        if tipo not in TIPOS:
            fuera.append(dict(entidad=r["entidad"], periodo=r["periodo"], motivo="era empresa de créditos en esa fecha"))
            continue
        v = _ventana(cubo, ult, 13)
        f = {k: r[k] for k in ("entidad_id", "entidad", "ecr", "ecr_nombre", "periodo", "i", "rango", "rango_futuro",
                               *FAMILIAS["Historial de la nota"], *FAMILIAS["Otras clasificadoras"])}
        f.update(tipo=tipo, mes_indicadores=etiqueta_mes(ult), nota=r["nota"])
        mediana = med.loc[(tipo, ult)].to_numpy(float)
        for j, nom in enumerate(RATIOS):
            x = v[:, j]; ok = ~np.isnan(x)
            f[nom] = x[-1]
            f[f"{nom}_d6"] = x[-1] - x[-7]
            f[f"{nom}_d12"] = x[-1] - x[0]
            f[f"{nom}_pend"] = np.polyfit(t12[ok], x[ok], 1)[0] if ok.sum() >= 6 else np.nan
            dif = np.diff(x)
            f[f"{nom}_vol"] = np.nanstd(dif) if (~np.isnan(dif)).sum() >= 5 else np.nan
            f[f"{nom}_vs_tipo"] = x[-1] - mediana[j]
        filas.append(f)
        secs.append(_ventana(cubo, ult, (PASOS - 1) * SALTO + 1)[::SALTO])
    p = pd.DataFrame(filas)
    for e in sorted(df["ecr"].unique()):
        p[f"ecr_{e}"] = (p["ecr"] == e).astype(float)
    for t in TIPOS:
        p[f"tipo_{TIPOS[t]}"] = (p["tipo"] == t).astype(float)
    con = p["rango_futuro"].notna()
    dif = p["rango_futuro"] - p["rango"]
    p["y"] = np.where(con, np.sign(dif.fillna(0)) + 1, -1).astype(int)      # 0 baja, 1 mantiene, 2 sube
    p["letra_hoy"] = p["rango"].map(letra4)
    p["y_letra"] = np.where(con, p["rango_futuro"].fillna(1).map(letra4), -1).astype(int)
    return p, np.stack(secs), dict(fuera=pd.DataFrame(fuera), periodos=sorted(df["periodo"].unique()))


def columnas(con_indicadores: bool = True, p: pd.DataFrame | None = None) -> list[str]:
    cols = [c for f in FAMILIAS.values() for c in f]
    ecr = ["apoyo", "class", "jcr", "microrate", "moodys", "pcr"]
    cols += [f"ecr_{e}" for e in ecr] + [f"tipo_{t}" for t in TIPOS.values()]
    if con_indicadores:
        cols += [f"{r}{s}" for r in RATIOS for s in ("", "_d6", "_d12", "_pend", "_vol", "_vs_tipo")]
    return cols
