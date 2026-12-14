from pathlib import Path
import ast
import textwrap

ROOT = Path('/home/ehjk/EHJK/proyectos/sbs-riesgos')
FILES = {}
FILES['src/extractores/agrobanco_apoyo.py'] = r'''
"""Piloto de tablas y contrastes narrativos de los dos informes A&A de 2026."""
import hashlib
import re
import unicodedata

from pypdf import PdfReader
from .comun import FECHA, PORCENTAJE, fecha_corte

MESES_LARGOS = {'enero': 'ene', 'febrero': 'feb', 'marzo': 'mar', 'abril': 'abr',
                'mayo': 'may', 'junio': 'jun', 'julio': 'jul', 'agosto': 'ago',
                'septiembre': 'sep', 'setiembre': 'set', 'octubre': 'oct',
                'noviembre': 'nov', 'diciembre': 'dic'}
MES = '(?:' + '|'.join(MESES_LARGOS) + ')'
NUM = r'\d+(?:[.,]\d+)?'


def extraer(ruta, metadata):
    reader = PdfReader(ruta)
    if len(reader.pages) != 9:
        raise ValueError('Formato AGROBANCO no reconocido: se esperan los informes piloto de 9 páginas.')
    texts = [unicodedata.normalize('NFKC', p.extract_text() or '') for p in reader.pages]
    if 'Agrobanco' not in texts[0]:
        raise ValueError('El PDF no identifica a Agrobanco en la portada.')
    codigo = metadata['periodo_fuente']
    if codigo not in ('202601', '202602'):
        raise ValueError('Este extractor piloto admite únicamente los informes revisados de 2026.')
    mes_portada = 'Marzo' if codigo == '202601' else 'Setiembre'
    if not re.search(r'Agrobanco\s*\|\s*' + mes_portada + r'\s+2026', texts[0], re.I):
        raise ValueError('El encabezado del informe no coincide con el periodo de adquisición.')
    huella = hashlib.sha256(ruta.read_bytes()).hexdigest()
    registros = []

    def agregar(fecha, valor, pagina, seccion, evidencia):
        numero = float(valor.replace(',', '.'))
        if not 0 <= numero <= 100:
            raise ValueError('Porcentaje fuera del rango de revisión del piloto.')
        registros.append({
            'entidad': 'AGROBANCO', 'indicador': 'ratio_capital_global',
            'fecha_corte': fecha, 'valor': numero, 'unidad': 'porcentaje',
            'valor_original': valor + '%', 'clasificadora': metadata['clasificadora'],
            'documento': metadata['documento'], 'pagina': pagina, 'sha256': huella,
            'extractor': 'agrobanco_apoyo_v1', 'periodo_fuente': codigo,
            'url_informe': metadata['url_informe'], 'seccion': seccion,
            'evidencia': evidencia,
        })

    for pagina, etiqueta, total, entidad_cols in [(1, 'Capital Global', 3, 3),
                                                (8, 'Ratio de Capital Global', 7, 5)]:
        lines = [' '.join(line.split()) for line in texts[pagina-1].splitlines() if line.strip()]
        headers = [(i, FECHA.findall(line)) for i, line in enumerate(lines) if len(FECHA.findall(line)) == total]
        rows = [(i, line) for i, line in enumerate(lines) if re.match('^' + etiqueta + r'\s+', line, re.I)]
        if len(headers) != 1 or len(rows) != 1:
            raise ValueError(f'Página {pagina}: no se reconoce una única tabla del ratio.')
        hi, fechas = headers[0]
        ri, row = rows[0]
        contenido = re.sub('^' + etiqueta + r'\s+', '', row, flags=re.I)
        values = PORCENTAJE.findall(contenido)
        if hi >= ri or len(values) != total or PORCENTAJE.sub('', contenido).strip():
            raise ValueError(f'Página {pagina}: no coinciden fechas y porcentajes.')
        if pagina == 8 and not any('Agrobanco Sistema Sistema' in line for line in lines):
            raise ValueError('No se identificó la separación entre columnas de entidad y sistema.')
        # En la página 8 las primeras 5 columnas son AGROBANCO; las 2 últimas
        # corresponden al sistema y NO se incorporan como datos de la entidad.
        for (mes, anio), valor in zip(fechas[:entidad_cols], values[:entidad_cols]):
            agregar(fecha_corte(mes, anio), valor, pagina,
                    'tabla_resumen' if pagina == 1 else 'tabla_detalle',
                    ' | '.join(lines[hi:hi+1]) + ' | ' + row)

    # Contrastes del texto: patrones específicos de los informes revisados.
    # No se considera que todas las cifras del documento midan este indicador.
    flat = ' '.join(texts[0].split())
    if codigo == '202601':
        patron = rf'a ({MES})\s+(20\d{{2}})\s+el indicador ascendió a\s+({NUM})%'
    else:
        patron = rf'indicador,?\s+a ({MES})\s+(20\d{{2}}),?\s+ascendió a\s+({NUM})%'
    matches = list(re.finditer(patron, flat, re.I))
    if len(matches) != 1:
        raise ValueError('No se reconoce el contraste de solvencia de la portada; revisar el texto.')
    match = matches[0]
    mes, anio, valor = match.groups()
    agregar(fecha_corte(MESES_LARGOS[mes.lower()], anio), valor, 1, 'texto_portada', match.group(0))

    flat = ' '.join(texts[6].split())
    flat = re.sub(r'\b(20\d)\s+(\d)\b', r'\1\2', flat)
    patron = (rf'el Ratio de Capital Global se incrementó,?\s+de\s+({NUM})%\s+a\s+({MES})\s+(20\d{{2}}),?'
              rf'\s+a\s+({NUM})%\s+a\s+({MES})\s+(20\d{{2}})')
    matches = list(re.finditer(patron, flat, re.I))
    if len(matches) != 1:
        raise ValueError('No se reconoce el contraste de la sección Capitalización, página 7.')
    match = matches[0]
    v1, m1, a1, v2, m2, a2 = match.groups()
    for valor, mes, anio in [(v1, m1, a1), (v2, m2, a2)]:
        agregar(fecha_corte(MESES_LARGOS[mes.lower()], anio), valor, 7, 'texto_capitalizacion', match.group(0))
    return registros
'''
FILES['scripts/07_integrar_agrobanco.py'] = r'''
"""Extrae evidencias, detecta discrepancias y publica únicamente cortes sin conflicto detectado."""
import argparse
import hashlib
from pathlib import Path
import sys

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from src.extractores.agrobanco_apoyo import extraer

CLAVE = ['entidad', 'indicador', 'fecha_corte']


def guardar(df, ruta):
    tmp = ruta.with_suffix('.csv.tmp')
    df.to_csv(tmp, index=False, encoding='utf-8-sig')
    tmp.replace(ruta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalogo', required=True, type=Path)
    args = parser.parse_args()
    catalogo_path = args.catalogo if args.catalogo.is_absolute() else RAIZ / args.catalogo
    catalogo = pd.read_csv(catalogo_path, dtype=str, keep_default_na=False, encoding='utf-8-sig')
    fuentes = catalogo[(catalogo['entidad'] == 'AGROBANCO') &
                       (catalogo['clasificadora'] == 'Apoyo y Asociados Internacionales') &
                       catalogo['estado_descarga'].isin(['descargado', 'existente', 'reutilizado_en_ejecucion'])]
    if set(fuentes['periodo_fuente']) != {'202601', '202602'} or len(fuentes) != 2:
        raise ValueError('Se necesitan exactamente las dos descargas piloto de AGROBANCO de 2026.')

    registros = []
    for meta in fuentes.to_dict('records'):
        ruta = (RAIZ / meta['documento']).resolve()
        if not ruta.is_relative_to((RAIZ / 'data/raw/pdf').resolve()):
            raise ValueError('El documento está fuera de la carpeta de PDF del proyecto.')
        if hashlib.sha256(ruta.read_bytes()).hexdigest() != meta['sha256']:
            raise ValueError('El PDF no coincide con la huella del catálogo.')
        filas = extraer(ruta, meta)
        registros.extend(filas)
        print(meta['periodo_fuente'], ':', len(filas), 'evidencias extraídas de tablas y texto.')

    evidencias = pd.DataFrame(registros)
    evidencias['valores_distintos'] = evidencias.groupby(CLAVE)['valor'].transform('nunique')
    evidencias['estado_revision'] = evidencias['valores_distintos'].map(
        lambda n: 'conflicto' if n > 1 else 'sin_discrepancias_detectadas')
    evidencias = evidencias.sort_values(CLAVE + ['periodo_fuente', 'pagina', 'seccion'])
    conflictos = evidencias[evidencias['estado_revision'].eq('conflicto')].copy()

    # Una fila representativa por corte no contradictorio. El CSV de evidencias
    # conserva TODAS las apariciones y fuentes, aunque el valor se repita.
    aptas = evidencias[evidencias['estado_revision'].eq('sin_discrepancias_detectadas')]
    aptas = aptas.sort_values(['periodo_fuente', 'pagina', 'seccion']).drop_duplicates(CLAVE, keep='last')
    base_path = RAIZ / 'data/processed/indicadores_financieros.csv'
    base = pd.read_csv(base_path, dtype={'fecha_corte': str}, encoding='utf-8-sig')
    if base['entidad'].eq('AGROBANCO').any() or base.duplicated(CLAVE).any():
        raise ValueError('La base piloto contiene AGROBANCO o claves duplicadas; revisar antes de integrar.')
    base['estado_revision'] = 'piloto_previo'
    consolidado = pd.concat([base, aptas], ignore_index=True).sort_values(CLAVE)
    if consolidado.duplicated(CLAVE).any():
        raise ValueError('Claves duplicadas en el consolidado.')

    salida = RAIZ / 'data/processed'
    guardar(evidencias, salida / 'agrobanco_evidencias.csv')
    guardar(conflictos, salida / 'indicadores_conflictos.csv')
    guardar(consolidado, salida / 'indicadores_financieros_consolidados.csv')
    print('\nCortes AGROBANCO encontrados:', evidencias[CLAVE].drop_duplicates().shape[0])
    print('Cortes con conflicto (excluidos de la serie):', conflictos[CLAVE].drop_duplicates().shape[0])
    print('Cortes AGROBANCO incorporados:', len(aptas))
    print('Total de observaciones consolidadas:', len(consolidado))
    if not conflictos.empty:
        print('\nDiscrepancias conservadas:')
        print(conflictos[['fecha_corte', 'valor', 'periodo_fuente', 'pagina', 'seccion']].to_string(index=False))
    print('\nCSV originales y PDF sin modificar. Sin discrepancias detectadas no equivale a certificación del dato.')


if __name__ == '__main__':
    main()
'''
FILES['src/dashboard_indicadores.py'] = '''
"""Vista de series numéricas y conflictos de las fuentes."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


def mostrar(raiz):
    carpeta = raiz / "data/processed"
    consolidado = carpeta / "indicadores_financieros_consolidados.csv"
    archivo = consolidado if consolidado.exists() else carpeta / "indicadores_financieros.csv"
    st.subheader("Ratio de capital global")
    st.caption("Porcentaje por corte financiero. Los valores contradictorios se conservan para revisión.")
    if not archivo.exists():
        st.info("Primero ejecuta python scripts/05_extraer_indicadores.py")
        return

    datos = pd.read_csv(archivo, keep_default_na=False, encoding="utf-8-sig")
    datos["fecha_corte"] = pd.to_datetime(datos["fecha_corte"], errors="raise")
    datos["valor"] = pd.to_numeric(datos["valor"], errors="raise")
    conflictos = pd.DataFrame(columns=datos.columns)
    ruta_conflictos = carpeta / "indicadores_conflictos.csv"
    if archivo == consolidado and ruta_conflictos.exists():
        conflictos = pd.read_csv(ruta_conflictos, keep_default_na=False, encoding="utf-8-sig")
        conflictos["fecha_corte"] = pd.to_datetime(conflictos["fecha_corte"], errors="raise")
    disponibles = pd.concat([datos[["entidad", "fecha_corte"]], conflictos[["entidad", "fecha_corte"]]])
    opciones = sorted(disponibles["entidad"].unique())
    seleccion = st.sidebar.multiselect("Entidades", opciones, default=opciones, key="num_entidades")
    if not seleccion:
        st.info("Selecciona al menos una entidad.")
        return
    disponibles = disponibles[disponibles["entidad"].isin(seleccion)]
    fechas = sorted(disponibles["fecha_corte"].dt.strftime("%Y-%m-%d").unique())
    inicio = st.sidebar.selectbox("Desde (corte financiero)", fechas, index=0, key="num_desde")
    fin = st.sidebar.selectbox("Hasta (corte financiero)", fechas, index=len(fechas)-1, key="num_hasta")
    if inicio > fin:
        st.warning("La fecha inicial debe ser anterior o igual a la final.")
        return
    datos = datos[datos["entidad"].isin(seleccion) & datos["fecha_corte"].between(inicio, fin)].sort_values(["entidad", "fecha_corte"])
    conflictos = conflictos[conflictos["entidad"].isin(seleccion) & conflictos["fecha_corte"].between(inicio, fin)].copy()
    unir = st.sidebar.checkbox("Unir observaciones con líneas", value=False, key="num_lineas")
    cortes_conflicto = conflictos.drop_duplicates(["entidad", "indicador", "fecha_corte"])

    columnas = st.columns(3)
    columnas[0].metric("Observaciones sin conflicto detectado", len(datos))
    columnas[1].metric("Entidades con observaciones", datos["entidad"].nunique())
    columnas[2].metric("Cortes en conflicto", len(cortes_conflicto))
    if not conflictos.empty:
        st.warning("Hay cifras contradictorias para los cortes indicados abajo. "
                   "Están excluidas de la serie principal; no se promedian ni se elige automáticamente una versión.")

    if not datos.empty:
        # Los cortes conflictivos se incorporan SOLO como huecos, nunca como valores.
        huecos = cortes_conflicto.copy()
        huecos["valor"] = float("nan")
        plot = pd.concat([datos, huecos], ignore_index=True).sort_values(["entidad", "fecha_corte"])
        argumentos = dict(
            data_frame=plot, x="fecha_corte", y="valor", color="entidad",
            hover_data=["valor_original", "clasificadora", "documento", "pagina"],
            labels={"fecha_corte": "Corte financiero", "valor": "Ratio de capital global (%)", "entidad": "Entidad"},
        )
        figura = px.line(**argumentos, markers=True) if unir else px.scatter(**argumentos)
        figura.update_traces(marker={"size": 10})
        if unir:
            figura.update_traces(connectgaps=False)
        figura.update_yaxes(ticksuffix="%")
        st.plotly_chart(figura)
    else:
        st.info("No hay observaciones sin conflicto detectado en este rango.")
    st.caption("No se agregan datos intermedios. Las líneas se interrumpen en los cortes conflictivos conocidos. "
               "Los cortes disponibles son irregulares. Sin discrepancias detectadas no significa dato certificado.")

    st.subheader("Datos y trazabilidad")
    tabla = datos.copy()
    tabla["fecha_corte"] = tabla["fecha_corte"].dt.strftime("%Y-%m-%d")
    st.dataframe(tabla, hide_index=True)
    st.download_button("Descargar indicadores seleccionados", tabla.to_csv(index=False).encode("utf-8-sig"),
                       file_name="indicadores_seleccionados.csv", mime="text/csv", key="num_csv")

    if not conflictos.empty:
        st.subheader("Conflictos pendientes de revisión")
        revision = conflictos.copy()
        revision["fecha_corte"] = revision["fecha_corte"].dt.strftime("%Y-%m-%d")
        columnas_revision = ["entidad", "fecha_corte", "valor_original", "periodo_fuente", "pagina", "seccion", "documento", "evidencia"]
        st.dataframe(revision[columnas_revision], hide_index=True)
        st.download_button("Descargar evidencias en conflicto", revision.to_csv(index=False).encode("utf-8-sig"),
                           file_name="conflictos_seleccionados.csv", mime="text/csv", key="num_conflictos")

    st.subheader("Documentos de respaldo")
    documentos = set(datos["documento"]) | set(conflictos["documento"])
    for documento in sorted(documentos):
        ruta = (raiz / documento).resolve()
        if ruta.is_relative_to((raiz / "data/raw/pdf").resolve()) and ruta.is_file():
            st.download_button("Descargar " + Path(documento).name, ruta.read_bytes(),
                               file_name=ruta.name, mime="application/pdf", key="pdf_" + documento)
'''
FILES['README_agrobanco.md'] = '''
# Integración de AGROBANCO y control de conflictos

Con .venv activo, desde la raíz del proyecto:

```bash
python scripts/07_integrar_agrobanco.py --catalogo data/raw/adquisicion/20261026T002256Z_0b253a/catalogo.csv
python -m streamlit run app.py
```

No requiere nuevas dependencias. El script 05 sigue generando la base piloto Qapaq/BANBIF.
El script 07 lee esa base y los dos PDF descargados del catálogo indicado. Si modificas
la base con 05, vuelve a ejecutar 07 para actualizar el consolidado.

## Resultados esperados de esta muestra

- 11 evidencias por PDF: 3 cifras de portada, 5 de detalle y 3 contrastes narrativos.
- 22 evidencias en total y 7 cortes diferentes de AGROBANCO.
- 2 cortes conflictivos excluidos del gráfico: diciembre 2025 y junio 2026.
- 5 cortes AGROBANCO sin discrepancias detectadas; 17 observaciones consolidadas
  contando las 12 del piloto anterior.

Las cifras de referencia, leídas de las tablas y texto de los documentos, son:

| Corte | Valor de tabla (%) | Observación |
|---|---|---|
| 2021-12-31 | 55.3 | Tabla detalle del informe de marzo |
| 2022-12-31 | 69.0 | Tabla detalle del informe de marzo |
| 2023-12-31 | 84.6 | Sin diferencia detectada entre tablas |
| 2024-12-31 | 74.1 | Sin diferencia detectada entre tablas y texto extraído |
| 2025-06-30 | 71.4 | Sin diferencia detectada entre tablas y texto extraído |
| 2025-12-31 | 77.6 / 81.0 | Conflicto entre tablas de informes y texto del propio informe de marzo |
| 2026-06-30 | 84.3 / 78.6 | Conflicto entre tablas y texto de la portada del informe de septiembre |

No se concluye que uno de esos valores sea correcto ni que exista una revisión formal.
Resolverlo requiere contrastar con fuente primaria y/o aclaración de la clasificadora.

## Archivos

- `data/processed/agrobanco_evidencias.csv`: todas las cifras y sus contextos originales.
- `data/processed/indicadores_conflictos.csv`: todas las evidencias de cortes con cifras distintas.
- `data/processed/indicadores_financieros_consolidados.csv`: base previa más los 5 cortes
  no contradictorios de AGROBANCO. El dashboard lo prioriza cuando existe.

Cada cifra conserva PDF, página, sección, periodo de adquisición, URL y SHA-256.
La página 8 tiene 5 columnas de AGROBANCO y 2 del sistema: las del sistema NO se
incorporan como datos de la entidad. Se revisan por separado portada y tabla detallada.
Los patrones narrativos son específicos de estos dos informes; esto no es un extractor
general de prosa. Un cambio de estructura detiene el procesamiento en vez de adivinar.

Varias apariciones iguales se representan una sola vez en la serie; todas se conservan
en evidencias. No se sobreescribe el CSV anterior ni se modifica un PDF. No se imputan
valores y las líneas no atraviesan los cortes conflictivos conocidos.

La edición incluyó revisión estática de sintaxis; el usuario ejecuta el script y dashboard.
'''

for rel, content in FILES.items():
    if rel.endswith('.py'):
        ast.parse(textwrap.dedent(content).lstrip('\n'), filename=rel)
    destino = ROOT / rel
    if destino.exists() and rel != 'src/dashboard_indicadores.py':
        raise FileExistsError(destino)

backup = ROOT / 'work/backups/dashboard_indicadores_antes_agrobanco.py'
if backup.exists():
    raise FileExistsError(backup)
backup.write_text((ROOT / 'src/dashboard_indicadores.py').read_text(encoding='utf-8'), encoding='utf-8')
for rel, content in FILES.items():
    destino = ROOT / rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(textwrap.dedent(content).lstrip('\n'), encoding='utf-8')
    print('Guardado:', rel)
print('Sintaxis revisada estáticamente. No se ejecutaron scripts de extracción ni el dashboard.')
