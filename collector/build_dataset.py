"""Genera el dataset canónico (CSV/Parquet) y los JSON estáticos que consume la web."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

import pandas as pd

from . import analytics, escalas, normalize, parse
from .config import AVISO_SBS, PROCESSED, URL_SBS, WEB_DATA

COLUMNAS = ["periodo", "fecha_corte", "tipo_entidad", "tipo_actual", "entidad_id", "entidad", "entidad_original",
            "ecr", "ecr_nombre", "clasificadora_original", "nota_original", "nota", "rango", "letra", "especial",
            "cambio_sbs", "url_informe", "fuente"]


def _json(nombre: str, datos) -> None:
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    (WEB_DATA / nombre).write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _nulos(v):
    return None if pd.isna(v) else v


def construir() -> dict:
    df = normalize.cargar()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    canon = df[COLUMNAS]
    canon.to_csv(PROCESSED / "clasificaciones.csv", index=False, encoding="utf-8-sig")
    canon.to_parquet(PROCESSED / "clasificaciones.parquet", index=False)
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    canon.to_csv(WEB_DATA / "clasificaciones_sbs_2012_2026.csv", index=False, encoding="utf-8-sig")

    c = analytics.cambios(df)
    validacion = analytics.validar_contra_sbs(c)
    trans = analytics.matriz_transicion(c)
    brechas, sesgo = analytics.divergencia(df)
    sect = analytics.sectores(df)
    cob = analytics.cobertura(df)
    props = normalize.propuestas_alias(df)
    if not props.empty:
        props.to_csv(PROCESSED / "propuestas_alias.csv", index=False, encoding="utf-8-sig")
    cob.to_csv(PROCESSED / "cobertura.csv", index=False, encoding="utf-8-sig")

    periodos = sorted(df["periodo"].unique())
    ecrs = sorted(df["ecr"].unique())

    # --- JSON para la web ---
    entidades = []
    for eid, g in df.groupby("entidad_id"):
        g = g.sort_values("periodo")
        ult = g[g["periodo"] == g["periodo"].max()]
        entidades.append(dict(
            id=eid, nombre=g["entidad"].iloc[-1], tipo=g["tipo_actual"].iloc[-1],
            nombres=sorted(set(g["entidad_original"])), desde=g["periodo"].min(), hasta=g["periodo"].max(),
            vigente=g["periodo"].max() == periodos[-1],
            ultimas={r.ecr: r.nota for r in ult.itertuples()},
            mejor=_nulos(ult["rango"].max()) and int(ult["rango"].max())))
    _json("entities.json", entidades)

    _json("ratings.json", [
        dict(e=r.entidad_id, c=r.ecr, p=r.periodo, n=r.nota, o=r.nota_original,
             r=None if pd.isna(r.rango) else int(r.rango),
             m=r.movimiento, s=None if pd.isna(r.escalones) else int(r.escalones),
             f=r.cambio_sbs or None, u=r.url_informe or None, t=r.tipo_entidad)
        for r in c.sort_values(["entidad_id", "ecr", "periodo"]).itertuples()])

    mov = c[c["movimiento"].isin(["mejora", "baja"]) & c["consecutivo"]]
    _json("movements.json", [
        dict(p=r.periodo, e=r.entidad_id, c=r.ecr, de=r.nota_previa, a=r.nota, s=int(r.escalones))
        for r in mov.sort_values(["periodo", "escalones"], ascending=[False, True]).itertuples()])

    if not trans.empty:
        agg = trans.groupby(["periodo", "tipo", "desde", "hacia"]).size().reset_index(name="n")
        _json("transitions.json", [dict(p=r.periodo, t=r.tipo, d=r.desde, h=r.hacia, n=int(r.n))
                                   for r in agg.itertuples()])
    else:
        _json("transitions.json", [])
    _json("divergence.json", dict(
        brechas=[dict(p=r.periodo, e=r.entidad_id, n=int(r.n), b=int(r.brecha)) for r in brechas.itertuples()],
        sesgo=[dict(c=r.ecr, obs=int(r.observaciones), media=round(r.sesgo_medio, 3),
                    alta=round(r.mas_alta, 3), baja=round(r.mas_baja, 3)) for r in sesgo.itertuples()]))
    _json("sectors.json", [{k: (_nulos(v) if not isinstance(v, float) else round(v, 3)) for k, v in r.items()}
                           for r in sect.to_dict("records")])

    huellas = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16]
               for p in normalize.fuentes_crudas().values()}
    meta = dict(
        generado=datetime.now(timezone.utc).isoformat(timespec="seconds"), fuente=URL_SBS, aviso=AVISO_SBS,
        periodos=[dict(codigo=p, etiqueta=parse.etiqueta_periodo(p), corte=parse.fecha_corte(p)) for p in periodos],
        clasificadoras=[dict(id=e, nombre=normalize.CLASIFICADORAS.get(e, (e,))[0],
                             nombres_sbs=sorted(set(df.loc[df["ecr"] == e, "clasificadora_original"])))
                        for e in ecrs],
        tipos=sorted(df["tipo_actual"].unique()),
        escala=[dict(nota=n, rango=escalas.RANGO[n], grupo=escalas.GRUPOS[n[0]]) for n in escalas.ESCALA],
        especiales=escalas.ESPECIALES,
        cobertura=cob.to_dict("records"),
        validacion=validacion,
        totales=dict(registros=int(len(df)), entidades=int(df["entidad_id"].nunique()),
                     periodos=len(periodos), clasificadoras=len(ecrs)),
        fuentes=huellas,
        alias_pendientes=int(len(props)),
    )
    _json("meta.json", meta)
    return meta
