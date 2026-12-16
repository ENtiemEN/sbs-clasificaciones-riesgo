"""Rutas y constantes compartidas."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
RAW_HTML = RAW / "html"
RAW_XLS = RAW / "xls"
REF = DATA / "ref"
PROCESSED = DATA / "processed"
WEB_DATA = ROOT / "web" / "public" / "data"
BROWSER_PROFILE = ROOT / ".local" / "browser-profile"

URL_SBS = "https://www.sbs.gob.pe/app/iece/paginas/MostrarResumenClasificaciones.aspx"

AVISO_SBS = (
    "Las clasificaciones otorgadas por las empresas clasificadoras de riesgo (ECR) reflejan la opinión "
    "independiente de estas ECR; no representan la opinión de la SBS."
)
