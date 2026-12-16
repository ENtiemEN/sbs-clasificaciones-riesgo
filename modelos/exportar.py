"""Figuras, cifras y tablas para LaTeX, y JSON de la web, siempre a partir de data/modelos/resultados.json."""
from __future__ import annotations

import json

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from collector.config import WEB_DATA

from .evaluar import BASES, ML, SALIDA

TINTA, GRIS, AZUL, CLARO, NARANJA = "#191919", "#5f5f5f", "#1757ac", "#b9b9b6", "#f47230"
ORDEN = BASES + ML
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": TINTA, "axes.edgecolor": "#c2c2c2",
                     "axes.labelcolor": GRIS, "xtick.color": GRIS, "ytick.color": TINTA, "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42})


def n(v, d=3):
    return "—" if v is None else f"{v:.{d}f}".replace(".", ",")


def pct(v, d=1):
    return n(100 * v, d)


def _guarda(fig, nombre):
    coma = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") or "0")
    if nombre in ("comparacion", "importancia"):
        for ax in fig.axes:
            ax.xaxis.set_major_formatter(coma)
    if nombre == "periodos":
        fig.axes[0].yaxis.set_major_formatter(coma)
    (SALIDA / "figuras").mkdir(exist_ok=True)
    fig.savefig(SALIDA / "figuras" / f"{nombre}.pdf", bbox_inches="tight", metadata={"CreationDate": None})
    fig.savefig(SALIDA / "figuras" / f"{nombre}.png", bbox_inches="tight", dpi=160)
    plt.close(fig)


def figuras(R):
    C, N = R["cambio"], R["nombres"]
    # 1. Comparación con intervalos
    fig, ejes = plt.subplots(1, 2, figsize=(8.6, 3.1), sharey=True)
    for ax, k, ic, tit in ((ejes[0], "macro_f1", "ic_macro_f1", "Macro-F1 (tres clases)"),
                           (ejes[1], "pr_auc_baja", "ic_pr_auc_baja", "PR-AUC de “baja”")):
        for j, m in enumerate(reversed(ORDEN)):
            r = C["modelos"][m]
            col = GRIS if m in BASES else AZUL
            ax.plot(r[ic], [j, j], color=col, lw=2, alpha=.45, solid_capstyle="round")
            ax.plot(r[k], j, "o", ms=8, color=col, mec="white", mew=1.5)
            ax.text(max(r[ic][1], r[k]) + .008, j, n(r[k]), va="center", fontsize=9)
        ax.set_title(tit, loc="left", fontsize=10.5, fontweight="bold")
        ax.grid(axis="x", color="#e7e7e7", lw=.8); ax.set_axisbelow(True); ax.tick_params(length=0)
        ax.set_xlim(right=ax.get_xlim()[1] + .05)
    ejes[0].set_yticks(range(len(ORDEN)), [N[m] for m in reversed(ORDEN)])
    fig.tight_layout(); _guarda(fig, "comparacion")
    # 2. Matriz de confusión del mejor
    M = np.array(C["modelos"][C["mejor"]]["confusion"]); F = M / M.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(3.9, 3.1))
    ax.imshow(F, cmap=matplotlib.colors.LinearSegmentedColormap.from_list("s", ["#f3f7fc", "#0e3d7e"]), vmin=0, vmax=1, aspect="auto")
    for a in range(3):
        for b in range(3):
            ax.text(b, a, f"{M[a, b]}\n{pct(F[a, b], 0)} %", ha="center", va="center", color="white" if F[a, b] > .5 else TINTA)
    et = ["Baja", "Se mantiene", "Sube"]
    ax.set_xticks(range(3), et); ax.set_yticks(range(3), et); ax.tick_params(length=0)
    ax.set_xlabel("Predicción"); ax.set_ylabel("Resultado real")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([.5, 1.5], minor=True); ax.set_yticks([.5, 1.5], minor=True)
    ax.grid(which="minor", color="white", lw=2); ax.tick_params(which="minor", length=0)
    _guarda(fig, "confusion")
    # 3. Importancia
    I = list(reversed(R["importancia"]))
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    v = [x["pr_auc"] for x in I]
    ax.barh([x["familia"] for x in I], v, color=AZUL, height=.6)
    ax.errorbar(v, range(len(I)), xerr=[x["sd_pr_auc"] for x in I], fmt="none", ecolor=TINTA, lw=1)
    ax.axvline(0, color="#c2c2c2", lw=1); ax.tick_params(length=0); ax.grid(axis="x", color="#e7e7e7", lw=.8); ax.set_axisbelow(True)
    ax.set_xlabel("Caída de la PR-AUC de “baja” al permutar la familia")
    _guarda(fig, "importancia")
    # 4. Por periodo: frecuencia real de bajas frente a macro-F1
    P = C["modelos"][C["mejor"]]["por_periodo"]
    import pandas as pd
    oof = pd.read_csv(SALIDA / "predicciones_cambio.csv", dtype={"periodo": str})
    per = sorted(P)
    real = oof.groupby("periodo")["real"].apply(lambda s: (s == 0).mean())
    prev = oof.groupby("periodo")[f"{C['mejor']}_p0"].mean()
    fig, ax = plt.subplots(figsize=(8.2, 2.7))
    x = range(len(per))
    ax.plot(x, [100 * real[p] for p in per], color=NARANJA, lw=2, label="Bajas observadas")
    ax.plot(x, [100 * prev[p] for p in per], color=AZUL, lw=2, label="Bajas esperadas por el modelo")
    ax.set_xticks(list(x), [f"{'Mar' if p.endswith('01') else 'Sep'}\n{p[:4]}" for p in per], fontsize=8)
    ax.set_ylabel("% de las notas"); ax.set_ylim(0); ax.grid(axis="y", color="#e7e7e7", lw=.8); ax.tick_params(length=0)
    ax.legend(frameon=False, loc="upper right", fontsize=9, labelcolor=GRIS)
    _guarda(fig, "periodos")


def latex(R):
    """cifras.tex: macros; tabla_*.tex: cuerpos de tabla."""
    C, L, N = R["cambio"], R["letra"], R["nombres"]
    t = lambda s: s.replace("%", r"\%").replace("&", r"\&")
    mej, per, pan = C["modelos"][C["mejor"]], C["modelos"]["persistencia"], R["panel"]
    mac = dict(Mejor=N[C["mejor"]], MejorF=n(mej["macro_f1"]), MejorFlo=n(mej["ic_macro_f1"][0]), MejorFhi=n(mej["ic_macro_f1"][1]),
               BaseF=n(per["macro_f1"]), BaseAcc=pct(per["accuracy"]), MejorAcc=pct(mej["accuracy"]),
               DifF=n(mej["dif_vs_base"]["media"]), DifFlo=n(mej["dif_vs_base"]["ic"][0]), DifFhi=n(mej["dif_vs_base"]["ic"][1]),
               MejorBA=n(mej["balanced_acc"]), MejorROC=n(mej["roc_auc_baja"]), MejorPR=n(mej["pr_auc_baja"]),
               MejorRecall=pct(mej["recall_baja"], 0), MejorPrec=pct(mej["precision_baja"], 0),
               MejorRecallSube=pct(mej["recall_sube"], 0), MejorPrecSube=pct(mej["precision_sube"], 0),
               FrecBaja=pct(C["frecuencias"][0]), FrecSube=pct(C["frecuencias"][2]), FrecIgual=pct(C["frecuencias"][1]),
               TransROC=n(C["modelos"]["transicion"]["roc_auc_baja"]), TransPR=n(C["modelos"]["transicion"]["pr_auc_baja"]),
               PanelFilas=f"{pan['filas']:,}".replace(",", "."), PanelObj=f"{pan['con_objetivo']:,}".replace(",", "."),
               PanelEnt=pan["entidades"], PanelVar=pan["variables"], PanelExc=pan["excluidas"],
               PanelBaja=pan["clases"]["baja"], PanelIgual=f"{pan['clases']['mantiene']:,}".replace(",", "."), PanelSube=pan["clases"]["sube"],
               Vig=N[R["vigente"]["modelo"]], VigRecall=pct(C["modelos"][R["vigente"]["modelo"]]["recall_baja"], 0),
               VigPrec=pct(C["modelos"][R["vigente"]["modelo"]]["precision_baja"], 0), VigN=len(R["vigente"]["filas"]),
               VigROC=n(C["modelos"][R["vigente"]["modelo"]]["roc_auc_baja"]),
               PruebaN=f"{int(mej['n']):,}".replace(",", "."), BarF=n(R["etiquetas_barajadas"]["macro_f1"]), BarROC=n(R["etiquetas_barajadas"]["roc_auc_baja"]),
               LetraMejor=N[L["mejor"]], LetraMejorF=n(L["modelos"][L["mejor"]]["macro_f1"]), LetraBaseF=n(L["modelos"]["persistencia"]["macro_f1"]),
               LetraBaseAcc=pct(L["modelos"]["persistencia"]["accuracy"]),
               LetraDiflo=n(L["modelos"][L["mejor"]]["dif_vs_base"]["ic"][0]), LetraDifhi=n(L["modelos"][L["mejor"]]["dif_vs_base"]["ic"][1]))
    (SALIDA / "cifras.tex").write_text("".join(f"\\newcommand{{\\v{k}}}{{{t(str(v))}}}\n" for k, v in mac.items()), encoding="utf-8")

    def tabla(nombre, filas):
        (SALIDA / f"tabla_{nombre}.tex").write_text("".join(" & ".join(f) + r" \\" + "\n" for f in filas), encoding="utf-8")
    neg = lambda m, o, s: rf"\textbf{{{s}}}" if m == o["mejor"] else s
    tabla("cambio", [[neg(m, C, N[m]), neg(m, C, n(r["macro_f1"])), f"[{n(r['ic_macro_f1'][0])}; {n(r['ic_macro_f1'][1])}]", n(r["balanced_acc"]),
                      n(r["roc_auc_baja"]), n(r["pr_auc_baja"]), n(r["roc_auc_sube"]), n(r["pr_auc_sube"]), n(r["accuracy"])]
                     for m in ORDEN for r in [C["modelos"][m]]])
    tabla("letra", [[neg(m, L, N[m]), neg(m, L, n(r["macro_f1"])), f"[{n(r['ic_macro_f1'][0])}; {n(r['ic_macro_f1'][1])}]", n(r["balanced_acc"]), n(r["accuracy"])]
                    for m in ORDEN for r in [L["modelos"][m]]])
    tp = [x["tipo"] for x in pan["por_tipo"]]
    tabla("tipos", [[q, str(int(r["n"])), str(sum(r["confusion"][0])), str(sum(r["confusion"][2])), n(b["macro_f1"]), n(r["macro_f1"]), n(r["balanced_acc"]),
                     n(r.get("roc_auc_baja")), n(r.get("pr_auc_baja")), pct(r["recall_baja"], 0) + r"\,\%"]
                    for q in tp for r, b in [(mej["por_tipo"][q], per["por_tipo"][q])]])
    tabla("panel", [[x["tipo"], str(x["entidades"]), str(x["filas"]), str(x["baja"]), str(x["mantiene"]), str(x["sube"])] for x in pan["por_tipo"]])
    tabla("ablacion", [[N[m], n(a["macro_f1"]), n(C["modelos"][m]["macro_f1"]), n(a["roc_auc_baja"]), n(C["modelos"][m]["roc_auc_baja"]), n(a["pr_auc_baja"]), n(C["modelos"][m]["pr_auc_baja"])]
                       for m, a in R["ablacion"].items()])
    tabla("calibracion", [[c["tramo"].replace(" %", r"\,\%"), str(c["n"]), pct(c["prevista"]) + r"\,\%", pct(c["observada"]) + r"\,\%",
                           str(d["n"]), pct(d["prevista"]) + r"\,\%", pct(d["observada"]) + r"\,\%"]
                          for c, d in zip(R["calibracion"][R["vigente"]["modelo"]], R["calibracion"][C["mejor"]])])
    nom = dict(C="C", peso="peso", hoja="mín. por hoja", prof="profundidad", arboles="árboles", oculta="unidades", l2="L2")
    tabla("hiper", [[N[m], "; ".join(f"{nom[k]} = {str(v).replace('.', ',')}" for k, v in R["hiperparametros"]["cambio"][m].items() if k in nom),
                     n(R["hiperparametros"]["cambio"][m]["macro_f1_ajuste"])] for m in ML])
    tabla("vigente", [[v["entidad"].title().replace("Cmac", "CMAC").replace("Crac", "CRAC").replace("Cmcp", "CMCP"), v["tipo"], v["ecr"].upper() if v["ecr"] in ("pcr", "jcr") else v["ecr"].title(), v["nota"],
                       pct(v["p_baja"], 0) + r"\,\%", pct(v["p_mantiene"], 0) + r"\,\%", pct(v["p_sube"], 0) + r"\,\%"] for v in R["vigente"]["filas"][:10]])


def web(R):
    q = lambda o: {k: q(v) for k, v in o.items()} if isinstance(o, dict) else [q(v) for v in o] if isinstance(o, list) else round(o, 6) if isinstance(o, float) else o
    (WEB_DATA / "prediccion.json").write_text(json.dumps(q(R), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def todo():
    R = json.loads((SALIDA / "resultados.json").read_text(encoding="utf-8"))
    figuras(R); latex(R); web(R)
    print("Figuras, tablas LaTeX y JSON de la web actualizados.")
