from pathlib import Path

import pytest

from collector import escalas, parse

FIX = Path(__file__).parent / "fixtures"
XLS = Path(__file__).resolve().parents[2] / "data" / "raw" / "xls"


def test_pagina_consultada_con_enlaces():
    regs = parse.leer_archivo(FIX / "consulta_202601.html")
    assert len(regs) == 151
    agro = [r for r in regs if r["entidad"] == "AGROBANCO"]
    assert len(agro) == 1
    assert agro[0]["nota_original"] == "B+"
    assert agro[0]["clasificadora"] == "Apoyo y Asociados Internacionales"
    assert agro[0]["url_informe"].startswith("https://extranet.sbs.gob.pe/iece/descargar")
    assert agro[0]["fecha_corte"] == "2026-03-31"
    cambios = {r["cambio_sbs"] for r in regs}
    assert {"sube", "baja"} <= cambios


def test_exportacion_xls_coincide_con_pagina():
    html = {(r["entidad"], r["clasificadora"], r["nota_original"]) for r in parse.leer_archivo(FIX / "consulta_202601.html")}
    xls = {(r["entidad"], r["clasificadora"], r["nota_original"]) for r in parse.leer_archivo(XLS / "resumen_202601.xls")}
    assert html == xls


def test_xls_detecta_flechas():
    regs = parse.leer_archivo(XLS / "resumen_202601.xls")
    alfin = next(r for r in regs if r["entidad"] == "ALFIN BANCO" and r["nota_original"] == "A-")
    assert alfin["cambio_sbs"] == "sube"


def test_periodo_invalido():
    with pytest.raises(ValueError):
        parse.fecha_corte("202603")
    assert parse.fecha_corte("202602") == "2026-09-30"


def test_tabla_inexistente():
    with pytest.raises(parse.FormatoInvalido):
        parse.leer_tabla("<html><body>Request unsuccessful. Incapsula</body></html>", "202601")


def test_periodos_disponibles():
    periodos = parse.leer_periodos_disponibles((FIX / "consulta_202601.html").read_text(encoding="utf-8"))
    codigos = [p for p, _ in periodos]
    assert len(codigos) == 30 and codigos[-1] == "201201"


@pytest.mark.parametrize("nota,rango", [("A+", 15), ("A", 14), ("B-", 10), ("E-", 1), (" c+ ", 9), ("A+ (pe)", 15), ("B.pe", 11)])
def test_escala_ordinal(nota, rango):
    assert escalas.interpretar(nota).rango == rango


def test_especiales_sin_rango():
    ret = escalas.interpretar("RET")
    assert ret.rango is None and ret.especial == "Clasificación retirada"
    assert escalas.interpretar("XYZ").especial == "Valor no reconocido"


def test_escalones():
    assert escalas.escalones("B", "B+") == 1
    assert escalas.escalones("A", "B+") == -2
    assert escalas.escalones("A", "RET") is None
