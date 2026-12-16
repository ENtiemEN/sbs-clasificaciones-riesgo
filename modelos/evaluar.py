"""Evaluación completa. Escribe en data/modelos/ todo lo que citan el informe, el Beamer y la web."""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, balanced_accuracy_score, confusion_matrix, f1_score,
                             recall_score, roc_auc_score)

from collector.config import DATA
from collector.indicadores import RATIOS

from . import entrenar as E
from .panel import CLASES, FAMILIAS, LETRAS4, TIPOS, columnas, construir

SALIDA = DATA / "modelos"
ML = ["logistica", "random_forest", "xgboost", "mlp", "gru"]
BASES = ["persistencia", "transicion"]


def metricas(y, P, Q, k, completo=True):
    pred = P.argmax(1)
    m = dict(n=len(y), macro_f1=f1_score(y, pred, average="macro", labels=range(k), zero_division=0),
             balanced_acc=float(np.mean(recall_score(y, pred, average=None, labels=np.unique(y), zero_division=0))),
             accuracy=float((pred == y).mean()))
    if completo and k == 3:
        for c, nom in ((0, "baja"), (2, "sube")):
            z = (y == c).astype(int)
            if 0 < z.sum() < len(z):
                m[f"roc_auc_{nom}"] = roc_auc_score(z, Q[:, c])
                m[f"pr_auc_{nom}"] = average_precision_score(z, Q[:, c])
            m[f"recall_{nom}"] = float((pred[y == c] == c).mean()) if (y == c).any() else np.nan
            m[f"precision_{nom}"] = float((y[pred == c] == c).mean()) if (pred == c).any() else np.nan
        Y = np.eye(k)[y]
        m["brier"] = float(((Q - Y) ** 2).sum(1).mean())
    return {a: (b if a == "n" else None if b != b else float(b)) for a, b in m.items()}


def bootstrap(y, pares, grupos, k, n=1000):
    """Remuestrea ENTIDADES completas (sus filas no son independientes). Intervalos del 95 %."""
    rng = np.random.default_rng(E.SEMILLA)
    ent = np.unique(grupos)
    pos = {e: np.flatnonzero(grupos == e) for e in ent}
    res = {m: [] for m in pares}
    for _ in range(n):
        ix = np.concatenate([pos[e] for e in rng.choice(ent, len(ent))])
        yy = y[ix]
        for m, (P, Q) in pares.items():
            fila = [f1_score(yy, P[ix].argmax(1), average="macro", labels=range(k), zero_division=0)]
            if k == 3:
                z = yy == 0
                fila += [roc_auc_score(z, Q[ix, 0]), average_precision_score(z, Q[ix, 0])]
            res[m].append(fila)
    return {m: np.array(v) for m, v in res.items()}


def _ic(a):
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]


def familia(col):
    for f, cs in FAMILIAS.items():
        if col in cs:
            return f
    if col.startswith("ecr_"):
        return "Identidad de la clasificadora"
    if col.startswith("tipo_"):
        return "Tipo de entidad"
    r = next(r for r in sorted(RATIOS, key=len, reverse=True) if col == r or col.startswith(r + "_"))
    return {"capital_global": "Solvencia", "apalancamiento": "Solvencia", "morosidad": "Calidad de cartera",
            "alto_riesgo": "Calidad de cartera", "provisiones": "Calidad de cartera", "gastos_margen": "Eficiencia",
            "ingresos_activo": "Eficiencia", "roe": "Rentabilidad", "roa": "Rentabilidad",
            "liquidez_mn": "Liquidez", "liquidez_me": "Liquidez"}[r]


def importancia(modelos, X, S, y, cols, es_gru, n=10):
    """Caída de PR-AUC de 'baja' y de macro-F1 al permutar cada familia dentro de cada corte de prueba."""
    rng = np.random.default_rng(E.SEMILLA)
    fams = {}
    for j, c in enumerate(cols):
        fams.setdefault(familia(c), []).append(j)
    yy = np.concatenate([y[b] for b, _ in modelos])

    def mide(f=None):
        P, Q = [], []
        for b, m in modelos:
            Xb, Sb = X[b].copy(), S[b].copy()
            if f:
                o = rng.permutation(len(b))
                Xb[:, fams[f]] = Xb[o][:, fams[f]]
                if es_gru:
                    js = [a for a, r in enumerate(RATIOS) if familia(r) == f]
                    Sb[:, :, js] = Sb[o][:, :, js]
            p = m.proba(Xb, Sb); P.append(p); Q.append(m.corrige(p))
        P, Q = np.vstack(P), np.vstack(Q)
        return (average_precision_score(yy == 0, Q[:, 0]), f1_score(yy, P.argmax(1), average="macro", zero_division=0))
    b0 = mide()
    out = []
    for f in fams:
        d = np.array([np.subtract(b0, mide(f)) for _ in range(n)])
        out.append(dict(familia=f, pr_auc=float(d[:, 0].mean()), macro_f1=float(d[:, 1].mean()),
                        sd_pr_auc=float(d[:, 0].std()), sd_macro_f1=float(d[:, 1].std())))
    return sorted(out, key=lambda r: -r["pr_auc"])


def importancia_elegido(R, X, S, y, i, cols, est):
    nom = elegido(R)
    hp = {a: b for a, b in R["hiperparametros"]["cambio"][nom].items() if a != "macro_f1_ajuste"}
    _, _, _, mods = E.validar(nom, X, S, y, i, 3, (cols, est), hp, guardar=True)
    return importancia(mods, X, S, y, cols, nom == "gru")


def calibracion(oof, nom):
    """Probabilidad de baja prevista frente a frecuencia observada, fuera de muestra."""
    b = pd.cut(oof[f"{nom}_p0"], [-1, .02, .05, .1, .2, 1], labels=["0-2 %", "2-5 %", "5-10 %", "10-20 %", "más de 20 %"])
    g = oof.assign(b=b, z=oof["real"] == 0).groupby("b", observed=False)
    return [dict(tramo=str(k), n=int(len(v)), prevista=float(v[f"{nom}_p0"].mean()), observada=float(v["z"].mean())) for k, v in g]


def elegido(R):
    """Modelo que se usa. Regla: entre los modelos cuyo macro-F1 no difiere del mejor (el intervalo de la
    diferencia incluye 0), el de menor error de Brier, porque aquí importa la calidad de la probabilidad."""
    C = R["cambio"]
    empatados = [C["mejor"]] + [m for m, ic in C["mejor_vs_otros"].items() if ic[0] <= 0]
    return min(empatados, key=lambda m: C["modelos"][m]["brier"])


# Cortes redondos para comunicar; se fijaron después de ver los resultados (no intervienen en los modelos).
NIVELES = [("Bajo", 0.0, 0.05), ("Medio", 0.05, 0.15), ("Alto", 0.15, 1.0)]
EJEMPLOS = [("financiera-qapaq", "pcr", "acierto"), ("cmac-sullana", "class", "fallo")]


def nivel(prob):
    return next(n for n, desde, _ in reversed(NIVELES) if prob >= desde)


def resumen_intuitivo(R):
    """Lo mismo que miden las métricas, en términos directos: de los casos que el modelo marcó, cuántos bajaron."""
    m = R["vigente"]["modelo"]
    d = pd.read_csv(SALIDA / "predicciones_cambio.csv", dtype={"periodo": str})
    d["p"], d["baja"] = d[f"{m}_p0"], d["real"] == 0
    d["nivel"] = d["p"].map(nivel)
    d["tipo"] = d["tipo"].map(TIPOS)

    def niveles(g):
        return [dict(nivel=n, desde=a, hasta=b, n=int((g["nivel"] == n).sum()), bajas=int(g.loc[g["nivel"] == n, "baja"].sum()),
                     tasa=float(g.loc[g["nivel"] == n, "baja"].mean()) if (g["nivel"] == n).any() else None) for n, a, b in NIVELES]
    def ordenadas(p):  # los casos con la misma probabilidad se reparten por igual: su orden no es información
        return d["baja"].groupby(p).transform("mean").loc[p.sort_values(ascending=False, kind="stable").index].to_numpy()
    o, regla = ordenadas(d["p"]), ordenadas(d["transicion_p0"])
    rev = [dict(revisado=q / 100, encontrado=float(o[:k].sum() / o.sum()), regla=float(regla[:k].sum() / regla.sum()))
           for q in range(0, 101, 5) for k in [round(len(o) * q / 100)]]
    ej = []
    for e, c, clase in EJEMPLOS:
        g = d[(d["entidad_id"] == e) & (d["ecr"] == c)].sort_values("periodo")
        ej.append(dict(entidad_id=e, entidad=g["entidad"].iloc[0], ecr=c, clase=clase, puntos=[
            dict(periodo=r.periodo, p=float(r.p), nota=r.nota, rango=int(r.rango), bajo=bool(r.baja)) for r in g.itertuples()]))
    v = pd.DataFrame(R["vigente"]["filas"])
    return dict(modelo=m, niveles=niveles(d), revision=rev, ejemplos=ej,
                tipos=[dict(tipo=t, n=int(len(g)), bajas=int(g["baja"].sum()), tasa=float(g["baja"].mean()),
                            en_alerta=int(g.loc[g["nivel"] != "Bajo", "baja"].sum()), niveles=niveles(g))
                       for t, g in ((t, d[d["tipo"] == t]) for t in TIPOS.values())],
                vigente={n: int((v["p_baja"].map(nivel) == n).sum()) for n, _, _ in NIVELES})


def vigentes(R, p, X, S, cols, est, per):
    """Probabilidades actuales con el modelo elegido."""
    nom = elegido(R)
    hp = {a: b for a, b in R["hiperparametros"]["cambio"][nom].items() if a != "macro_f1_ajuste"}
    i, y = p["i"].to_numpy(), p["y"].to_numpy()
    hoy, a = np.flatnonzero(i == i.max()), np.flatnonzero(y >= 0)  # se entrena con todas las etiquetas conocidas
    m = E.Modelo(nom, 3, cols, est, **hp).fit(X[a], S[a], y[a])
    W = m.proba(X[hoy], S[hoy])
    Q = m.corrige(W)
    vig = p.iloc[hoy][["entidad_id", "entidad", "ecr", "tipo", "nota"]].copy()
    vig["tipo"] = vig["tipo"].map(TIPOS)
    for c, nomc in enumerate(CLASES):
        vig[f"p_{nomc}"] = Q[:, c].round(4)
    vig["senal"] = [CLASES[c] for c in W.argmax(1)]
    vig = vig.sort_values("p_baja", ascending=False)
    vig.to_csv(SALIDA / "prediccion_vigente.csv", index=False, encoding="utf-8-sig")
    oof = pd.read_csv(SALIDA / "predicciones_cambio.csv")
    return dict(vigente=dict(origen=per[int(i.max())], modelo=nom, filas=vig.to_dict("records")),
                calibracion={m: calibracion(oof, m) for m in ML})


def ejecutar(n_boot=1000, log=print) -> dict:
    t0 = time.time()
    SALIDA.mkdir(parents=True, exist_ok=True)
    p, S, info = construir()
    p.to_parquet(SALIDA / "panel.parquet", index=False)
    info["fuera"].to_csv(SALIDA / "excluidos.csv", index=False, encoding="utf-8-sig")
    cols, solo = columnas(), columnas(False)
    i, per = p["i"].to_numpy(), info["periodos"]
    X, Xs = p[cols].to_numpy(float), p[solo].to_numpy(float)
    est = [cols.index(c) for c in solo]
    R = dict(horizonte_meses=12, periodos_prueba=[per[E.PRIMER_TEST], per[int(i[p["y"] >= 0].max())]],
             panel=dict(filas=len(p), con_objetivo=int((p["y"] >= 0).sum()), entidades=int(p["entidad_id"].nunique()),
                        variables=len(cols), excluidas=len(info["fuera"]),
                        clases={c: int((p["y"] == j).sum()) for j, c in enumerate(CLASES)},
                        por_tipo=[dict(tipo=TIPOS[t], entidades=int(g["entidad_id"].nunique()), filas=int((g["y"] >= 0).sum()),
                                       **{c: int((g["y"] == j).sum()) for j, c in enumerate(CLASES)})
                                  for t, g in p.groupby("tipo")],
                        letras={c: int((p["y_letra"] == j).sum()) for j, c in enumerate(LETRAS4)}),
             nombres=E.NOMBRES, hiperparametros={}, cambio={}, letra={})

    for obj, ycol, k in (("cambio", "y", 3), ("letra", "y_letra", 4)):
        y, actual = p[ycol].to_numpy(), p["letra_hoy"].to_numpy()
        pares, idx = {}, None
        for nom in BASES:
            idx, P = E.base(nom, y, i, actual, k)
            pares[nom] = (P, P)
        for nom in ML:
            hp, f = E.ajustar(nom, X, S, y, i, k, (cols, est))
            R["hiperparametros"].setdefault(obj, {})[nom] = dict(hp, macro_f1_ajuste=f)
            ix, P, Q, _ = E.validar(nom, X, S, y, i, k, (cols, est), hp)
            assert (ix == idx).all()
            pares[nom] = (P, Q)
            log(f"[{time.time() - t0:5.0f}s] {obj}/{nom} {hp} macro-F1={metricas(y[ix], P, Q, k)['macro_f1']:.3f}")
        yt, meta = y[idx], p.iloc[idx]
        bo = bootstrap(yt, pares, meta["entidad_id"].to_numpy(), k, n_boot)
        res = {}
        for nom, (P, Q) in pares.items():
            m = metricas(yt, P, Q, k)
            m["ic_macro_f1"] = _ic(bo[nom][:, 0])
            m["dif_vs_base"] = dict(media=float((bo[nom][:, 0] - bo["persistencia"][:, 0]).mean()),
                                    ic=_ic(bo[nom][:, 0] - bo["persistencia"][:, 0]))
            if k == 3:
                m["ic_roc_auc_baja"], m["ic_pr_auc_baja"] = _ic(bo[nom][:, 1]), _ic(bo[nom][:, 2])
            m["confusion"] = confusion_matrix(yt, P.argmax(1), labels=range(k)).tolist()
            tp = meta["tipo"].map(TIPOS).to_numpy()
            m["por_tipo"] = {t: dict(metricas(yt[tp == t], P[tp == t], Q[tp == t], k),
                                     confusion=confusion_matrix(yt[tp == t], P[tp == t].argmax(1), labels=range(k)).tolist())
                             for t in TIPOS.values()}
            m["por_periodo"] = {q: metricas(yt[(meta["periodo"] == q).to_numpy()], P[(meta["periodo"] == q).to_numpy()],
                                            Q[(meta["periodo"] == q).to_numpy()], k) for q in sorted(meta["periodo"].unique())}
            res[nom] = m
        mejor = max(ML, key=lambda a: res[a]["macro_f1"])
        R[obj] = dict(clases=CLASES if k == 3 else LETRAS4, modelos=res, mejor=mejor,
                      frecuencias=[float((yt == c).mean()) for c in range(k)],
                      mejor_vs_otros={a: _ic(bo[mejor][:, 0] - bo[a][:, 0]) for a in ML if a != mejor})
        oof = meta[["entidad_id", "entidad", "ecr", "tipo", "periodo", "nota", "rango", "rango_futuro"]].copy()
        oof["real"] = yt
        for nom, (P, Q) in pares.items():
            oof[f"{nom}_pred"] = P.argmax(1)
            for c in range(k):
                oof[f"{nom}_p{c}"] = Q[:, c].round(5)
        oof.to_csv(SALIDA / f"predicciones_{obj}.csv", index=False, encoding="utf-8-sig")

    # --- Ablación, prueba de fuga, importancia (objetivo principal) ---
    y = p["y"].to_numpy()
    R["ablacion"] = {}
    for nom in ML:
        if nom == "gru":
            continue  # sin la secuencia de ratios la GRU se reduce a la MLP
        hp, _ = E.ajustar(nom, Xs, S, y, i, 3, (solo, None))
        ix, P, Q, _ = E.validar(nom, Xs, S, y, i, 3, (solo, None), hp)
        R["ablacion"][nom] = metricas(y[ix], P, Q, 3)
        log(f"[{time.time() - t0:5.0f}s] ablación {nom} {R['ablacion'][nom]['macro_f1']:.3f}")
    mejor = R["cambio"]["mejor"]
    hp = {a: b for a, b in R["hiperparametros"]["cambio"][mejor].items() if a != "macro_f1_ajuste"}
    ix, P, Q, _ = E.validar(mejor, X, S, y, i, 3, (cols, est), hp, baraja=True)
    R["etiquetas_barajadas"] = metricas(y[ix], P, Q, 3)
    R["importancia"] = importancia_elegido(R, X, S, y, i, cols, est)

    R.update(vigentes(R, p, X, S, cols, est, per))
    R["resumen"] = resumen_intuitivo(R)
    (SALIDA / "resultados.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Listo en {time.time() - t0:.0f} s. Mejor: {mejor}")
    return R
