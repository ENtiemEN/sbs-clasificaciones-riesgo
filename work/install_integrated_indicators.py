from pathlib import Path
import ast
import textwrap

ROOT = Path('/home/ehjk/EHJK/proyectos/sbs-riesgos')
FILES = {}
FILES['src/extractores/capital_global.py'] = r'''
"""Tablas identificadas por etiquetas y fechas, con contrastes narrativos AGROBANCO."""
from decimal import Decimal
import re
import unicodedata

from pypdf import PdfReader
from .comun import FECHA, PORCENTAJE, fecha_corte
from .agrobanco_apoyo import MESES_LARGOS, MES, NUM

VERSIONES = {'apoyo': 'capital_apoyo_v2', 'moodys': 'capital_moodys_v2', 'pcr': 'capital_pcr_v2'}


class Pendiente(ValueError):
    pass


def proveedor(clasificadora):
    texto = clasificadora.lower()
    return next((p for p in VERSIONES if p in texto), None)


def version(clasificadora):
    return VERSIONES.get(proveedor(clasificadora), 'sin_extractor_v1')


def normalizar(texto):
    return ' '.join(unicodedata.normalize('NFKC', texto).split())


def tablas_pagina(texto, entidad, marca):
    """No acepta filas de sector, proyecciones ni capital ajustado."""
    lineas = [normalizar(x) for x in texto.splitlines() if x.strip()]
    resultados = []
    for i, linea in enumerate(lineas):
        labels = r'(?:Ratio de )?Capital Global' if marca == 'apoyo' else r'Ratio de Capital Global'
        match = re.fullmatch(labels + r'\s+((?:[+-]?\d+(?:[.,]\d+)?\s*%\s*)+)', linea, re.I)
        if not match:
            continue
        valores = PORCENTAJE.findall(match.group(1))
        candidatas = [(j, FECHA.findall(header)) for j, header in enumerate(lineas[:i])
                      if len(FECHA.findall(header)) == len(valores)]
        if not candidatas:
            raise Pendiente('La fila del indicador no tiene una cabecera temporal inequívoca.')
        indice, fechas = candidatas[-1]
        # Dos cabeceras iguales en la misma página (PCR) son aceptables: se usa
        # la más cercana, manteniendo exactamente las columnas de esa tabla.
        contexto = ' '.join(lineas[max(0, indice - 4):i + 1])
        if re.search(r'proyecci[oó]n|proyectad|forecast', contexto, re.I):
            raise Pendiente('La tabla podría corresponder a una proyección; requiere revisión.')
        if marca == 'moodys' and not re.search(r'TABLA\s*1|Indicadores (?:Financieros|Clave)', texto, re.I):
            raise Pendiente('No se identificó el anexo de indicadores de Moody’s.')
        if marca == 'apoyo' and len(valores) > 3 and '(Miles de S/)' not in lineas[indice]:
            raise Pendiente('No se identificó la tabla financiera de Apoyo.')
        if entidad == 'AGROBANCO' and marca == 'apoyo' and len(valores) > 3:
            if len(valores) != 7 or not any(re.fullmatch(r'Agrobanco Sistema Sistema', x, re.I) for x in lineas):
                raise Pendiente('No se distingue la entidad de las columnas del sistema.')
            fechas, valores = fechas[:5], valores[:5]
        elif len({fecha_corte(m, a) for m, a in fechas}) != len(fechas):
            raise Pendiente('La tabla tiene fechas repetidas sin una separación reconocida de columnas.')
        for (mes, anio), valor in zip(fechas, valores):
            corte = fecha_corte(mes, anio)
            if int(corte[:4]) > 2026:
                raise Pendiente('Este extractor aún no valida tablas posteriores a 2026.')
            numero = Decimal(valor.replace(',', '.'))
            if not 0 <= numero <= 100:
                raise Pendiente('Porcentaje fuera del rango de revisión del piloto.')
            resultados.append(dict(fecha_corte=corte, valor=str(numero), valor_original=valor + '%',
                                   seccion='tabla_resumen' if not linea.lower().startswith('ratio') else 'tabla_detalle',
                                   evidencia=lineas[indice] + ' | ' + linea))
    return resultados


def extraer(ruta, meta):
    marca = proveedor(meta['clasificadora'])
    combinaciones = {'AGROBANCO': {'apoyo'}, 'BANBIF': {'moodys', 'pcr'},
                     'FINANCIERA QAPAQ': {'apoyo', 'moodys', 'pcr'}}
    if marca not in combinaciones.get(meta['entidad'], set()):
        raise Pendiente('No hay extractor compatible para esta entidad y clasificadora.')
    reader = PdfReader(ruta)
    textos = [unicodedata.normalize('NFKC', p.extract_text() or '') for p in reader.pages]
    if sum(map(len, textos)) < 100:
        raise Pendiente('El informe no contiene texto suficiente; puede requerir OCR.')
    identidad = {'AGROBANCO': r'Agrobanco|Banco Agropecuario', 'BANBIF': r'Banco Interamericano de Finanzas|Banbif',
                 'FINANCIERA QAPAQ': r'Financiera Qapaq'}[meta['entidad']]
    if not re.search(identidad, textos[0], re.I) or not re.search(r'\b2026\b', textos[0]):
        raise Pendiente('Identidad o año del informe fuera de los formatos revisados.')
    firmas = {'apoyo': r'aai\.com\.pe', 'pcr': r'ratingspcr\.com|Pacific Credit', 'moodys': r'Moody'}
    if not re.search(firmas[marca], textos[0], re.I):
        raise Pendiente('La clasificadora del documento no coincide con el catálogo.')
    registros = []
    for pagina, texto in enumerate(textos, 1):
        for fila in tablas_pagina(texto, meta['entidad'], marca):
            fila['pagina'] = pagina
            registros.append(fila)
    if not registros:
        raise Pendiente('No se encontró una tabla compatible del ratio de capital global.')

    if meta['entidad'] == 'AGROBANCO':
        flat = normalizar(textos[0])
        patrones = [rf'a ({MES})\s+(20\d{{2}})\s+el indicador ascendió a\s+({NUM})%',
                    rf'indicador,?\s+a ({MES})\s+(20\d{{2}}),?\s+ascendió a\s+({NUM})%']
        encontrados = [m for patron in patrones for m in re.finditer(patron, flat, re.I)]
        if len(encontrados) != 1:
            raise Pendiente('No se pudo contrastar el indicador con el texto de portada de AGROBANCO.')
        m = encontrados[0]
        mes, anio, valor = m.groups()
        registros.append(dict(fecha_corte=fecha_corte(MESES_LARGOS[mes.lower()], anio),
                               valor=str(Decimal(valor.replace(',', '.'))), valor_original=valor + '%', pagina=1,
                               seccion='texto_portada', evidencia=m.group(0)))
        patron = (rf'el Ratio de Capital Global se incrementó,?\s+de\s+({NUM})%\s+a\s+({MES})\s+(20\d{{2}}),?'
                  rf'\s+a\s+({NUM})%\s+a\s+({MES})\s+(20\d{{2}})')
        encontrados = []
        for pagina, texto in enumerate(textos, 1):
            flat = re.sub(r'\b(20\d)\s+(\d)\b', r'\1\2', normalizar(texto))
            encontrados.extend((pagina, m) for m in re.finditer(patron, flat, re.I))
        if len(encontrados) != 1:
            raise Pendiente('No se pudo contrastar la sección Capitalización de AGROBANCO.')
        pagina, m = encontrados[0]
        v1, m1, a1, v2, m2, a2 = m.groups()
        for valor, mes, anio in [(v1, m1, a1), (v2, m2, a2)]:
            registros.append(dict(fecha_corte=fecha_corte(MESES_LARGOS[mes.lower()], anio),
                                   valor=str(Decimal(valor.replace(',', '.'))), valor_original=valor + '%', pagina=pagina,
                                   seccion='texto_capitalizacion', evidencia=m.group(0)))
    for r in registros:
        r.update(entidad=meta['entidad'], indicador='ratio_capital_global', unidad='porcentaje',
                 clasificadora=meta['clasificadora'], documento=meta['documento'], sha256=meta['sha256'],
                 extractor=version(meta['clasificadora']), periodo_fuente=meta.get('periodo_fuente', ''),
                 url_informe=meta.get('url_informe', ''))
    return registros
'''
FILES['src/indicadores.py'] = r'''
"""Registro incremental de extracción y reconstrucción por fuente vigente."""
from collections import defaultdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from src.adquisicion.cache import Cache, ahora, escribir_csv, escribir_json, leer_csv, leer_json, pdf_valido
from src.extractores.capital_global import extraer, version

COLUMNAS = ['id_evidencia', 'entidad', 'indicador', 'fecha_corte', 'valor', 'unidad', 'valor_original',
            'clasificadora', 'documento', 'pagina', 'sha256', 'extractor', 'periodo_fuente', 'url_informe', 'seccion', 'evidencia']
ESTADOS = ['sha256', 'entidad', 'clasificadora', 'extractor', 'estado', 'motivo', 'fecha', 'cantidad']
GRUPO = ['entidad', 'indicador', 'clasificadora', 'fecha_corte']


def clave_doc(r):
    return (r.get('sha256', ''), r['entidad'], r['clasificadora'], r.get('extractor', version(r['clasificadora'])))


def estado_documentos(root, filas=None):
    filas = filas if filas is not None else leer_csv(root / 'data/busqueda/catalogo.csv')
    registro = {clave_doc(r): r for r in leer_csv(root / 'data/busqueda/procesamiento.csv')}
    resultado = []
    for fila in filas:
        item = dict(fila)
        reg = registro.get(clave_doc(item), {})
        item['procesamiento'] = reg.get('estado', 'pendiente')
        item['motivo'] = reg.get('motivo', 'Aún no se ha procesado este documento.')
        if not pdf_valido(root, fila):
            item.update(procesamiento='pendiente', motivo='Informe pendiente o archivo no verificado.')
        resultado.append(item)
    return resultado


def construir(root):
    """Filtra las versiones retiradas del catálogo, incluso antes de regenerar CSV."""
    estados = estado_documentos(root)
    activos = {clave_doc(r) for r in estados if r['procesamiento'] == 'procesado'}
    evidencias = [r for r in leer_csv(root / 'data/processed/indicadores_evidencias.csv') if clave_doc(r) in activos]
    grupos = defaultdict(list)
    for r in evidencias:
        grupos[tuple(r[k] for k in GRUPO)].append(r)
    serie, conflictos = [], []
    for clave, filas in sorted(grupos.items()):
        if len({Decimal(r['valor']) for r in filas}) > 1:
            conflictos.extend(filas)
        else:
            # La fila representativa no elimina ninguna evidencia de respaldo.
            fila = dict(sorted(filas, key=lambda r: (r['documento'], int(r['pagina']), r['seccion']))[0])
            fila['estado_revision'] = 'sin_discrepancias_detectadas'
            serie.append(fila)
    return serie, conflictos, evidencias, estados


def procesar_catalogo(root, progreso=lambda *a: None):
    root = Path(root)
    cache = Cache(root)
    cache.iniciar()
    catalogo = leer_csv(cache.carpeta / 'catalogo.csv')
    registro_path = cache.carpeta / 'procesamiento.csv'
    evidencia_path = root / 'data/processed/indicadores_evidencias.csv'
    registro = {clave_doc(r): r for r in leer_csv(registro_path)}
    historico = {r['id_evidencia']: r for r in leer_csv(evidencia_path)}
    unicos = {}
    for fila in catalogo:
        if pdf_valido(root, fila):
            unicos.setdefault(clave_doc(fila), fila)
    contador = 0
    for i, (clave, fila) in enumerate(unicos.items(), 1):
        progreso('procesando', f'Procesando informes ({i} de {len(unicos)})…')
        previo = registro.get(clave)
        if previo and previo['estado'] == 'pendiente':
            continue
        if previo and previo['estado'] == 'procesado':
            encontradas = [r for r in historico.values() if clave_doc(r) == clave]
            if len(encontradas) == int(previo['cantidad']):
                continue
        reg = dict(sha256=fila['sha256'], entidad=fila['entidad'], clasificadora=fila['clasificadora'],
                   extractor=version(fila['clasificadora']), fecha=ahora(), cantidad=0)
        try:
            nuevas = extraer(root / fila['documento'], fila)
            # Reemplazar solo las evidencias de esa versión de extractor y documento.
            historico = {k: r for k, r in historico.items() if clave_doc(r) != clave}
            for r in nuevas:
                identidad = [r.get(k, '') for k in COLUMNAS if k != 'id_evidencia']
                r['id_evidencia'] = hashlib.sha256(json.dumps(identidad, ensure_ascii=False).encode()).hexdigest()
                historico[r['id_evidencia']] = r
            reg.update(estado='procesado', motivo='', cantidad=len(nuevas))
            contador += 1
        except Exception as error:
            # No publicar filas parciales de una tabla ambigua o de un PDF inválido.
            reg.update(estado='pendiente', motivo=str(error), cantidad=0)
        registro[clave] = reg
        # Evidencias primero y registro después: una extracción incompleta no queda marcada como lista.
        escribir_csv(evidencia_path, historico.values(), COLUMNAS)
        escribir_csv(registro_path, registro.values(), ESTADOS)

    serie, conflictos, evidencias, estados = construir(root)
    destino = root / 'data/processed'
    escribir_csv(destino / 'indicadores_financieros.csv', serie, COLUMNAS + ['estado_revision'])
    escribir_csv(destino / 'indicadores_conflictos.csv', conflictos, COLUMNAS)
    total = len({clave_doc(r) for r in estados if r['procesamiento'] == 'procesado'})
    pendientes = len({clave_doc(r) for r in estados if r['procesamiento'] != 'procesado'})
    # Retirar derivados antiguos SOLO después de comprobar los valores piloto
    # y las 22 evidencias AGROBANCO frente a los CSV existentes.
    retirar_derivados(root, evidencias)
    return dict(documentos_procesados=total, documentos_pendientes=pendientes,
                nuevas_extracciones=contador, observaciones=len(serie),
                cortes_conflictivos=len({tuple(r[k] for k in GRUPO) for r in conflictos}))


def retirar_derivados(root, evidencias):
    control = root / '.local/busqueda/derivados_migrados.json'
    if control.exists():
        return
    viejo = root / 'data/processed/indicadores_financieros_consolidados.csv'
    agro = root / 'data/processed/agrobanco_evidencias.csv'
    if not viejo.exists() or not agro.exists():
        return
    iniciales = [r for r in leer_csv(viejo) if r['entidad'] != 'AGROBANCO']
    def k(r):
        return (r['entidad'], r['clasificadora'], r['fecha_corte'], Decimal(str(r['valor'])), r['sha256'])
    valores = {k(r) for r in evidencias}
    anteriores = leer_csv(agro)
    def evidencia_clave(r):
        return k(r) + (str(r['pagina']), r['seccion'])
    actuales = {evidencia_clave(r) for r in evidencias}
    if len(iniciales) != 12 or len(anteriores) != 22:
        return
    if not all(k(r) in valores for r in iniciales) or not all(evidencia_clave(r) in actuales for r in anteriores):
        return
    carpeta = (root / 'data/processed').resolve()
    for ruta in (viejo, agro):
        if ruta.resolve().parent != carpeta or ruta.is_symlink():
            raise ValueError('Ruta de limpieza fuera del directorio esperado.')
    escribir_json(control, {'fecha': ahora(), 'piloto_verificado': 12, 'evidencias_agrobanco_verificadas': 22})
    viejo.unlink()
    agro.unlink()
'''
FILES['src/dashboard_indicadores.py'] = '''
"""Series numéricas separadas por entidad y clasificadora."""
import pandas as pd
import plotly.express as px
import streamlit as st

from src.indicadores import construir, GRUPO
from src.adquisicion.cache import ENTIDADES, pdf_valido


def mostrar(root):
    st.subheader("Ratio de capital global")
    st.caption("Cada línea corresponde a una entidad y una clasificadora. No se mezclan ni promedian fuentes.")
    serie, conflictos, evidencias, estados = construir(root)
    seleccion = st.sidebar.multiselect("Entidades", ENTIDADES,
                                      default=ENTIDADES, key="indicadores_entidades")
    if not seleccion:
        st.info("Selecciona al menos una entidad.")
        return
    cobertura = [r for r in estados if r['entidad'] in seleccion]
    if cobertura:
        with st.expander("Estado de los informes", expanded=not serie):
            st.dataframe(pd.DataFrame([{'Entidad': r['entidad'], 'Clasificadora': r['clasificadora'],
                                       'Periodo': r['etiqueta_periodo'],
                                       'Indicadores': 'Procesados' if r['procesamiento'] == 'procesado' else 'Pendientes',
                                       'Observación': r['motivo']} for r in cobertura]), hide_index=True)
    todo = [r for r in serie + conflictos if r['entidad'] in seleccion]
    if not todo:
        st.info("No hay indicadores procesados para las entidades seleccionadas. "
                "Busca sus informes; los formatos no reconocidos quedarán como pendientes.")
        return
    fuentes = sorted({r['clasificadora'] for r in todo})
    filtro = st.sidebar.multiselect("Clasificadoras", fuentes, default=fuentes)
    todo = [r for r in todo if r['clasificadora'] in filtro]
    if not todo:
        st.info("Selecciona al menos una clasificadora con datos.")
        return
    fechas = sorted({r['fecha_corte'] for r in todo})
    a, b = st.sidebar.columns(2)
    inicio = a.selectbox("Desde", fechas, index=0)
    fin = b.selectbox("Hasta", fechas, index=len(fechas)-1)
    if inicio > fin:
        st.warning("La fecha inicial debe ser anterior o igual a la final.")
        return
    def elegida(r):
        return r['entidad'] in seleccion and r['clasificadora'] in filtro and inicio <= r['fecha_corte'] <= fin
    filas = [r for r in serie if elegida(r)]
    problemas = [r for r in conflictos if elegida(r)]
    claves_conflicto = {tuple(r[k] for k in GRUPO) for r in problemas}
    a, b, c = st.columns(3)
    a.metric("Observaciones", len(filas))
    b.metric("Series", len({(r['entidad'], r['clasificadora']) for r in filas}))
    c.metric("Cortes con discrepancias", len(claves_conflicto))
    if problemas:
        st.warning("Algunas cifras de la misma clasificadora se contradicen. "
                   "Esos cortes se conservan para revisión y no se dibujan como valores.")
    grafico = [dict(r) for r in filas]
    for clave in sorted(claves_conflicto):
        r = {k: v for k, v in zip(GRUPO, clave)}
        r.update(valor=float('nan'), valor_original='', pagina='', documento='')
        grafico.append(r)
    if filas:
        df = pd.DataFrame(grafico)
        df['fecha_corte'] = pd.to_datetime(df['fecha_corte'])
        df['valor'] = pd.to_numeric(df['valor'])
        nombres = {'Apoyo y Asociados Internacionales': 'Apoyo',
                   'Moodys Local PE Clasificadora de Riesgo': "Moody’s", 'PCR (Pacific Credit Rating)': 'PCR'}
        df['serie'] = df['entidad'] + ' · ' + df['clasificadora'].map(lambda x: nombres.get(x, x))
        df = df.sort_values(['serie', 'fecha_corte'])
        fig = px.line(df, x='fecha_corte', y='valor', color='serie', markers=True,
                      labels={'fecha_corte': 'Corte financiero', 'valor': 'Capital global (%)', 'serie': 'Fuente'},
                      hover_data={'valor_original': True, 'pagina': True})
        fig.update_traces(connectgaps=False)
        fig.update_yaxes(ticksuffix='%')
        fig.update_layout(legend={'orientation': 'h', 'y': -0.25})
        st.plotly_chart(fig)
    else:
        st.info("En este rango solo hay cifras con discrepancias pendientes de revisión.")
    st.caption("Los puntos son observaciones publicadas. No se generan datos intermedios. "
               "Las líneas se interrumpen en los cortes contradictorios conocidos. "
               "Diferencias entre clasificadoras pueden incluir precisión o criterios distintos.")
    seleccionadas = [r for r in evidencias if elegida(r)]
    with st.expander("Datos y documentos de respaldo"):
        tabla = pd.DataFrame(filas)
        columnas = ['entidad', 'clasificadora', 'fecha_corte', 'valor_original', 'unidad', 'pagina']
        if filas:
            st.dataframe(tabla[columnas], hide_index=True)
            st.download_button("Descargar indicadores", tabla.to_csv(index=False).encode('utf-8-sig'),
                               file_name='indicadores.csv', mime='text/csv', key='indicadores_csv')
        if problemas:
            st.markdown("**Discrepancias dentro de una misma fuente**")
            revision = pd.DataFrame(problemas)
            st.dataframe(revision[columnas + ['periodo_fuente', 'seccion', 'evidencia']], hide_index=True)
        docs = {}
        for r in seleccionadas:
            docs.setdefault(r['sha256'], r)
        for i, r in enumerate(docs.values()):
            if pdf_valido(root, r):
                st.download_button(f"Informe de {r['entidad']} · {nombres_fuente(r['clasificadora'])} · {r['periodo_fuente']}",
                                   (root / r['documento']).read_bytes(),
                                   file_name=f"{r['entidad']}_{r['periodo_fuente']}_{i+1}.pdf", mime='application/pdf', key='ind_pdf_' + r['sha256'])


def nombres_fuente(nombre):
    return {'Apoyo y Asociados Internacionales': 'Apoyo', 'Moodys Local PE Clasificadora de Riesgo': "Moody’s",
            'PCR (Pacific Credit Rating)': 'PCR'}.get(nombre, nombre)
'''
FILES['tests/test_indicadores.py'] = r'''
"""Pruebas sin red; las pruebas de PDF leen los originales, nunca los modifican."""
import csv
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.adquisicion.cache import Cache, COLUMNAS as CAT, escribir_csv
from src.extractores.capital_global import tablas_pagina, extraer, Pendiente, version
from src.indicadores import construir, procesar_catalogo, COLUMNAS, ESTADOS, GRUPO


class TablasTests(unittest.TestCase):
    def test_fechas_largas_y_sector_excluido(self):
        texto = ('Indicadores Dic-2024 Dic-2025\n'
                 'Ratio de Capital Global 12.2% 18.5%\n'
                 'Ratio de Capital Global (Sector) 19.5% 17.6%\n')
        r = tablas_pagina(texto, 'FINANCIERA QAPAQ', 'pcr')
        self.assertEqual([x['valor'] for x in r], ['12.2', '18.5'])
        self.assertEqual(r[-1]['fecha_corte'], '2025-12-31')

    def test_no_interpreta_proyecciones(self):
        with self.assertRaises(Pendiente):
            tablas_pagina('Proyecciones Dic-25 Jun-26\nRatio de Capital Global 18.5% 27.1%', 'BANBIF', 'pcr')

    def test_sin_cabecera_no_adivina(self):
        with self.assertRaises(Pendiente):
            tablas_pagina('Ratio de Capital Global 18.5% 20.0%', 'BANBIF', 'pcr')

    def test_no_usa_capital_ajustado(self):
        self.assertEqual(tablas_pagina('Dic-25\nRatio de Capital Global Ajustado 18.5%', 'BANBIF', 'pcr'), [])


class FuentesTests(unittest.TestCase):
    def test_fuentes_separadas_y_versiones_retiradas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fuentes = []
            evidencias = []
            registros = []
            for sha, marca, val in [('a', 'PCR (Pacific Credit Rating)', '15.0'),
                                    ('b', 'Moodys Local PE Clasificadora de Riesgo', '15.05')]:
                cat = {k: '' for k in CAT}
                cat.update(entidad='BANBIF', clasificadora=marca, sha256=sha, periodo_fuente='202602')
                fuentes.append(cat)
                e = {k: '' for k in COLUMNAS}
                e.update(cat, id_evidencia=sha, indicador='ratio_capital_global', fecha_corte='2026-06-30',
                         valor=val, pagina='1', extractor=version(marca))
                evidencias.append(e)
                registros.append(dict(sha256=sha, entidad='BANBIF', clasificadora=marca,
                                      extractor=version(marca), estado='procesado', motivo='', fecha='', cantidad=1))
            escribir_csv(root/'data/busqueda/catalogo.csv', fuentes, CAT)
            escribir_csv(root/'data/busqueda/procesamiento.csv', registros, ESTADOS)
            escribir_csv(root/'data/processed/indicadores_evidencias.csv', evidencias, COLUMNAS)
            with patch('src.indicadores.pdf_valido', return_value=True):
                serie, conflictos, _, _ = construir(root)
                self.assertEqual(len(serie), 2)
                self.assertEqual(conflictos, [])
                # Una versión ya no referenciada deja de alimentar la serie.
                escribir_csv(root/'data/busqueda/catalogo.csv', fuentes[:1], CAT)
                self.assertEqual(len(construir(root)[0]), 1)
                # Dos valores de la misma fuente sí son contradictorios.
                e = dict(evidencias[0], id_evidencia='c', valor='16.0')
                escribir_csv(root/'data/processed/indicadores_evidencias.csv', evidencias + [e], COLUMNAS)
                self.assertEqual(len(construir(root)[1]), 2)


class PdfActualesTests(unittest.TestCase):
    def test_catalogo_actual_y_agrobanco(self):
        root = Path(__file__).resolve().parent.parent
        path = root/'data/busqueda/catalogo.csv'
        if not path.exists():
            self.skipTest('No hay catálogo local.')
        with path.open(encoding='utf-8-sig', newline='') as f:
            filas = list(csv.DictReader(f))
        resultados = []
        for meta in filas:
            with self.subTest(entidad=meta['entidad'], fuente=meta['clasificadora'], periodo=meta['periodo_fuente']):
                r = extraer(root/meta['documento'], meta)
                self.assertTrue(r)
                resultados.extend(r)
        agro = [r for r in resultados if r['entidad']=='AGROBANCO']
        self.assertEqual(len(agro), 22)
        grupos = {}
        for r in agro:
            grupos.setdefault(r['fecha_corte'], set()).add(Decimal(r['valor']))
        self.assertEqual({d for d, v in grupos.items() if len(v)>1}, {'2025-12-31', '2026-06-30'})
        qapaq = [r for r in resultados if r['entidad']=='FINANCIERA QAPAQ' and 'Moodys' in r['clasificadora']]
        self.assertTrue(any(r['fecha_corte']=='2026-03-31' and Decimal(r['valor'])==Decimal('20.76') for r in qapaq))

    def test_incremental_sin_reextraer(self):
        root_real = Path(__file__).resolve().parent.parent
        path = root_real/'data/busqueda/catalogo.csv'
        if not path.exists():
            self.skipTest('No hay catálogo local.')
        with path.open(encoding='utf-8-sig', newline='') as f:
            origen = list(csv.DictReader(f))[:1]
        if not origen:
            self.skipTest('Catálogo vacío.')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            meta = dict(origen[0])
            destino = root/meta['documento']
            destino.parent.mkdir(parents=True)
            destino.write_bytes((root_real/meta['documento']).read_bytes())
            Cache(root).iniciar()
            escribir_csv(root/'data/busqueda/catalogo.csv', [meta], CAT)
            procesar_catalogo(root)
            with patch('src.indicadores.extraer', side_effect=AssertionError('No debe reextraer')):
                result = procesar_catalogo(root)
                self.assertEqual(result['nuevas_extracciones'], 0)


if __name__ == '__main__':
    unittest.main()
'''

# Se conservan los nombres de CLI existentes, pero ya no mantienen pipelines paralelos.
wrapper = '''
"""Compatibilidad: procesa el catálogo con el mismo servicio que Streamlit."""
from pathlib import Path
import argparse
import os
import sys

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from src.adquisicion.trabajos import bloqueo
from src.indicadores import procesar_catalogo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalogo', help='Compatibilidad: se usa el catálogo central de búsquedas.')
    parser.parse_args()
    fd = bloqueo(RAIZ)
    try:
        print(procesar_catalogo(RAIZ, lambda fase, mensaje: print(mensaje)))
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()
'''
FILES['scripts/05_extraer_indicadores.py'] = wrapper
FILES['scripts/07_integrar_agrobanco.py'] = wrapper

FILES['README_indicadores.md'] = '''
# Indicadores integrados con la búsqueda

Desde WSL y con .venv activo:

```bash
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

Busca una entidad y periodos. Después de descargar (o reutilizar) los PDF, el proceso
mostrará **Procesando informes**. Pulsa **Ver indicadores** para pasar a la serie de
esa entidad. No se necesitan los scripts de extracción separados.

La primera búsqueda procesa todo el catálogo local descargado; las siguientes solo
extraen documentos o versiones de extractor nuevos. La búsqueda sigue funcionando
si algunos formatos quedan pendientes. Los originales no se modifican.

## Datos

- `data/busqueda/procesamiento.csv`: resultado por documento, entidad, clasificadora
  y versión del extractor. Los motivos pendientes quedan visibles.
- `data/processed/indicadores_evidencias.csv`: historial de todas las cifras extraídas.
- `data/processed/indicadores_financieros.csv`: serie vigente, una fila por entidad,
  indicador, clasificadora y corte sin contradicción detectada.
- `data/processed/indicadores_conflictos.csv`: cifras contradictorias de la MISMA fuente.

La vista filtra las evidencias por los PDF vigentes del catálogo, no por los nombres
de archivo ni por el más reciente arbitrariamente. Un PDF repetido en dos periodos
se procesa una vez; la relación de ambos periodos se mantiene en el catálogo.
Las versiones anteriores quedan como evidencia, pero no alimentan una serie si ya
no están referenciadas en el catálogo actual.

## Reglas del piloto

Solo ratio de capital global y los formatos revisados de 2026 de AGROBANCO,
BANBIF y Financiera Qapaq. Se buscan etiquetas exactas y cabeceras de fechas;
se aceptan años de dos o cuatro dígitos. Se excluyen sector, sistema, indicadores
ajustados y proyecciones. Formatos desconocidos, tablas ambiguas o PDF sin texto
se registran como pendientes, sin publicar una extracción parcial.

Las cifras se almacenan como porcentajes: 15.05 representa 15.05%, conservando
su texto original. No se redondean para unir fuentes. Cada entidad y clasificadora
tiene su línea. Conflictos entre informes de la misma fuente quedan fuera del gráfico;
los huecos interrumpen las líneas. Las diferencias ENTRE clasificadoras permanecen
en líneas distintas. Sin contradicción detectada no significa dato certificado.

AGROBANCO mantiene los contrastes portada/tablas/texto de capitalización: 22 evidencias
en los dos informes revisados y conflictos en diciembre 2025 y junio 2026.
RET sigue siendo una clasificación retirada, no un dato numérico del indicador.

Los scripts 05 y 07 son accesos de compatibilidad al mismo servicio. El segundo ya
no importa un catálogo aparte: el catálogo central es la fuente de documentos activos.
Los CSV derivados antiguos `indicadores_financieros_consolidados.csv` y
`agrobanco_evidencias.csv` se eliminan solo tras contrastar las 12 observaciones
piloto y las 22 evidencias de AGROBANCO contra los nuevos datos. No se crean respaldos.

La UI escribe resultados solo desde el proceso de trabajo con bloqueo compartido;
los fragmentos de Streamlit solo leen el estado. Se conserva un único trabajo y diagnóstico.
La sintaxis se revisó durante la edición; el usuario ejecuta las pruebas y la aplicación.
'''

modificaciones = {}
p = ROOT / 'src/adquisicion/trabajos.py'
s = p.read_text(encoding='utf-8')
s = s.replace("'descargando', 'verificando'", "'descargando', 'verificando', 'procesando'")
old = "        return buscar(root, job['entidad'], job['periodos'], job.get('refrescar', False), progreso,\n                      solo_catalogo=job.get('solo_catalogo', False))"
new = """        resultado = buscar(root, job['entidad'], job['periodos'], job.get('refrescar', False), progreso,
                           solo_catalogo=job.get('solo_catalogo', False))
        if resultado['estado'] in ('completado', 'sin_resultados', 'parcial'):
            from src.indicadores import procesar_catalogo
            try:
                resultado['indicadores'] = procesar_catalogo(root, progreso)
            except Exception as error:
                diagnostico(root, error)
                resultado['indicadores'] = {'error': 'No se pudo completar el procesamiento. Los informes descargados se conservan.'}
        return resultado"""
assert s.count(old) == 1
s = s.replace(old, new)
modificaciones[p] = s

p = ROOT / 'app.py'
s = p.read_text(encoding='utf-8')
old = 'vista = st.sidebar.radio("Vista", ["Buscar informes", "Clasificaciones", "Indicadores financieros"])'
new = '''if "ir_indicadores" in st.session_state:
  st.session_state["indicadores_entidades"] = [st.session_state.pop("ir_indicadores")]
  st.session_state["vista_principal"] = "Indicadores financieros"
vista = st.sidebar.radio("Vista", ["Buscar informes", "Clasificaciones", "Indicadores financieros"], key="vista_principal")'''
assert s.count(old) == 1
s = s.replace(old, new)
modificaciones[p] = s

p = ROOT / 'src/busqueda_informes.py'
s = p.read_text(encoding='utf-8')
s = s.replace('from src.adquisicion.cache import Cache, ENTIDADES, pdf_valido',
              'from src.adquisicion.cache import Cache, ENTIDADES, pdf_valido\nfrom src.indicadores import construir, estado_documentos')
old = '    visibles = []\n    for fila in filas:'
new = '''    procesados = estado_documentos(root, filas)
    _, conflictos, _, _ = construir(root)
    conflictivos = {r["sha256"] for r in conflictos}
    disponibles = {(r["sha256"], r["entidad"], r["clasificadora"]): r for r in procesados}
    if not activo:
        if job.get("indicadores", {}).get("error"):
            st.warning(job["indicadores"]["error"])
        if st.button("Ver indicadores", key="ver_indicadores_busqueda"):
            st.session_state["ir_indicadores"] = job["entidad"]
            st.rerun()
    visibles = []
    for fila in filas:'''
assert s.count(old) == 1
s = s.replace(old, new)
old = '                         "Informe": disponible, "Consultado": fecha_visible(fila.get("fecha_adquisicion_utc"))})'
new = '''                         "Informe": disponible,
                         "Indicadores": ("Con discrepancias" if fila.get("sha256") in conflictivos else
                                          "Procesados" if disponibles.get((fila.get("sha256"), fila["entidad"], fila["clasificadora"]), {}).get("procesamiento") == "procesado" else "Pendientes"),
                         "Consultado": fecha_visible(fila.get("fecha_adquisicion_utc"))})'''
assert s.count(old) == 1
s = s.replace(old, new)
s = s.replace('"Los indicadores financieros de los PDF se procesan en una etapa separada."',
              '"Los indicadores se procesan al finalizar la búsqueda; los formatos no reconocidos quedan pendientes."')
modificaciones[p] = s

for rel, content in FILES.items():
    if rel.endswith('.py'):
        ast.parse(textwrap.dedent(content).lstrip('\n'), filename=rel)
    if (ROOT / rel).exists() and rel not in ('src/dashboard_indicadores.py', 'scripts/05_extraer_indicadores.py',
                                           'scripts/07_integrar_agrobanco.py', 'README_indicadores.md'):
        raise FileExistsError(rel)
for p, s in modificaciones.items():
    ast.parse(s, filename=str(p))
for rel, content in FILES.items():
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(content).lstrip('\n'), encoding='utf-8')
    print('Guardado:', rel)
for p, s in modificaciones.items():
    p.write_text(s, encoding='utf-8')
    print('Actualizado:', p.relative_to(ROOT))
print('Sintaxis revisada. No se ejecutaron extractores, pruebas, navegador ni dashboard.')
