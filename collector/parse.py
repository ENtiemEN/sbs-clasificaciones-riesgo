"""Lectura de la tabla de resumen de clasificaciones de la SBS.

Acepta dos fuentes con la misma estructura HTML (`table.gridStyle`):
  * la página capturada tras pulsar *Consultar* (incluye enlaces a los informes PDF);
  * el archivo `.xls` del botón *Exportar* (en realidad HTML, sin enlaces).

Cada celda de clasificadora con `td.categoria` produce un registro "largo":
periodo × entidad × clasificadora. Las celdas vacías no son registros.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup

PERIODO_RE = re.compile(r"^(\d{4})(01|02)$")


class FormatoInvalido(ValueError):
    """La tabla no tiene la estructura esperada; no se adivina."""


@dataclass
class Registro:
    periodo: str
    fecha_corte: str
    tipo_entidad: str
    entidad: str
    clasificadora: str
    nota_original: str
    cambio_sbs: str  # "sube" | "baja" | "" según el indicador publicado por la SBS
    url_informe: str
    fuente: str


def fecha_corte(periodo: str) -> str:
    """01 = informe de marzo, 02 = de septiembre. Se usa el último día del mes."""
    m = PERIODO_RE.match(periodo)
    if not m:
        raise ValueError(f"Periodo inválido: {periodo!r} (se espera AAAA01 o AAAA02)")
    anio, mes = int(m.group(1)), 3 if m.group(2) == "01" else 9
    return date(anio, mes, calendar.monthrange(anio, mes)[1]).isoformat()


def etiqueta_periodo(periodo: str) -> str:
    return f"{'Mar' if periodo.endswith('01') else 'Sep'} {periodo[:4]}"


def decodificar(contenido: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return contenido.decode(enc)
        except UnicodeDecodeError:
            continue
    return contenido.decode("latin-1")


def _texto(nodo) -> str:
    return " ".join(nodo.get_text(" ", strip=True).replace("\xa0", " ").split())


def _cambio(celda) -> str:
    marca = celda.select_one("td.cambio")
    if marca is None:
        return ""
    texto = marca.get_text(strip=True)
    img = marca.find("img")
    src = (img.get("src", "") if img else "").upper()
    if "↑" in texto or "SUBIO" in src:
        return "sube"
    if "↓" in texto or "BAJO" in src:
        return "baja"
    return ""


def leer_tabla(html: str, periodo: str, fuente: str = "") -> list[Registro]:
    corte = fecha_corte(periodo)
    soup = BeautifulSoup(html, "lxml")
    tabla = soup.select_one("table.gridStyle")
    if tabla is None:
        raise FormatoInvalido(f"{fuente}: no se encontró table.gridStyle")

    encabezados = [_texto(th) for th in tabla.select("tr.gridHeader th")]
    if len(encabezados) < 3 or encabezados[1].lower() != "entidad":
        raise FormatoInvalido(f"{fuente}: encabezados inesperados {encabezados!r}")
    clasificadoras = encabezados[2:]

    registros: list[Registro] = []
    filas = tabla.select("tr.data")
    for fila in filas:
        celdas = fila.find_all("td", recursive=False)
        if len(celdas) != len(encabezados):
            raise FormatoInvalido(
                f"{fuente}: fila con {len(celdas)} celdas, se esperaban {len(encabezados)}"
            )
        tipo, entidad = _texto(celdas[0]), _texto(celdas[1])
        if not entidad:
            raise FormatoInvalido(f"{fuente}: fila sin nombre de entidad")
        for clasificadora, celda in zip(clasificadoras, celdas[2:]):
            cat = celda.select_one("td.categoria")
            if cat is None:
                continue
            nota = _texto(cat)
            if not nota:
                raise FormatoInvalido(f"{fuente}: categoría vacía en {entidad} / {clasificadora}")
            enlace = cat.find("a", href=True)
            url = enlace["href"].strip() if enlace else ""
            if url:
                cod = parse_qs(urlparse(url).query).get("codPeriodo", [periodo])[0]
                if cod != periodo:
                    raise FormatoInvalido(
                        f"{fuente}: el enlace de {entidad} indica periodo {cod}, no {periodo}"
                    )
            registros.append(Registro(periodo, corte, tipo, entidad, clasificadora, nota,
                                      _cambio(celda), url, fuente))

    if filas and not registros:
        raise FormatoInvalido(f"{fuente}: hay filas pero ninguna clasificación")
    claves = [(r.entidad, r.tipo_entidad, r.clasificadora) for r in registros]
    if len(claves) != len(set(claves)):
        raise FormatoInvalido(f"{fuente}: claves duplicadas en el periodo {periodo}")
    return registros


def leer_archivo(ruta: Path) -> list[dict]:
    """El nombre del archivo debe contener el código del periodo (p. ej. 202601.html, resumen_202601.xls)."""
    m = re.search(r"(\d{4}0[12])", ruta.stem)
    if not m:
        raise ValueError(f"{ruta.name}: el nombre no contiene el periodo AAAA01/AAAA02")
    return [asdict(r) for r in leer_tabla(decodificar(ruta.read_bytes()), m.group(1), ruta.name)]


def leer_periodos_disponibles(html: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    select = soup.select_one('select[name$="DdlPeriodos"]')
    if select is None:
        return []
    return [(o["value"], _texto(o)) for o in select.find_all("option") if PERIODO_RE.match(o.get("value", ""))]
