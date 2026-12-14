import pandas as pd

from collector import analytics, normalize


def panel(filas):
    df = pd.DataFrame([dict(periodo=p, fecha_corte="", tipo_entidad="Banco", entidad=e, clasificadora=c,
                            nota_original=n, cambio_sbs=f, url_informe="", fuente="t") for p, e, c, n, f in filas])
    return normalize.normalizar(df)


def test_cambios_y_validacion_contra_flechas():
    df = panel([
        ("202401", "X", "Apoyo y Asociados", "B", ""),
        ("202402", "X", "Apoyo y Asociados", "B+", "sube"),
        ("202501", "X", "Apoyo y Asociados", "A-", "sube"),
        ("202502", "X", "Apoyo y Asociados", "B+", "baja"),
    ])
    c = analytics.cambios(df)
    assert list(c["movimiento"]) == ["inicio", "mejora", "mejora", "baja"]
    assert list(c["escalones"].dropna()) == [1, 1, -1]
    v = analytics.validar_contra_sbs(c)
    assert v["comparables"] == 3 and v["tasa"] == 1.0
    assert v["cambios_publicados"] == 3 and v["cambios_detectados"] == 3 and v["cambios_coinciden"] == 3


def test_hueco_no_es_consecutivo():
    df = panel([("202401", "X", "PCR", "A", ""), ("202501", "X", "PCR", "A", "")])
    c = analytics.cambios(df)
    assert not c["consecutivo"].iloc[1]


def test_transicion_y_salida():
    df = panel([
        ("202401", "X", "PCR", "A", ""), ("202402", "X", "PCR", "B+", "baja"),
        ("202401", "Y", "PCR", "C", ""), ("202402", "Z", "PCR", "C", ""),
    ])
    t = analytics.matriz_transicion(analytics.cambios(df))
    pares = set(zip(t["desde"], t["hacia"]))
    assert ("A", "B") in pares and ("C", "Sale") in pares


def test_divergencia_y_sesgo():
    df = panel([("202401", "X", "PCR", "A", ""), ("202401", "X", "Moodys Local", "B+", "")])
    brechas, sesgo = analytics.divergencia(df)
    assert brechas["brecha"].iloc[0] == 2
    s = dict(zip(sesgo["ecr"], sesgo["sesgo_medio"]))
    assert s["pcr"] == 2 and s["moodys"] == -2


def test_clasificadora_por_palabra_clave():
    assert normalize.codigo_clasificadora("Equilibrium Clasificadora de Riesgo") == "moodys"
    assert normalize.codigo_clasificadora("PCR (Pacific Credit Rating)") == "pcr"
