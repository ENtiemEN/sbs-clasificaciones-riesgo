from pathlib import Path
import ast
import hashlib
import shutil
import textwrap

ROOT = Path('/home/ehjk/EHJK/proyectos/sbs-riesgos')
FILES = {}
FILES['src/__init__.py'] = ''
FILES['src/extractores/__init__.py'] = ''
FILES['requirements-pdf.txt'] = 'pypdf>=5\n'
FILES['src/extractores/comun.py'] = r'''
"""Extracción estricta del ratio de capital global en dos formatos conocidos."""
import calendar
import hashlib
import re
import unicodedata
from datetime import date

from pypdf import PdfReader

MESES = {'ene': 1, 'feb': 2, 'mar': 3, 'abr': 4, 'may': 5, 'jun': 6,
         'jul': 7, 'ago': 8, 'sep': 9, 'set': 9, 'oct': 10, 'nov': 11, 'dic': 12}
FECHA = re.compile(r'\b(ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic)\s*-\s*(\d{2}|\d{4})\b', re.I)
PORCENTAJE = re.compile(r'([+-]?\d+(?:[.,]\d+)?)\s*%')


def fecha_corte(mes, anio):
    numero = MESES[mes.lower()]
    anio = int(anio)
    if anio < 100:
        anio += 2000
    return date(anio, numero, calendar.monthrange(anio, numero)[1]).isoformat()


def extraer_tabla(ruta, *, pagina, entidad, clasificadora, extractor):
    lector = PdfReader(ruta)
    if len(lector.pages) < pagina:
        raise ValueError(f'{ruta.name}: falta la página {pagina}.')

    texto = unicodedata.normalize('NFKC', lector.pages[pagina - 1].extract_text() or '')
    lineas = [' '.join(linea.split()) for linea in texto.splitlines() if linea.strip()]

    # Cabecera temporal: se conserva su correspondencia con las columnas,
    # aunque el documento no presente los cortes en orden cronológico.
    cabeceras = [(i, FECHA.findall(linea)) for i, linea in enumerate(lineas)
                 if len(FECHA.findall(linea)) >= 2]
    filas = [(i, re.sub(r'^Ratio de Capital Global\s+', '', linea, flags=re.I))
             for i, linea in enumerate(lineas)
             if re.match(r'^Ratio de Capital Global\s+', linea, flags=re.I)]

    if len(cabeceras) != 1 or len(filas) != 1:
        raise ValueError(f'{ruta.name}, p. {pagina}: estructura no reconocida. '
                         'Se esperaba una cabecera temporal y una fila del ratio. Revisar PDF.')

    indice_cabecera, fechas_originales = cabeceras[0]
    indice_fila, contenido = filas[0]
    valores = PORCENTAJE.findall(contenido)
    resto = PORCENTAJE.sub('', contenido).strip()
    if indice_cabecera >= indice_fila or resto or len(valores) != len(fechas_originales):
        raise ValueError(f'{ruta.name}: las columnas y los porcentajes no coinciden. Revisar PDF.')

    fechas = [fecha_corte(mes, anio) for mes, anio in fechas_originales]
    if len(set(fechas)) != len(fechas):
        raise ValueError(f'{ruta.name}: fechas de corte repetidas.')

    huella = hashlib.sha256(ruta.read_bytes()).hexdigest()
    registros = []
    for fecha, valor in zip(fechas, valores):
        numero = float(valor.replace(',', '.'))
        if not 0 <= numero <= 100:
            raise ValueError(f'{ruta.name}: porcentaje fuera del rango de revisión del piloto.')
        registros.append({
            'entidad': entidad,
            'indicador': 'ratio_capital_global',
            'fecha_corte': fecha,
            'valor': numero,
            'unidad': 'porcentaje',
            'valor_original': valor + '%',
            'clasificadora': clasificadora,
            'documento': 'data/raw/pdf/' + ruta.name,
            'pagina': pagina,
            'sha256': huella,
            'extractor': extractor,
        })
    return registros
'''
FILES['src/extractores/qapaq_moodys.py'] = '''
from .comun import extraer_tabla


def extraer(ruta):
    return extraer_tabla(
        ruta, pagina=2, entidad="FINANCIERA QAPAQ",
        clasificadora="Moodys Local PE Clasificadora de Riesgo",
        extractor="qapaq_moodys_v1",
    )
'''
FILES['src/extractores/banbif_pcr.py'] = '''
from .comun import extraer_tabla


def extraer(ruta):
    return extraer_tabla(
        ruta, pagina=12, entidad="BANBIF",
        clasificadora="PCR (Pacific Credit Rating)",
        extractor="banbif_pcr_v1",
    )
'''
FILES['scripts/05_extraer_indicadores.py'] = '''
"""Piloto: extrae dos tablas PDF conocidas sin consultas de red."""
from pathlib import Path
import hashlib
import sys

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src.extractores.qapaq_moodys import extraer as extraer_qapaq
from src.extractores.banbif_pcr import extraer as extraer_banbif


def main():
    fuentes = [
        (RAIZ / "data/raw/pdf/qapaq_moodys_20260730.pdf", extraer_qapaq),
        (RAIZ / "data/raw/pdf/banbif_pcr_corte_20260630.pdf", extraer_banbif),
    ]
    registros = []
    huellas = set()
    for ruta, extractor in fuentes:
        if not ruta.exists():
            raise FileNotFoundError(f"No se encontró {ruta}")
        huella = hashlib.sha256(ruta.read_bytes()).hexdigest()
        if huella in huellas:
            raise ValueError(f"Documento duplicado en las fuentes: {ruta.name}")
        huellas.add(huella)
        filas = extractor(ruta)
        registros.extend(filas)
        print(f"{ruta.name}: {len(filas)} observaciones extraídas.")

    df = pd.DataFrame(registros)
    clave = ["entidad", "indicador", "fecha_corte"]
    if df.duplicated(clave).any():
        raise ValueError("Hay múltiples valores para una entidad, indicador y corte. "
                         "Revisar las fuentes; no se promedian ni se eliminan automáticamente.")
    df = df.sort_values(clave).reset_index(drop=True)
    salida = RAIZ / "data/processed/indicadores_financieros.csv"
    salida.parent.mkdir(parents=True, exist_ok=True)
    temporal = salida.with_suffix(".csv.tmp")
    df.to_csv(temporal, index=False, encoding="utf-8-sig")
    temporal.replace(salida)
    print(df[["entidad", "fecha_corte", "valor", "unidad", "pagina"]].to_string(index=False))
    print(f"\\nTotal: {len(df)} observaciones. CSV: {salida}")


if __name__ == "__main__":
    main()
'''
FILES['src/dashboard_indicadores.py'] = '''
"""Vista numérica independiente de los filtros de clasificación semestral."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


def mostrar(raiz):
    archivo = raiz / "data/processed/indicadores_financieros.csv"
    st.subheader("Ratio de capital global")
    st.caption("Porcentaje por fecha de corte financiero. Fuente: tablas de los informes PDF.")
    if not archivo.exists():
        st.info("Primero genera el CSV: python scripts/05_extraer_indicadores.py")
        return

    datos = pd.read_csv(archivo, dtype={"entidad": str, "documento": str})
    datos["fecha_corte"] = pd.to_datetime(datos["fecha_corte"], errors="raise")
    datos["valor"] = pd.to_numeric(datos["valor"], errors="raise")
    opciones = sorted(datos["entidad"].unique())
    seleccion = st.sidebar.multiselect("Entidades", opciones, default=opciones, key="num_entidades")
    if not seleccion:
        st.info("Selecciona al menos una entidad.")
        return
    datos = datos[datos["entidad"].isin(seleccion)].copy()
    fechas = sorted(datos["fecha_corte"].dt.strftime("%Y-%m-%d").unique())
    inicio = st.sidebar.selectbox("Desde (corte financiero)", fechas, index=0, key="num_desde")
    fin = st.sidebar.selectbox("Hasta (corte financiero)", fechas, index=len(fechas)-1, key="num_hasta")
    if inicio > fin:
        st.warning("La fecha inicial debe ser anterior o igual a la final.")
        return
    datos = datos[datos["fecha_corte"].between(inicio, fin)].sort_values(["entidad", "fecha_corte"])
    unir = st.sidebar.checkbox("Unir observaciones con líneas", value=False, key="num_lineas")

    columnas = st.columns(3)
    columnas[0].metric("Observaciones", len(datos))
    columnas[1].metric("Entidades", datos["entidad"].nunique())
    columnas[2].metric("Documentos", datos["sha256"].nunique())
    argumentos = dict(
        data_frame=datos, x="fecha_corte", y="valor", color="entidad",
        hover_data=["valor_original", "clasificadora", "documento", "pagina"],
        labels={"fecha_corte": "Corte financiero", "valor": "Ratio de capital global (%)", "entidad": "Entidad"},
    )
    figura = px.line(**argumentos, markers=True) if unir else px.scatter(**argumentos)
    figura.update_traces(marker={"size": 10})
    figura.update_yaxes(ticksuffix="%")
    st.plotly_chart(figura)
    st.caption("Los cortes disponibles son irregulares. No se agregan valores intermedios. "
               "Si activas las líneas, solo unen las observaciones. "
               "Las cifras proceden de informes de distintas clasificadoras; "
               "no se calculan promedios ni umbrales de riesgo.")

    tabla = datos.copy()
    tabla["fecha_corte"] = tabla["fecha_corte"].dt.strftime("%Y-%m-%d")
    st.subheader("Datos y trazabilidad")
    st.dataframe(tabla, hide_index=True)
    st.download_button("Descargar indicadores seleccionados", tabla.to_csv(index=False).encode("utf-8-sig"),
                       file_name="indicadores_seleccionados.csv", mime="text/csv", key="num_csv")

    st.subheader("Documentos de respaldo")
    for documento in sorted(datos["documento"].unique()):
        ruta = raiz / documento
        if ruta.is_file():
            st.download_button("Descargar " + Path(documento).name, ruta.read_bytes(),
                               file_name=ruta.name, mime="application/pdf", key="pdf_" + documento)
'''
FILES['README_indicadores.md'] = '''
# Piloto de indicadores financieros

## Ejecutar desde WSL con el entorno virtual activo

```bash
python -m pip install -r requirements-pdf.txt
python scripts/05_extraer_indicadores.py
python -m streamlit run app.py
```

En el dashboard selecciona **Indicadores financieros**. La vista de clasificaciones se conserva.

## Alcance y comprobación manual

Solo se procesa el ratio de capital global de dos documentos conocidos. No es todavía
un extractor universal ni una descarga automática. El texto de ambos PDF es extraíble;
este piloto no necesita OCR. El programa falla si cambia la estructura esperada.

Valores de referencia leídos de los PDF para contrastar la ejecución:

| Entidad | Página PDF | Cortes y porcentajes en orden cronológico |
|---|---|---|
| FINANCIERA QAPAQ | 2 | 2022-12-31: 9.35%; 2023-12-31: 12.08%; 2024-12-31: 12.23%; 2025-12-31: 18.49%; 2026-03-31: 20.76% |
| BANBIF | 12 | 2021-12-31: 13.7%; 2022-12-31: 14.0%; 2023-12-31: 14.7%; 2024-12-31: 14.9%; 2025-06-30: 14.9%; 2025-12-31: 16.4%; 2026-06-30: 15.0% |

Se esperan **12 observaciones**. Estos valores de referencia no alimentan el extractor:
el CSV se genera leyendo los PDF. El conteo es una comprobación de este piloto,
no un requisito general para todos los informes.

## Decisiones

- Un archivo original por documento; los dos Qapaq recibidos tienen el mismo SHA-256.
- Nombres locales descriptivos; no representan un periodo semestral asignado.
- Las fechas de corte proceden de las cabeceras de las tablas. Se usa el último día
  del mes que indica la fuente; no se confunden con la publicación o el comité.
- Los porcentajes se almacenan en puntos porcentuales: 20.76 equivale a 20.76%, no a 0.2076%.
- Cada registro conserva el valor original, la página (desde 1), el archivo, SHA-256,
  clasificadora y versión de extractor. La extracción conserva los redondeos del PDF.
- Fechas ordenadas antes de graficar; no se completa una frecuencia mensual o semestral.
- Columnas y porcentajes deben corresponder exactamente. Las fechas duplicadas,
  los conflictos y los valores fuera del rango de revisión 0-100 detienen el proceso.
  Ese rango es un control del piloto, no una afirmación de límites regulatorios.
- El CSV se reconstruye, no se añaden filas al anterior. Solo se reemplaza después
  de completar las validaciones; no elimina los CSV de clasificaciones.
- La definición observada se mantiene por fuente. Antes de ampliar las comparaciones
  se deben comprobar fórmulas, metodologías y revisiones; no se interpretan diferencias
  entre entidades como diferencias de clasificación.
- `RET` es retiro en el informe Moody's de Qapaq; no es un valor de este indicador.

## Fuentes locales

- `data/raw/pdf/qapaq_moodys_20260730.pdf`: tabla de indicadores, página 2;
  publicación del 30 de julio de 2026.
- `data/raw/pdf/banbif_pcr_corte_20260630.pdf`: indicadores financieros, página 12;
  estados financieros al 30 de junio de 2026, comité del 16 de septiembre de 2026.

No se ejecutó el extractor ni el dashboard durante la edición: los comandos quedan
a cargo del usuario. No se generó un CSV manual para simular una extracción exitosa.
'''

for relative, content in FILES.items():
    content = textwrap.dedent(content).lstrip('\n')
    if relative.endswith('.py'):
        ast.parse(content, filename=relative)
    destination = ROOT / relative
    if destination.exists():
        raise FileExistsError(f'No se sobrescribe un archivo existente sin revisarlo: {destination}')

app = ROOT / 'app.py'
old = app.read_text(encoding='utf-8')
marker = 'if not ARCHIVO.exists():'
assert old.count(marker) == 1
start = old.index(marker)
prefix = old[:start].replace('st.title("Clasificaciones de riesgo")', 'st.title("Dashboard de riesgo financiero")')
body = old[start:]
new = (prefix + '\ndef mostrar_clasificaciones():\n' + textwrap.indent(body.rstrip(), '  ')
       + '\n\n\nvista = st.sidebar.radio("Vista", ["Clasificaciones", "Indicadores financieros"])\n'
       + 'if vista == "Clasificaciones":\n  mostrar_clasificaciones()\n'
       + 'else:\n  from src.dashboard_indicadores import mostrar\n  mostrar(RAIZ)\n')
ast.parse(new, filename='app.py')

copies = [
    ('MLPE_Informe Final-PUBLICO-Financiera Qapaq-30.07.2026_RET FINAL.pdf', 'qapaq_moodys_20260730.pdf'),
    ('pe-pub-banbif-202606-fin.pdf', 'banbif_pcr_corte_20260630.pdf'),
]
for original, local in copies:
    source = Path('/mnt/c/Users/usuario/Downloads') / original
    target = ROOT / 'data/raw/pdf' / local
    if not source.is_file():
        raise FileNotFoundError(source)
    if target.exists() and source.read_bytes() != target.read_bytes():
        raise ValueError(f'El destino contiene otro documento: {target}')

backup = ROOT / 'work/backups/app_antes_indicadores.py'
backup.parent.mkdir(parents=True, exist_ok=True)
if backup.exists():
    raise FileExistsError(backup)
shutil.copy2(app, backup)

for original, local in copies:
    source = Path('/mnt/c/Users/usuario/Downloads') / original
    target = ROOT / 'data/raw/pdf' / local
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    assert hashlib.sha256(source.read_bytes()).digest() == hashlib.sha256(target.read_bytes()).digest()
    print('PDF copiado íntegramente:', target.name)

for relative, content in FILES.items():
    destination = ROOT / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(textwrap.dedent(content).lstrip('\n'), encoding='utf-8')
    print('Creado:', relative)
app.write_text(new, encoding='utf-8')
print('Editado: app.py. Sintaxis de los archivos Python revisada estáticamente.')
print('No se instalaron dependencias ni se ejecutaron los scripts o el dashboard.')
