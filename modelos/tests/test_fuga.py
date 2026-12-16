"""Pruebas de lectura de indicadores y, sobre todo, de ausencia de fuga de datos."""
import json

import numpy as np
import pandas as pd
import pytest

from collector import indicadores as I
from collector.config import PROCESSED
from modelos import entrenar as E
from modelos import panel as P
from modelos.evaluar import SALIDA

pytestmark = pytest.mark.skipif(not (PROCESSED / "indicadores.parquet").exists(), reason="faltan indicadores")


@pytest.fixture(scope="module")
def datos():
    return pd.read_parquet(PROCESSED / "clasificaciones.parquet"), pd.read_parquet(PROCESSED / "indicadores.parquet")


@pytest.fixture(scope="module")
def panel(datos):
    return P.construir(*datos)


# Valores leídos a mano en los Excel originales de la SBS.
@pytest.mark.parametrize("entidad,mes,variable,valor", [
    ("bbva", "2012-03", "capital_global", 12.5), ("bbva", "2012-03", "morosidad", 1.11),
    ("bbva", "2024-03", "morosidad", 4.65), ("banbif", "2024-03", "roe", 10.307801),
    ("bn-santander-cons", "2024-03", "capital_global", 22.81), ("financiera-qapaq", "2024-03", "roe", -36.038),
    ("cmac-arequipa", "2012-03", "morosidad", 4.33), ("cmac-arequipa", "2024-03", "capital_global", 14.48),
    ("crac-cajamarca", "2012-03", "alto_riesgo", 9.46), ("crac-los-andes", "2024-03", "liquidez_mn", 17.99),
])
def test_valores_contra_excel(datos, entidad, mes, variable, valor):
    d = datos[1]
    assert d[(d.entidad_id == entidad) & (d.mes == mes)][variable].item() == pytest.approx(valor, abs=1e-3)


@pytest.mark.parametrize("etiqueta,variable", [
    ("Cartera Atrasada / Créditos Directos (%)", "morosidad"),
    ("Créditos Atrasados (criterio SBS)* / Créditos Directos", "morosidad"),
    ("Créditos Atrasados MN (criterio SBS)* / Créditos Directos MN", "morosidad_mn"),
    ("Créditos Atrasados con más de 90 días de atraso / Créditos Directos", "morosidad_90d"),
    ("Ratio de Liquidez en M.E. (%) (promedio del mes)", "liquidez_me"),
    ("Utilidad Neta Anualizada sobre Patrimonio Promedio (%)", "roe"),
])
def test_etiquetas(etiqueta, variable):
    assert I.variable(etiqueta) == variable


def test_etiqueta_desconocida_falla():
    with pytest.raises(KeyError):
        I.variable("Indicador inventado")


def test_tipo_historico_no_usa_el_actual(panel):
    p = panel[0]
    c = p[p.entidad_id == "compartamos-banco"]
    assert (c[c.periodo <= "202401"].tipo == "Financiera").all() and (c[c.periodo >= "202601"].tipo == "Banco").all()


def test_rezago_de_publicacion(panel):
    p = panel[0]
    for r in p[["periodo", "mes_indicadores"]].drop_duplicates().itertuples():
        corte = int(r.periodo[:4]) * 12 + (2 if r.periodo.endswith("01") else 8)
        assert P.num_mes(r.mes_indicadores) <= corte - P.REZAGO_MESES


def test_alterar_el_futuro_no_cambia_las_variables(datos, panel):
    """Se destruye todo lo posterior a septiembre de 2018: las variables hasta esa fecha deben quedar idénticas."""
    df, ind = datos[0].copy(), datos[1].copy()
    df.loc[df.periodo > "201802", "rango"] = 1
    ind.loc[ind.mes > "2018-07", I.RATIOS] = 999.0
    q, S, _ = P.construir(df, ind)
    a, b = panel[0].periodo <= "201802", q.periodo <= "201802"
    pd.testing.assert_frame_equal(panel[0].loc[a, P.columnas()].reset_index(drop=True), q.loc[b, P.columnas()].reset_index(drop=True))
    np.testing.assert_array_equal(panel[1][a], S[b])


def test_cortes_solo_usan_etiquetas_observadas(panel):
    p = panel[0]; i, con = p.i.to_numpy(), (p.y >= 0).to_numpy()
    for t in range(E.PRIMER_TEST, 28):
        a, b = E.cortes(i, t, con)
        assert len(b) and i[a].max() + P.HORIZONTE <= t and (i[b] == t).all()
    assert max(E.ORIGENES_AJUSTE) + P.HORIZONTE <= E.PRIMER_TEST


def test_objetivo(panel):
    p = panel[0]; q = p[p.y >= 0]
    assert ((q.rango_futuro < q.rango) == (q.y == 0)).all() and ((q.rango_futuro > q.rango) == (q.y == 2)).all()


def test_preparacion_no_mira_la_prueba():
    X = np.array([[1.0], [2.0], [3.0], [np.nan]])
    z = E.Prepara().fit(X)
    mu = z.mu.copy()
    z.transform(np.array([[1e9]]))
    assert (z.mu == mu).all() and abs(z.transform(np.array([[1e9]]))[0, 0]) < 3


def test_niveles_de_riesgo_cubren_toda_la_prueba():
    R = json.loads((SALIDA / "resultados.json").read_text(encoding="utf-8"))
    N, C = R["resumen"]["niveles"], R["cambio"]["modelos"][R["vigente"]["modelo"]]
    assert sum(x["n"] for x in N) == C["n"] and sum(x["bajas"] for x in N) == sum(C["confusion"][0])
    assert sum(R["resumen"]["vigente"].values()) == len(R["vigente"]["filas"])
    assert [x["tasa"] for x in N] == sorted(x["tasa"] for x in N)


def test_revision_supera_a_la_regla_simple_y_al_azar():
    R = json.loads((SALIDA / "resultados.json").read_text(encoding="utf-8"))["resumen"]["revision"]
    x = next(r for r in R if round(100 * r["revisado"]) == 20)
    assert x["encontrado"] > x["regla"] > x["revisado"]
    assert R[-1]["encontrado"] == R[-1]["regla"] == 1
