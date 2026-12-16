"""Base complementaria: "Indicadores Financieros" mensuales por entidad, publicados por la SBS.

Un Excel por mes y por tipo de empresa, con URL directa y estable:
  {BASE}/{año}/{Mes}/{código}-{mm}{año}.XLS

* Las filas se identifican por su etiqueta, nunca por su posición: la SBS cambió nombres y orden
  varias veces entre 2011 y 2026. Una fila con datos y etiqueta desconocida detiene el proceso.
* El nombre de la entidad se traduce con data/ref/mapa_entidades.csv, revisado a mano.
* El tipo de entidad es el del archivo donde aparece en ese mes, es decir, el que tenía entonces
  (la consulta de clasificaciones muestra el tipo ACTUAL en toda la serie, lo que filtraría el futuro).
"""
from __future__ import annotations

import csv
import io
import re
import time
import warnings
from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import PROCESSED, RAW, REF
from .normalize import clave

BASE = "https://intranet2.sbs.gob.pe/estadistica/financiera"
RAW_IND = RAW / "indicadores"
MESES = [("Enero", "en"), ("Febrero", "fe"), ("Marzo", "ma"), ("Abril", "ab"), ("Mayo", "my"), ("Junio", "jn"),
         ("Julio", "jl"), ("Agosto", "ag"), ("Setiembre", "se"), ("Octubre", "oc"), ("Noviembre", "no"),
         ("Diciembre", "di")]
ARCHIVOS = {  # código SBS: tipo de entidad en ese mes
    "B-2401": "Banco",
    "B-3301": "Financiera",
    "C-1301": "Caja Municipal de Ahorro y Crédito",
    "C-2301": "Caja Rural de Ahorro y Crédito",
    "C-4301": "Empresa de Créditos",
}
DESDE, HASTA = (2011, 1), (2026, 9)

# variable: patrón sobre la etiqueta normalizada con clave(). El orden importa.
ETIQUETAS: list[tuple[str | None, str]] = [
    ("capital_global", r"^RATIO DE CAPITAL GLOBAL"),
    ("apalancamiento", r"^PASIVO TOTAL CAPITAL SOCIAL Y RESERVAS"),
    ("morosidad_90d", r"^CREDITOS ATRASADOS CON MAS DE 90 DIAS"),
    ("morosidad_mn", r"^(CARTERA ATRASADA|CREDITOS ATRASADOS) (M N|MN)\b"),
    ("morosidad_me", r"^(CARTERA ATRASADA|CREDITOS ATRASADOS) (M E|ME)\b"),
    ("morosidad_ajustada", r"^CARTERA ATRASADA AJUSTADA"),
    ("alto_riesgo_ajustada", r"^CARTERA DE ALTO RIESGO AJUSTADA"),
    ("morosidad", r"^(CARTERA ATRASADA|CREDITOS ATRASADOS)( CRITERIO SBS)? CREDITOS DIRECTOS"),
    ("refinanciados", r"^CREDITOS REFINANCIADOS Y REESTRUCTURADOS"),
    ("alto_riesgo", r"^CARTERA DE ALTO RIESGO CREDITOS DIRECTOS"),
    ("provisiones", r"^PROVISIONES (CARTERA ATRASADA|CREDITOS ATRASADOS)"),
    ("gastos_admin", r"^GASTOS DE ADMINISTRACION"),
    ("gastos_margen", r"^GASTOS DE OPERACION"),
    ("ingresos_activo", r"^INGRESOS FINANCIEROS ?ANUALIZADOS ACTIVO"),
    (None, r"^INGRESOS FINANCIEROS INGRESOS TOTALES"),
    ("creditos_personal", r"^CREDITOS DIRECTOS (PERSONAL|EMPLEADOS)"),
    (None, r"^CREDITOS DIRECTOS NUMERO DE OFICINAS"),
    (None, r"^DEPOSITOS (NUMERO DE OFICINAS|CREDITOS DIRECTOS)"),
    ("roe", r"^UTILIDAD (NETA )?ANUALIZADA (SOBRE )?PATRIMONIO"),
    ("roa", r"^UTILIDAD (NETA )?ANUALIZADA (SOBRE )?ACTIVO"),
    ("liquidez_mn", r"^RATIO DE LIQUIDEZ (EN )?(M N|MN)\b"),
    ("liquidez_me", r"^RATIO DE LIQUIDEZ (EN )?(M E|ME)\b"),
    (None, r"^(CAJA Y BANCOS|POSICION GLOBAL|ADEUDOS|DISPONIBLE)"),
]
# Variables comparables entre las cuatro tipologías (las demás se guardan, pero no se modelan).
RATIOS = ["capital_global", "apalancamiento", "morosidad", "alto_riesgo", "provisiones", "gastos_margen",
          "ingresos_activo", "roe", "roa", "liquidez_mn", "liquidez_me"]


def meses(desde=DESDE, hasta=HASTA):
    a, m = desde
    while (a, m) <= hasta:
        yield a, m
        a, m = (a, m + 1) if m < 12 else (a + 1, 1)


def ruta(codigo: str, anio: int, mes: int, base: Path = RAW_IND) -> Path:
    return base / codigo / f"{codigo}_{anio}{mes:02d}.xls"


def descargar(pausa: float = 1.0) -> dict:
    """Descarga reanudable. Devuelve cuántos archivos se guardaron y cuáles no existen."""
    import requests

    s = requests.Session()
    nuevos, faltan = 0, []
    for codigo in ARCHIVOS:
        (RAW_IND / codigo).mkdir(parents=True, exist_ok=True)
        for anio, mes in meses():
            destino = ruta(codigo, anio, mes)
            if destino.exists():
                continue
            nombre, abr = MESES[mes - 1]
            url = f"{BASE}/{anio}/{nombre}/{codigo}-{abr}{anio}.XLS"
            for intento in range(4):
                try:
                    r = s.get(url, timeout=60)
                    break
                except requests.RequestException as e:
                    print(f"  {url}: {type(e).__name__}, reintento {intento + 1}", flush=True)
                    time.sleep(5 * (intento + 1))
            else:
                faltan.append(url)
                continue
            if r.status_code == 200 and r.content[:4] in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0"):
                destino.write_bytes(r.content)
                nuevos += 1
            else:
                faltan.append(f"{url} (HTTP {r.status_code})")
            time.sleep(pausa)
        print(f"  {codigo}: {len(list((RAW_IND / codigo).glob('*.xls')))} archivos", flush=True)
    return dict(nuevos=nuevos, faltan=faltan)


def variable(etiqueta: str) -> str | None:
    """Nombre canónico de una fila; None si se ignora a propósito; KeyError si es desconocida."""
    k = clave(etiqueta)
    for nombre, patron in ETIQUETAS:
        if re.search(patron, k):
            return nombre
    raise KeyError(etiqueta)


def nombre_fuente(texto) -> str:
    """Quita llamadas a notas ("B. BCI Perú***", "CMAC Piura 1/") y espacios repetidos."""
    k = re.sub(r"\(?\*+\)?|\s*\d+/\s*$", " ", str(texto))
    k = re.sub(r"(?<=\D)\d/\s*$", " ", k)
    return clave(k)


def _numero(v):
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except ValueError:
        return float("nan")


def _fecha(hoja: pd.DataFrame):
    for v in hoja.iloc[:6].to_numpy().ravel():
        if isinstance(v, datetime):
            return v.year, v.month
        m = re.search(r"AL \d+ DE ([A-Z]+) DE[L]? (\d{4})", clave(v)) if isinstance(v, str) else None
        if m:
            for i, (nombre, _) in enumerate(MESES, 1):
                if m.group(1) in (nombre.upper(), "SEPTIEMBRE" if i == 9 else nombre.upper()):
                    return int(m.group(2)), i
    return None


def leer(archivo: Path, codigo: str) -> tuple[pd.DataFrame, tuple[int, int] | None]:
    datos = archivo.read_bytes()
    motor = "openpyxl" if datos[:2] == b"PK" else "xlrd"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        hoja = pd.read_excel(io.BytesIO(datos), header=None, engine=motor)
    inicio = next(i for i in range(len(hoja)) if clave(str(hoja.iloc[i, 0])) == "SOLVENCIA")
    # El encabezado puede ocupar dos filas (bancos, 2011-2015) y repetir una entidad fuera de la tabla.
    columnas, total = {}, None
    for j in range(1, hoja.shape[1]):
        textos = [v for v in hoja.iloc[max(0, inicio - 5):inicio, j] if isinstance(v, str) and v.strip()
                  and not re.search(r"INDICADORES|PORCENTAJE|ACTUALIZADO|^AL \d", clave(v))]
        n = nombre_fuente(textos[-1]) if textos else ""
        if n.startswith(("TOTAL", "SERVICIOS FINANCIEROS TOTA")):
            total = total or j
        elif n and n not in columnas.values():
            columnas[j] = n
        elif not n and total is None and hoja.iloc[inicio:inicio + 25, j].map(lambda v: isinstance(v, (int, float)) and v == v).sum() >= 10:
            raise ValueError(f"{archivo.name}: la columna {j} tiene datos pero no nombre de entidad")
    filas: dict[str, dict] = {n: {} for n in columnas.values()}
    for i in range(inicio, len(hoja)):
        et = hoja.iloc[i, 0]
        if not isinstance(et, str) or not et.strip():
            continue
        if clave(et).startswith("NOTA"):
            break
        valores = {n: _numero(hoja.iloc[i, j]) for j, n in columnas.items()}
        if all(v != v for v in valores.values()):
            continue  # título de bloque
        try:
            var = variable(et)
        except KeyError:
            raise ValueError(f"{archivo.name}: fila con etiqueta desconocida {et!r}") from None
        if var:
            for n, v in valores.items():
                filas[n].setdefault(var, v)
    d = pd.DataFrame([dict(nombre_fuente=n, **v) for n, v in filas.items()])
    return d, _fecha(hoja)


def mapa() -> pd.DataFrame:
    with (REF / "mapa_entidades.csv").open(encoding="utf-8-sig", newline="") as f:
        return pd.DataFrame(list(csv.DictReader(f)))


def construir(base: Path = RAW_IND) -> pd.DataFrame:
    partes, avisos = [], []
    for codigo, tipo in ARCHIVOS.items():
        for anio, mes in meses():
            a = ruta(codigo, anio, mes, base)
            if not a.exists():
                continue
            d, fecha = leer(a, codigo)
            if fecha and fecha != (anio, mes):
                avisos.append(f"{a.name}: el Excel dice {fecha}")
            d.insert(0, "mes", f"{anio}-{mes:02d}")
            d.insert(1, "tipo", tipo)
            partes.append(d)
    t = pd.concat(partes, ignore_index=True)
    m = mapa()
    m["k"] = m["nombre_fuente"].map(clave)
    t = t.merge(m[["tipo", "k", "entidad_id"]], how="left", left_on=["tipo", "nombre_fuente"], right_on=["tipo", "k"])
    sin = t.loc[t["entidad_id"].isna(), ["tipo", "nombre_fuente"]].drop_duplicates()
    if len(sin):
        raise ValueError(f"Entidades sin revisar en mapa_entidades.csv:\n{sin.to_string(index=False)}")
    t = t.drop(columns="k")
    # Bancos y financieras no publican cartera de alto riesgo: es atrasada + refinanciada (definición SBS).
    calc = t["morosidad"] + t["refinanciados"]
    t["alto_riesgo"] = t["alto_riesgo"].fillna(calc)

    con = t[t["entidad_id"] != ""]
    vacias = con[RATIOS].isna().all(axis=1)
    con = con[~vacias]
    dup = con.duplicated(["mes", "entidad_id"], keep=False)
    if dup.any():
        raise ValueError(f"Dos filas para la misma entidad y mes:\n{con.loc[dup, ['mes', 'tipo', 'nombre_fuente', 'entidad_id']].to_string()}")
    con = con.sort_values(["entidad_id", "mes"]).reset_index(drop=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    con.to_parquet(PROCESSED / "indicadores.parquet", index=False)
    con.to_csv(PROCESSED / "indicadores.csv", index=False, encoding="utf-8-sig")
    for x in avisos:
        print("AVISO", x)
    return con
