"""Métricas de riesgo sobre el panel periodo × entidad × clasificadora."""
from __future__ import annotations

import pandas as pd

from .escalas import LETRAS


def periodo_siguiente(p: str) -> str:
    return f"{p[:4]}02" if p.endswith("01") else f"{int(p[:4]) + 1}01"


def cambios(df: pd.DataFrame) -> pd.DataFrame:
    """Compara cada registro con el inmediatamente anterior de la misma entidad y clasificadora."""
    d = df.sort_values(["entidad_id", "ecr", "periodo"]).copy()
    g = d.groupby(["entidad_id", "ecr"])
    d["periodo_previo"] = g["periodo"].shift()
    d["nota_previa"] = g["nota"].shift()
    d["rango_previo"] = g["rango"].shift()
    d["consecutivo"] = d["periodo_previo"].map(
        lambda p: periodo_siguiente(p) if isinstance(p, str) else None) == d["periodo"]
    d["escalones"] = (d["rango"] - d["rango_previo"]).astype("Int64")
    d["movimiento"] = "igual"
    d.loc[d["periodo_previo"].isna(), "movimiento"] = "inicio"
    d.loc[d["escalones"] > 0, "movimiento"] = "mejora"
    d.loc[d["escalones"] < 0, "movimiento"] = "baja"
    d.loc[d["rango"].isna() & d["periodo_previo"].notna(), "movimiento"] = "especial"
    return d


def validar_contra_sbs(c: pd.DataFrame) -> dict:
    """La SBS publica una flecha de subida/bajada. Se contrasta con el cambio calculado."""
    base = c[c["consecutivo"] & c["escalones"].notna()]
    calc = base["escalones"].map(lambda x: "sube" if x > 0 else "baja" if x < 0 else "")
    coincide = (calc == base["cambio_sbs"])
    # La prueba exigente: los cambios reales (las coincidencias "sin cambio / sin flecha" son casi seguras).
    publicados = base["cambio_sbs"] != ""
    detectados = base["escalones"] != 0
    return dict(comparables=int(len(base)), coincidencias=int(coincide.sum()),
                cambios_publicados=int(publicados.sum()), cambios_detectados=int(detectados.sum()),
                cambios_coinciden=int((publicados & detectados & coincide).sum()),
                tasa=round(float(coincide.mean()), 4) if len(base) else None,
                discrepancias=base.loc[~coincide, ["periodo", "entidad", "ecr", "nota_previa", "nota", "cambio_sbs"]]
                .head(50).astype(str).to_dict("records"))


def matriz_transicion(c: pd.DataFrame) -> pd.DataFrame:
    """Transiciones semestrales por letra (A…E) más 'Sale' (deja de figurar o se retira)."""
    estados = list(LETRAS)
    d = c.sort_values(["entidad_id", "ecr", "periodo"])
    filas = []
    for (_, _), grupo in d.groupby(["entidad_id", "ecr"]):
        regs = grupo.to_dict("records")
        por_periodo = {r["periodo"]: r for r in regs}
        for r in regs:
            if not r["letra"]:
                continue
            sig = periodo_siguiente(r["periodo"])
            nxt = por_periodo.get(sig)
            destino = nxt["letra"] if nxt is not None and nxt["letra"] else "Sale"
            filas.append(dict(periodo=r["periodo"], tipo=r["tipo_actual"], desde=r["letra"], hacia=destino))
    t = pd.DataFrame(filas)
    if t.empty:
        return t
    ultimo = c["periodo"].max()
    return t[t["periodo"] < ultimo]  # el último periodo aún no tiene siguiente


def divergencia(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split ratings: entidades con ≥2 notas ordinales en el mismo periodo, y sesgo por ECR."""
    o = df[df["rango"].notna()].copy()
    o["rango"] = o["rango"].astype(float)
    grp = o.groupby(["periodo", "entidad_id"])["rango"]
    o["n"] = grp.transform("size")
    o["suma"] = grp.transform("sum")
    multi = o[o["n"] >= 2].copy()
    multi["vs_resto"] = multi["rango"] - (multi["suma"] - multi["rango"]) / (multi["n"] - 1)
    por_entidad = multi.groupby(["periodo", "entidad_id"]).agg(
        n=("rango", "size"), maximo=("rango", "max"), minimo=("rango", "min")).reset_index()
    por_entidad["brecha"] = por_entidad["maximo"] - por_entidad["minimo"]
    sesgo = multi.groupby("ecr").agg(observaciones=("vs_resto", "size"), sesgo_medio=("vs_resto", "mean"),
                                     mas_alta=("vs_resto", lambda s: float((s > 0).mean())),
                                     mas_baja=("vs_resto", lambda s: float((s < 0).mean()))).reset_index()
    return por_entidad, sesgo


def sectores(df: pd.DataFrame) -> pd.DataFrame:
    o = df[df["rango"].notna()].copy()
    o["rango"] = o["rango"].astype(float)
    res = o.groupby(["periodo", "tipo_actual"]).agg(
        entidades=("entidad_id", "nunique"), notas=("rango", "size"),
        mediana=("rango", "median"), media=("rango", "mean")).reset_index()
    letras = o.pivot_table(index=["periodo", "tipo_actual"], columns="letra", values="rango",
                           aggfunc="size", fill_value=0).reset_index()
    return res.merge(letras, on=["periodo", "tipo_actual"], how="left")


def cobertura(df: pd.DataFrame) -> pd.DataFrame:
    tot = df.groupby("periodo").agg(entidades=("entidad_id", "nunique"), notas=("nota", "size"),
                                    con_informe=("url_informe", lambda s: int((s != "").sum()))).reset_index()
    ecr = df.pivot_table(index="periodo", columns="ecr", values="nota", aggfunc="size", fill_value=0).reset_index()
    return tot.merge(ecr, on="periodo")
