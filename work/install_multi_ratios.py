from pathlib import Path
import ast
import textwrap

ROOT = Path('/home/ehjk/EHJK/proyectos/sbs-riesgos')
FILES = {}
FILES['src/catalogo_indicadores.py'] = r'''
"""Medidas distintas, aunque compartan área o nombres parecidos."""
from src.extractores.capital_global import version as version_capital, proveedor

CATALOGO = {}


def registrar(codigo, area, nombre, descripcion, aliases=()):
    CATALOGO[codigo] = dict(area=area, nombre=nombre, descripcion=descripcion,
                            unidad='porcentaje', aliases=aliases, revision=1)


registrar('ratio_capital_global', 'Solvencia', 'Ratio de capital global',
          'Capital global publicado por la fuente. Los puntos contradictorios se conservan para revisión.')
registrar('liquidez_mn', 'Liquidez', 'Liquidez en moneda nacional',
          'Ratio de liquidez en moneda nacional, según la definición del informe.',
          ('ratio de liquidez mn', 'ratio de liquidez en m n', 'ratio de liquidez mn sbs'))
registrar('liquidez_me', 'Liquidez', 'Liquidez en moneda extranjera',
          'Ratio de liquidez en moneda extranjera, según la definición del informe.',
          ('ratio de liquidez me', 'ratio de liquidez en m e', 'ratio de liquidez me sbs'))
for codigo, nombre, aliases in [
    ('roe', 'ROE — según el informe', ('roe',)),
    ('roa', 'ROA — según el informe', ('roa',)),
    ('roae', 'ROAE — periodo no especificado en la etiqueta', ('roae',)),
    ('roaa', 'ROAA — periodo no especificado en la etiqueta', ('roaa',)),
    ('roe_sbs', 'ROE SBS', ('roe sbs',)),
    ('roa_sbs', 'ROA SBS', ('roa sbs',)),
    ('roae_12m', 'ROAE — últimos 12 meses', ('roae 12m',)),
    ('roaa_12m', 'ROAA — últimos 12 meses', ('roaa 12m',)),
]:
    registrar(codigo, 'Rentabilidad', nombre,
              'Se conserva la etiqueta de rentabilidad y su nota metodológica; no se convierte en otro ratio.', aliases)
registrar('cartera_atrasada_creditos_directos', 'Calidad de cartera', 'Cartera atrasada / créditos directos',
          'Proporción publicada de cartera atrasada respecto a créditos directos.',
          ('cartera atrasada creditos directos',))
registrar('cartera_alto_riesgo_creditos_directos', 'Calidad de cartera', 'Cartera de alto riesgo / créditos directos',
          'Cartera de alto riesgo con denominador créditos directos; no se mezcla con otros denominadores.',
          ('cartera de alto riesgo creditos directos', 'cartera alto riesgo creditos directos'))
registrar('cartera_alto_riesgo_colocaciones_brutas', 'Calidad de cartera', 'Cartera de alto riesgo / colocaciones brutas',
          'Cartera de alto riesgo con denominador colocaciones brutas.',
          ('cartera de alto riesgo colocaciones brutas', 'cartera alto riesgo colocaciones brutas'))
registrar('cartera_problema_colocaciones_brutas', 'Calidad de cartera', 'Cartera problema / colocaciones brutas',
          'Cartera problema, manteniendo el nombre usado por la fuente; no se convierte en cartera de alto riesgo.',
          ('cartera problema colocaciones brutas',))
registrar('provisiones_cartera_atrasada', 'Cobertura', 'Provisiones / cartera atrasada',
          'Cobertura publicada de cartera atrasada. Puede superar el 100%.',
          ('provisiones cartera atrasada', 'stock provisiones cartera atrasada'))
registrar('provisiones_cartera_alto_riesgo', 'Cobertura', 'Provisiones / cartera de alto riesgo',
          'Cobertura de cartera de alto riesgo; se conserva el numerador original de cada fuente.',
          ('provisiones cartera de alto riesgo', 'provisiones cartera alto riesgo', 'stock provisiones cartera alto riesgo'))
registrar('provisiones_cartera_problema', 'Cobertura', 'Provisiones / cartera problema',
          'Cobertura de cartera problema; no se mezcla con otros denominadores.',
          ('provisiones cartera problema', 'stock provisiones cartera problema'))

AREAS = ['Solvencia', 'Liquidez', 'Rentabilidad', 'Calidad de cartera', 'Cobertura']


def version_indicador(clasificadora, indicador):
    if indicador == 'ratio_capital_global':
        return version_capital(clasificadora)
    marca = proveedor(clasificadora) or 'sin_formato'
    return f"ratios_{marca}_{indicador}_v{CATALOGO[indicador]['revision']}"


def nombre(codigo):
    return CATALOGO.get(codigo, {}).get('nombre', codigo)
'''
FILES['src/extractores/ratios.py'] = r'''
"""Extrae ratios independientemente; no considera equivalentes medidas distintas."""
from decimal import Decimal, InvalidOperation
import re
import unicodedata

from pypdf import PdfReader
from src.catalogo_indicadores import CATALOGO, version_indicador
from .capital_global import Pendiente, proveedor, normalizar
from .comun import FECHA, PORCENTAJE, fecha_corte


def etiqueta_normalizada(texto):
    texto = re.sub(r'\(\d+\)', '', texto)
    texto = ''.join(c for c in unicodedata.normalize('NFKD', texto) if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', texto.lower()).split())


def identificar(label, texto):
    etiqueta = etiqueta_normalizada(label)
    if etiqueta in ('roae', 'roaa') and '*' in label:
        if re.search(r'\*\s*[UÚuú]ltimos\s+12\s+meses', texto):
            return etiqueta + '_12m'
        # El asterisco requiere revisión antes de afirmar su ventana temporal.
        return etiqueta
    return next((codigo for codigo, dato in CATALOGO.items() if etiqueta in dato['aliases']), None)


def notas_de_tabla(texto, label):
    lineas = [normalizar(x) for x in texto.splitlines() if x.strip()]
    notas = []
    for numero in re.findall(r'\((\d+)\)', label):
        notas.extend(x for x in lineas if re.match(r'^\(' + numero + r'\)\s+', x))
    if '*' in label:
        notas.extend(x for x in lineas if re.match(r'^\*\s*[UÚuú]ltimos', x))
    return ' | '.join(dict.fromkeys(notas))


def variante(codigo, marca, notas):
    if codigo.endswith('_12m'):
        return 'ultimos_12_meses'
    if codigo in ('roe_sbs', 'roa_sbs'):
        return 'sbs_reportado'
    if codigo in ('roe', 'roa') and marca == 'apoyo':
        if not re.search(r'Utilidad anualizada.*Prom.*Diciembre', notas, re.I):
            raise Pendiente('No se identificó la nota de anualización y promedio de diciembre de este ratio.')
        return 'anualizado_promedio_diciembre'
    return 'reportado'


def extraer_medidas_pagina(texto, entidad, marca, solicitadas):
    """Devuelve evidencias y errores por medida; las ausencias no son ceros."""
    resultados = {codigo: [] for codigo in solicitadas}
    errores = {}
    lineas = [normalizar(x) for x in texto.splitlines() if x.strip()]
    detalle = any(re.fullmatch(r'Ratio de Capital Global\s+(?:[+-]?\d+(?:[.,]\d+)?\s*%\s*)+', x, re.I) for x in lineas)
    if not detalle:
        return resultados, errores, False
    if marca == 'moodys' and not re.search(r'TABLA\s*1|Indicadores (?:Financieros|Clave)', texto, re.I):
        return resultados, {c: 'No se identifica el anexo de indicadores de Moody’s.' for c in solicitadas}, False
    for i, linea in enumerate(lineas):
        # La primera cifra debe estar expresada como porcentaje o ausencia.
        # 12M y los números de las notas no se interpretan como valores.
        match = re.match(r'^(.*?)\s+((?:[+-]?\d+(?:[.,]\d+)?\s*%|n\.d\.|n/d|N\.A\.|[-–—])(?:\s.*|$))$', linea, re.I)
        if not match:
            continue
        label, contenido = match.groups()
        codigo = identificar(label, texto)
        if codigo not in resultados:
            continue
        try:
            if re.search(r'Sector|Sistema|Total BM|ajustad|proyecci[oó]n|forecast', label, re.I):
                continue
            if codigo in ('roae', 'roaa') and '*' in label:
                raise Pendiente('La etiqueta tiene un asterisco sin una nota temporal reconocida.')
            if not re.fullmatch(r'(?:[+-]?\d+(?:[.,]\d+)?\s*%\s*)+', contenido):
                raise Pendiente('La fila contiene cifras ausentes o valores no reconocidos; requiere revisión.')
            valores = PORCENTAJE.findall(contenido)
            headers = [(j, FECHA.findall(x)) for j, x in enumerate(lineas[:i]) if len(FECHA.findall(x)) >= 2]
            if not headers:
                raise Pendiente('No se encontró una cabecera temporal antes de la fila.')
            indice, fechas = headers[-1]
            if len(fechas) != len(valores):
                raise Pendiente('La cantidad de fechas no coincide con los porcentajes de esta fila.')
            contexto = ' '.join(lineas[max(0, indice - 4):i + 1])
            if re.search(r'proyecci[oó]n|proyectad|forecast', contexto, re.I):
                raise Pendiente('La tabla puede contener proyecciones.')
            if marca == 'apoyo' and '(Miles de S/)' not in lineas[indice]:
                raise Pendiente('No se identificó la tabla detallada de Apoyo.')
            if entidad == 'AGROBANCO' and marca == 'apoyo':
                if len(fechas) != 7 or not any(re.fullmatch(r'Agrobanco Sistema Sistema', x, re.I) for x in lineas):
                    raise Pendiente('No se distinguen las columnas de la entidad y del sistema.')
                fechas, valores = fechas[:5], valores[:5]
            cortes = [fecha_corte(m, a) for m, a in fechas]
            if len(set(cortes)) != len(cortes):
                raise Pendiente('Hay fechas repetidas sin separación de columnas reconocida.')
            if any(int(c[:4]) > 2026 for c in cortes):
                raise Pendiente('Cortes posteriores a los formatos revisados.')
            notas = notas_de_tabla(texto, label)
            metodo = variante(codigo, marca, notas)
            nuevas = []
            for corte, valor in zip(cortes, valores):
                numero = Decimal(valor.replace(',', '.'))
                if not numero.is_finite():
                    raise Pendiente('Valor numérico no finito.')
                nuevas.append(dict(indicador=codigo, fecha_corte=corte, valor=str(numero), valor_original=valor + '%',
                                   nombre_original=label, notas_metodologicas=notas, variante=metodo,
                                   definicion=CATALOGO[codigo]['descripcion'], unidad='porcentaje', seccion='tabla_detalle',
                                   evidencia=lineas[indice] + ' | ' + linea))
            resultados[codigo].extend(nuevas)
        except (Pendiente, InvalidOperation, ValueError) as error:
            errores[codigo] = str(error)
    return resultados, errores, True


def extraer_ratios(ruta, meta, solicitadas):
    marca = proveedor(meta['clasificadora'])
    resultados = {c: dict(estado='no_publicado', motivo='No se publica esta medida en la tabla compatible.', filas=[]) for c in solicitadas}
    permitidas = {'AGROBANCO': {'apoyo'}, 'BANBIF': {'moodys', 'pcr'}, 'FINANCIERA QAPAQ': {'apoyo', 'moodys', 'pcr'}}
    try:
        if marca not in permitidas.get(meta['entidad'], set()):
            raise Pendiente('Combinación de entidad y clasificadora no soportada.')
        textos = [unicodedata.normalize('NFKC', p.extract_text() or '') for p in PdfReader(ruta).pages]
        identidades = {'AGROBANCO': r'Agrobanco|Banco Agropecuario', 'BANBIF': r'Banco Interamericano de Finanzas|Banbif',
                       'FINANCIERA QAPAQ': r'Financiera Qapaq'}
        firmas = {'apoyo': r'aai\.com\.pe', 'pcr': r'ratingspcr\.com|Pacific Credit', 'moodys': r'Moody'}
        if not textos or sum(map(len, textos)) < 100:
            raise Pendiente('PDF sin texto suficiente; puede requerir OCR.')
        if not re.search(identidades[meta['entidad']], textos[0], re.I) or not re.search(firmas[marca], textos[0], re.I):
            raise Pendiente('La identidad o clasificadora del PDF no coincide con el catálogo.')
        if not re.search(r'\b2026\b', textos[0]):
            raise Pendiente('El informe está fuera de los formatos revisados de 2026.')
        tablas = 0
        errores = {}
        for pagina, texto in enumerate(textos, 1):
            datos, fallos, compatible = extraer_medidas_pagina(texto, meta['entidad'], marca, solicitadas)
            tablas += int(compatible)
            errores.update(fallos)
            for codigo, filas in datos.items():
                for r in filas:
                    r.update(entidad=meta['entidad'], clasificadora=meta['clasificadora'], documento=meta['documento'],
                             sha256=meta['sha256'], pagina=pagina, extractor=version_indicador(meta['clasificadora'], codigo),
                             periodo_fuente=meta.get('periodo_fuente', ''), url_informe=meta.get('url_informe', ''))
                resultados[codigo]['filas'].extend(filas)
        if not tablas:
            raise Pendiente('No se identificó una tabla financiera compatible; no se puede afirmar ausencia de indicadores.')
        for codigo, resultado in resultados.items():
            if codigo in errores:
                resultado.update(estado='pendiente', motivo=errores[codigo], filas=[])
            elif resultado['filas']:
                resultado.update(estado='procesado', motivo='')
        return resultados
    except Exception as error:
        return {c: dict(estado='pendiente', motivo=str(error), filas=[]) for c in solicitadas}
'''
FILES['src/indicadores.py'] = r'''
"""Evidencias y estado por documento, indicador y versión, sin duplicar pipelines."""
from collections import defaultdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from src.adquisicion.cache import Cache, ahora, escribir_csv, escribir_json, leer_csv, pdf_valido
from src.extractores.capital_global import extraer, version
from src.extractores.ratios import extraer_ratios
from src.catalogo_indicadores import CATALOGO, version_indicador

CAPITAL = 'ratio_capital_global'
COLUMNAS = ['id_evidencia', 'entidad', 'indicador', 'fecha_corte', 'valor', 'unidad', 'valor_original',
            'clasificadora', 'documento', 'pagina', 'sha256', 'extractor', 'periodo_fuente', 'url_informe', 'seccion', 'evidencia',
            'variante', 'nombre_original', 'definicion', 'notas_metodologicas']
ESTADOS = ['sha256', 'entidad', 'clasificadora', 'extractor', 'estado', 'motivo', 'fecha', 'cantidad', 'indicador']
GRUPO = ['entidad', 'indicador', 'clasificadora', 'fecha_corte', 'variante']


def clave_doc(r):
    return (r.get('sha256', ''), r['entidad'], r['clasificadora'], r.get('extractor') or version(r['clasificadora']))


def clave_medida(r):
    codigo = r.get('indicador') or CAPITAL
    return (r.get('sha256', ''), r['entidad'], r['clasificadora'], codigo,
            r.get('extractor') or version_indicador(r['clasificadora'], codigo))


def normalizar_evidencia(r):
    r = dict(r)
    r['indicador'] = r.get('indicador') or CAPITAL
    r['variante'] = r.get('variante') or 'reportado'
    r['nombre_original'] = r.get('nombre_original') or ('Capital Global' if r.get('seccion') == 'tabla_resumen' else 'Ratio de Capital Global')
    r['definicion'] = r.get('definicion') or CATALOGO.get(r['indicador'], {}).get('descripcion', '')
    r['notas_metodologicas'] = r.get('notas_metodologicas', '')
    return r


def estado_documentos(root, filas=None, indicador=None):
    filas = filas if filas is not None else leer_csv(root / 'data/busqueda/catalogo.csv')
    registro = {clave_medida(r): r for r in leer_csv(root / 'data/busqueda/procesamiento.csv')}
    resultado = []
    codigos = [indicador] if indicador else list(CATALOGO)
    for fila in filas:
        valido = pdf_valido(root, fila)
        detalles = []
        for codigo in codigos:
            meta = dict(fila, indicador=codigo, extractor=version_indicador(fila['clasificadora'], codigo))
            reg = registro.get(clave_medida(meta), {})
            estado = reg.get('estado', 'pendiente') if valido else 'pendiente'
            motivo = reg.get('motivo', 'Aún no se ha procesado esta medida.') if valido else 'PDF pendiente o no verificado.'
            detalles.append((codigo, estado, motivo))
        n = sum(e == 'procesado' for _, e, _ in detalles)
        ausentes = sum(e == 'no_publicado' for _, e, _ in detalles)
        pendientes = len(detalles) - n - ausentes
        resumen = (detalles[0][1] if indicador else ('parcial' if pendientes and n else 'pendiente' if pendientes else 'procesado' if n else 'no_publicado'))
        item = dict(fila, procesamiento=resumen, indicadores_procesados=n, indicadores_pendientes=pendientes,
                    indicadores_no_publicados=ausentes,
                    motivo=detalles[0][2] if indicador else ('Algunas medidas requieren revisión.' if pendientes else ''))
        if indicador:
            item['indicador'] = indicador
        resultado.append(item)
    return resultado


def construir(root):
    catalogo = leer_csv(root / 'data/busqueda/catalogo.csv')
    presentes = {(r.get('sha256'), r['entidad'], r['clasificadora']) for r in catalogo if pdf_valido(root, r)}
    activos = set()
    for r in leer_csv(root / 'data/busqueda/procesamiento.csv'):
        codigo = r.get('indicador') or CAPITAL
        if codigo not in CATALOGO or r['estado'] != 'procesado':
            continue
        clave = clave_medida(r)
        if clave[:3] in presentes and clave[-1] == version_indicador(r['clasificadora'], codigo):
            activos.add(clave)
    evidencias = [normalizar_evidencia(r) for r in leer_csv(root / 'data/processed/indicadores_evidencias.csv')
                  if (r.get('indicador') or CAPITAL) in CATALOGO and clave_medida(r) in activos]
    grupos = defaultdict(list)
    for r in evidencias:
        grupos[tuple(r[k] for k in GRUPO)].append(r)
    serie, conflictos = [], []
    for _, filas in sorted(grupos.items()):
        if len({Decimal(r['valor']) for r in filas}) > 1:
            conflictos.extend(filas)
        else:
            fila = dict(sorted(filas, key=lambda r: (r['documento'], int(r['pagina']), r['seccion']))[0])
            fila['estado_revision'] = 'sin_discrepancias_detectadas'
            serie.append(fila)
    return serie, conflictos, evidencias, estado_documentos(root, catalogo)


def procesar_catalogo(root, progreso=lambda *a: None):
    root = Path(root)
    cache = Cache(root)
    cache.iniciar()
    catalogo = leer_csv(cache.carpeta / 'catalogo.csv')
    registro_path = cache.carpeta / 'procesamiento.csv'
    evidencia_path = root / 'data/processed/indicadores_evidencias.csv'
    registro = {clave_medida(r): dict(r, indicador=r.get('indicador') or CAPITAL) for r in leer_csv(registro_path)}
    historico = {r['id_evidencia']: normalizar_evidencia(r) for r in leer_csv(evidencia_path)}
    unicos = {}
    for fila in catalogo:
        if pdf_valido(root, fila):
            unicos.setdefault((fila['sha256'], fila['entidad'], fila['clasificadora']), fila)
    documentos_nuevos = 0
    medidas_nuevas = 0
    for i, fila in enumerate(unicos.values(), 1):
        progreso('procesando', f'Procesando ratios de los informes ({i} de {len(unicos)})…')
        pendientes = []
        for codigo in CATALOGO:
            meta = dict(fila, indicador=codigo, extractor=version_indicador(fila['clasificadora'], codigo))
            key = clave_medida(meta)
            previo = registro.get(key)
            if previo and previo['estado'] in ('pendiente', 'no_publicado'):
                continue
            if previo and previo['estado'] == 'procesado':
                encontradas = [r for r in historico.values() if clave_medida(r) == key]
                if len(encontradas) == int(previo['cantidad']):
                    continue
            pendientes.append(codigo)
        if not pendientes:
            continue
        salidas = {}
        if CAPITAL in pendientes:
            try:
                salidas[CAPITAL] = dict(estado='procesado', motivo='', filas=extraer(root / fila['documento'], fila))
            except Exception as error:
                salidas[CAPITAL] = dict(estado='pendiente', motivo=str(error), filas=[])
        otros = [c for c in pendientes if c != CAPITAL]
        if otros:
            salidas.update(extraer_ratios(root / fila['documento'], fila, otros))
        exitos = 0
        for codigo in pendientes:
            salida = salidas[codigo]
            meta = dict(fila, indicador=codigo, extractor=version_indicador(fila['clasificadora'], codigo))
            key = clave_medida(meta)
            nuevas = [normalizar_evidencia(r) for r in salida['filas']]
            historico = {k: r for k, r in historico.items() if clave_medida(r) != key}
            for r in nuevas:
                identidad = [r.get(k, '') for k in COLUMNAS if k != 'id_evidencia']
                r['id_evidencia'] = hashlib.sha256(json.dumps(identidad, ensure_ascii=False).encode()).hexdigest()
                historico[r['id_evidencia']] = r
            registro[key] = dict(sha256=fila['sha256'], entidad=fila['entidad'], clasificadora=fila['clasificadora'],
                                 indicador=codigo, extractor=meta['extractor'], fecha=ahora(), cantidad=len(nuevas),
                                 estado=salida['estado'], motivo=salida['motivo'])
            exitos += int(salida['estado'] == 'procesado')
        documentos_nuevos += int(exitos > 0)
        medidas_nuevas += exitos
        escribir_csv(evidencia_path, historico.values(), COLUMNAS)
        escribir_csv(registro_path, registro.values(), ESTADOS)

    serie, conflictos, evidencias, estados = construir(root)
    destino = root / 'data/processed'
    escribir_csv(destino / 'indicadores_financieros.csv', serie, COLUMNAS + ['estado_revision'])
    escribir_csv(destino / 'indicadores_conflictos.csv', conflictos, COLUMNAS)
    retirar_derivados(root, [r for r in evidencias if r['indicador'] == CAPITAL])
    docs_pend = {clave_doc(r) for r in estados if r['indicadores_pendientes']}
    return dict(documentos_procesados=len({clave_doc(r) for r in estados}) - len(docs_pend), documentos_pendientes=len(docs_pend),
                nuevas_extracciones=documentos_nuevos, nuevas_medidas=medidas_nuevas,
                observaciones=len(serie), cortes_conflictivos=len({tuple(r[k] for k in GRUPO) for r in conflictos}))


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
    anteriores = leer_csv(agro)
    valores = {k(r) for r in evidencias}
    actuales = {k(r) + (str(r['pagina']), r['seccion']) for r in evidencias}
    if len(iniciales) != 12 or len(anteriores) != 22:
        return
    if not all(k(r) in valores for r in iniciales) or not all(k(r) + (str(r['pagina']), r['seccion']) in actuales for r in anteriores):
        return
    carpeta = (root / 'data/processed').resolve()
    for ruta in (viejo, agro):
        if ruta.resolve().parent != carpeta or ruta.is_symlink():
            raise ValueError('Ruta de limpieza fuera del directorio esperado.')
    viejo.unlink()
    agro.unlink()
    escribir_json(control, {'fecha': ahora(), 'piloto_verificado': 12, 'evidencias_agrobanco_verificadas': 22})
'''
FILES['src/dashboard_indicadores.py'] = '''
"""Un indicador a la vez, con métodos y fuentes separados."""
import pandas as pd
import plotly.express as px
import streamlit as st

from src.indicadores import construir, estado_documentos, GRUPO
from src.adquisicion.cache import ENTIDADES, pdf_valido
from src.catalogo_indicadores import CATALOGO, AREAS, nombre


def elegir_select(label, opciones, key, contenedor, preferido=None):
    if st.session_state.get(key) not in opciones:
        st.session_state.pop(key, None)
    indice = opciones.index(preferido) if preferido in opciones else 0
    return contenedor.selectbox(label, opciones, index=indice, key=key)


def mostrar(root):
    serie, conflictos, evidencias, _ = construir(root)
    seleccion = st.sidebar.multiselect("Entidades", ENTIDADES, default=ENTIDADES, key="indicadores_entidades")
    if not seleccion:
        st.info("Selecciona al menos una entidad.")
        return
    todas = [r for r in serie + conflictos if r['entidad'] in seleccion]
    if not todas:
        st.subheader("Indicadores financieros")
        st.info("No hay ratios utilizables para estas entidades. Busca sus informes y espera el procesamiento.")
        return
    publicados = {r['indicador'] for r in todas}
    areas = [a for a in AREAS if any(CATALOGO[c]['area'] == a for c in publicados)]
    area = elegir_select("Área financiera", areas, 'area_ratios', st.sidebar, 'Solvencia')
    codigos = [c for c, d in CATALOGO.items() if c in publicados and d['area'] == area]
    if st.session_state.get('selector_ratio') not in codigos:
        st.session_state.pop('selector_ratio', None)
    indicador = st.sidebar.selectbox("Indicador", codigos, format_func=nombre, key='selector_ratio')
    ficha = CATALOGO[indicador]
    st.subheader(ficha['nombre'])
    st.caption(ficha['descripcion'])
    st.caption("Una línea por entidad, clasificadora y variante metodológica. No se mezclan ni promedian fuentes.")
    contexto = (tuple(sorted(seleccion)), indicador)
    if st.session_state.get('_contexto_ratios') != contexto:
        for key in ('fuentes_ratios', 'desde_ratios', 'hasta_ratios'):
            st.session_state.pop(key, None)
        st.session_state['_contexto_ratios'] = contexto

    cobertura = [r for r in estado_documentos(root, indicador=indicador) if r['entidad'] in seleccion]
    with st.expander("Disponibilidad del indicador por informe"):
        estados_nombre = {'procesado': 'Procesado', 'no_publicado': 'No publicado', 'pendiente': 'Pendiente'}
        st.dataframe(pd.DataFrame([{'Entidad': r['entidad'], 'Clasificadora': r['clasificadora'],
                                   'Periodo': r['etiqueta_periodo'],
                                   'Indicador': estados_nombre.get(r['procesamiento'], r['procesamiento']),
                                   'Observación': r['motivo']} for r in cobertura]), hide_index=True)
    todo = [r for r in todas if r['indicador'] == indicador]
    fuentes = sorted({r['clasificadora'] for r in todo})
    if 'fuentes_ratios' in st.session_state:
        st.session_state['fuentes_ratios'] = [x for x in st.session_state['fuentes_ratios'] if x in fuentes]
    filtro = st.sidebar.multiselect("Clasificadoras", fuentes, default=fuentes, key='fuentes_ratios')
    todo = [r for r in todo if r['clasificadora'] in filtro]
    if not todo:
        st.info("Selecciona una clasificadora con datos para este indicador.")
        return
    fechas = sorted({r['fecha_corte'] for r in todo})
    a, b = st.sidebar.columns(2)
    inicio = elegir_select("Desde", fechas, 'desde_ratios', a, fechas[0])
    fin = elegir_select("Hasta", fechas, 'hasta_ratios', b, fechas[-1])
    if inicio > fin:
        st.warning("La fecha inicial debe ser anterior o igual a la final.")
        return
    def elegida(r):
        return (r['entidad'] in seleccion and r['indicador'] == indicador and
                r['clasificadora'] in filtro and inicio <= r['fecha_corte'] <= fin)
    filas = [r for r in serie if elegida(r)]
    problemas = [r for r in conflictos if elegida(r)]
    claves_conflicto = {tuple(r[k] for k in GRUPO) for r in problemas}
    a, b, c = st.columns(3)
    a.metric("Observaciones", len(filas))
    b.metric("Series", len({(r['entidad'], r['clasificadora'], r['variante']) for r in filas}))
    c.metric("Cortes con discrepancias", len(claves_conflicto))
    if problemas:
        st.warning("Hay cifras contradictorias para el mismo indicador, método, fuente y corte. "
                   "Se conservan para revisión, sin dibujarlas como valores válidos.")
    grafico = [dict(r) for r in filas]
    for clave in sorted(claves_conflicto):
        r = dict(zip(GRUPO, clave))
        r.update(valor=float('nan'), valor_original='', pagina='', documento='', nombre_original='')
        grafico.append(r)
    if filas:
        df = pd.DataFrame(grafico)
        df['fecha_corte'] = pd.to_datetime(df['fecha_corte'])
        df['valor'] = pd.to_numeric(df['valor'])
        variantes_por_fuente = df.groupby(['entidad', 'clasificadora'])['variante'].nunique().to_dict()
        def etiqueta(r):
            texto = r['entidad'] + ' · ' + nombres_fuente(r['clasificadora'])
            if variantes_por_fuente[(r['entidad'], r['clasificadora'])] > 1:
                texto += ' · ' + r['variante'].replace('_', ' ')
            return texto
        df['serie'] = df.apply(etiqueta, axis=1)
        df = df.sort_values(['serie', 'fecha_corte'])
        fig = px.line(df, x='fecha_corte', y='valor', color='serie', markers=True,
                      labels={'fecha_corte': 'Corte financiero', 'valor': ficha['nombre'] + ' (%)', 'serie': 'Fuente'},
                      hover_data={'valor_original': True, 'nombre_original': True, 'pagina': True})
        fig.update_traces(connectgaps=False)
        fig.update_yaxes(ticksuffix='%')
        fig.update_layout(legend={'orientation': 'h', 'y': -0.25})
        st.plotly_chart(fig)
    else:
        st.info("En este rango solo hay cifras con discrepancias pendientes de revisión.")
    st.caption("No se crean observaciones intermedias. Las líneas se interrumpen en los cortes contradictorios conocidos. "
               "Una medida no publicada no equivale a cero. La fecha del gráfico es el corte financiero.")

    seleccionadas = [r for r in evidencias if elegida(r)]
    columnas = ['entidad', 'clasificadora', 'fecha_corte', 'valor_original', 'nombre_original', 'variante', 'notas_metodologicas', 'pagina']
    with st.expander("Definiciones y métodos publicados"):
        metodos = {(r['entidad'], r['clasificadora'], r['nombre_original'], r['variante'], r['notas_metodologicas']) for r in seleccionadas}
        st.dataframe(pd.DataFrame(sorted(metodos), columns=['Entidad', 'Clasificadora', 'Etiqueta original', 'Variante', 'Nota de la tabla']), hide_index=True)
        st.caption("Una nota vacía significa que no se identificó una definición asociada a esa fila; "
                   "no se supone equivalencia con otros indicadores. ROE, ROAE y sus variantes se mantienen separados.")
    with st.expander("Datos y documentos de respaldo"):
        if filas:
            tabla = pd.DataFrame(filas)
            st.dataframe(tabla[columnas], hide_index=True)
            st.download_button("Descargar indicador seleccionado", tabla.to_csv(index=False).encode('utf-8-sig'),
                               file_name=indicador + '.csv', mime='text/csv', key='indicadores_csv')
        if problemas:
            st.markdown("**Discrepancias de esta medida**")
            st.dataframe(pd.DataFrame(problemas)[columnas + ['periodo_fuente', 'seccion', 'evidencia']], hide_index=True)
        docs = {r['sha256']: r for r in seleccionadas}
        for i, r in enumerate(docs.values()):
            if pdf_valido(root, r):
                st.download_button(f"Informe de {r['entidad']} · {nombres_fuente(r['clasificadora'])} · {r['periodo_fuente']}",
                                   (root / r['documento']).read_bytes(), file_name=f"{r['entidad']}_{r['periodo_fuente']}_{i+1}.pdf",
                                   mime='application/pdf', key='ind_pdf_' + r['sha256'])


def nombres_fuente(nombre_fuente):
    return {'Apoyo y Asociados Internacionales': 'Apoyo', 'Moodys Local PE Clasificadora de Riesgo': "Moody’s",
            'PCR (Pacific Credit Rating)': 'PCR'}.get(nombre_fuente, nombre_fuente)
'''
FILES['tests/test_ratios.py'] = r'''
"""Porcentajes, métodos y procesamiento parcial, sin consultas de red."""
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.catalogo_indicadores import CATALOGO, version_indicador
from src.extractores.ratios import extraer_medidas_pagina, identificar, extraer_ratios
from src.adquisicion.cache import Cache, COLUMNAS as CAT, escribir_csv, leer_csv
from src.indicadores import COLUMNAS, ESTADOS, construir, procesar_catalogo


class RatiosTests(unittest.TestCase):
    def pagina(self, filas):
        return 'Indicadores Dic-24 Dic-25\nRatio de Capital Global 12.2% 18.5%\n' + filas

    def test_negativos_y_mayores_que_cien(self):
        texto = self.pagina('ROE -24.6% 27.5%\nRatio de Liquidez ME 3181.1% 23246.9%\n')
        r, errores, _ = extraer_medidas_pagina(texto, 'BANBIF', 'pcr', ['roe', 'liquidez_me'])
        self.assertEqual(errores, {})
        self.assertEqual(r['roe'][0]['valor'], '-24.6')
        self.assertEqual(r['liquidez_me'][1]['valor'], '23246.9')

    def test_excluye_sector_y_ajustados(self):
        texto = self.pagina('Ratio de Liquidez MN (Sector) 24.5% 26.0%\n'
                            'Cartera de Alto Riesgo Ajustada por Castigos 20.0% 15.0%\n'
                            'Cartera de Alto Riesgo / Créditos Directos 8.0% 7.0%\n')
        r, _, _ = extraer_medidas_pagina(texto, 'FINANCIERA QAPAQ', 'pcr', ['liquidez_mn', 'cartera_alto_riesgo_creditos_directos'])
        self.assertEqual(r['liquidez_mn'], [])
        self.assertEqual(len(r['cartera_alto_riesgo_creditos_directos']), 2)

    def test_error_independiente_por_medida(self):
        texto = self.pagina('Ratio de Liquidez MN n.d. 35.0%\nROE -24.6% 27.5%\n')
        r, errores, _ = extraer_medidas_pagina(texto, 'BANBIF', 'pcr', ['roe', 'liquidez_mn'])
        self.assertIn('liquidez_mn', errores)
        self.assertEqual(len(r['roe']), 2)

    def test_roe_roae_y_ventana_temporal_separados(self):
        self.assertEqual(identificar('ROE', ''), 'roe')
        self.assertEqual(identificar('ROAE', ''), 'roae')
        self.assertEqual(identificar('ROE SBS', ''), 'roe_sbs')
        self.assertEqual(identificar('ROAE*', '* Últimos 12 meses.'), 'roae_12m')
        self.assertEqual(identificar('ROAE 12M', ''), 'roae_12m')

    def test_no_mezcla_denominadores(self):
        self.assertNotEqual(identificar('Cartera de Alto Riesgo / Créditos Directos', ''),
                            identificar('Cartera de Alto Riesgo / Colocaciones Brutas', ''))
        self.assertNotEqual(identificar('Cartera Problema / Colocaciones Brutas', ''),
                            identificar('Cartera de Alto Riesgo / Colocaciones Brutas', ''))

    def test_migracion_y_conflictos_aislados_por_indicador(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat = {k: '' for k in CAT}
            cat.update(entidad='BANBIF', clasificadora='PCR (Pacific Credit Rating)', sha256='x', periodo_fuente='202602')
            escribir_csv(root/'data/busqueda/catalogo.csv', [cat], CAT)
            evidencias, registro = [], []
            for codigo, valores in [('roe', ['10.0', '11.0']), ('liquidez_mn', ['35.0'])]:
                for i, valor in enumerate(valores):
                    r = {k: '' for k in COLUMNAS}
                    r.update(cat, id_evidencia=codigo+str(i), indicador=codigo, fecha_corte='2025-12-31', valor=valor,
                             pagina=1, variante='reportado', extractor=version_indicador(cat['clasificadora'], codigo))
                    evidencias.append(r)
                registro.append(dict(cat, indicador=codigo, extractor=version_indicador(cat['clasificadora'], codigo),
                                     estado='procesado', cantidad=len(valores)))
            escribir_csv(root/'data/processed/indicadores_evidencias.csv', evidencias, COLUMNAS)
            escribir_csv(root/'data/busqueda/procesamiento.csv', registro, ESTADOS)
            with patch('src.indicadores.pdf_valido', return_value=True):
                serie, conflictos, _, _ = construir(root)
            self.assertEqual([r['indicador'] for r in serie], ['liquidez_mn'])
            self.assertEqual({r['indicador'] for r in conflictos}, {'roe'})


class PdfRatiosTests(unittest.TestCase):
    def test_valores_de_respaldo_y_ausencias(self):
        root = Path(__file__).resolve().parent.parent
        catalogo = leer_csv(root/'data/busqueda/catalogo.csv')
        if not catalogo:
            self.skipTest('Sin informes locales.')
        solicitudes = [c for c in CATALOGO if c != 'ratio_capital_global']
        filas = []
        for meta in catalogo:
            with self.subTest(entidad=meta['entidad'], fuente=meta['clasificadora'], periodo=meta['periodo_fuente']):
                resultado = extraer_ratios(root/meta['documento'], meta, solicitudes)
                for codigo, r in resultado.items():
                    self.assertNotEqual(r['estado'], 'pendiente', f"{codigo}: {r['motivo']}")
                    filas.extend(r['filas'])
        self.assertTrue(any(r['entidad']=='AGROBANCO' and r['indicador']=='liquidez_me' and
                            r['fecha_corte']=='2026-06-30' and Decimal(r['valor'])==Decimal('61487.9') for r in filas))
        self.assertTrue(any(r['entidad']=='AGROBANCO' and r['indicador']=='roe' and
                            r['fecha_corte']=='2021-12-31' and Decimal(r['valor'])==Decimal('-16.3') for r in filas))
        self.assertTrue(any(r['entidad']=='BANBIF' and r['indicador']=='roae_12m' and
                            Decimal(r['valor'])==Decimal('14.07') for r in filas))
        self.assertTrue(any(r['entidad']=='FINANCIERA QAPAQ' and r['indicador']=='roae' and
                            Decimal(r['valor'])==Decimal('-35.24') for r in filas))


if __name__ == '__main__':
    unittest.main()
'''
FILES['README_indicadores.md'] = '''
# Ratios financieros desde Streamlit

Con el entorno virtual activo, desde la raíz del proyecto:

```bash
python -m unittest discover -s ./tests -v
python -m streamlit run app.py
```

En **Buscar informes**, busca las entidades y periodos. El proceso aprovechará los
PDF guardados y extraerá únicamente las medidas nuevas. Pulsa **Ver indicadores**.
Elige **entidad → área financiera → indicador → clasificadoras → fechas**.
Capital global es la selección inicial. Solo se ofrecen medidas con datos para la
selección; el estado por informe explica ausencias y pendientes.

## Medidas y metodología

El catálogo define 18 medidas: capital global; liquidez MN/ME; ROE, ROA, ROAE,
ROAA y sus variantes explícitas SBS/12 meses; cuatro ratios de cartera con sus
denominadores separados; tres coberturas de provisiones. No todos los informes
publican las 18. No se convierte ROE en ROAE, ni cartera problema en alto riesgo.
Para rentabilidad solo se leen las tablas detalladas, no resúmenes duplicados.
Se conserva la etiqueta original y su nota, cuando está asociada a la fila.

Las notas de Apoyo explican la anualización y el promedio respecto a diciembre:
esa variante se conserva. ROAE* con nota "Últimos 12 meses" se identifica como
ROAE 12 meses. ROAE sin esa nota no se convierte en una ventana de 12 meses.

Los porcentajes mantienen sus signos y precisión. Liquidez y cobertura pueden
superar 100%; rentabilidad puede ser negativa. Solo capital global conserva el
rango de revisión del piloto. No se extraen montos, márgenes, ajustes ni proyecciones.

## Estado e incrementalidad

- **Procesado:** hay valores verificados estructuralmente para esa medida.
- **No publicado:** la medida no aparece en la tabla compatible identificada.
- **Pendiente:** formato desconocido, ausencia no verificable o fila ambigua.

El registro central identifica documento, entidad, clasificadora, indicador y versión
del extractor. Las filas antiguas sin indicador se interpretan como capital global,
sin reextraerlo. Añadir una medida o cambiar su versión solo invalida esa medida.
Un fallo no publica filas parciales del indicador ni elimina otros ratios válidos.

Se siguen usando los CSV centrales de `data/busqueda/` y `data/processed/`; no se
crean archivos por ratio ni ejecuciones nuevas. Los PDF originales no se modifican.
Las evidencias conservan nombre original, variante, definición, notas, página y hash.
Las versiones no referenciadas por el catálogo actual no alimentan el gráfico.

Las contradicciones se agrupan por entidad, indicador, método, clasificadora y fecha.
Solo afectan su propia línea. Las diferencias entre clasificadoras no se promedian.
Las líneas con puntos se interrumpen en los conflictos conocidos; no se imputan datos.
Exportación, título, eje y respaldo corresponden siempre al indicador seleccionado.

La sintaxis se revisó durante la edición. El usuario ejecuta las pruebas y la aplicación.
El alcance continúa siendo las tres entidades y los formatos de los 12 PDF actuales de 2026.
'''

modificaciones = {}
p = ROOT / 'src/busqueda_informes.py'
s = p.read_text(encoding='utf-8')
old = '''                         "Indicadores": ("Con discrepancias" if fila.get("sha256") in conflictivos else
                                          "Procesados" if disponibles.get((fila.get("sha256"), fila["entidad"], fila["clasificadora"]), {}).get("procesamiento") == "procesado" else "Pendientes"),'''
new = '''                         "Ratios disponibles": disponibles.get((fila.get("sha256"), fila["entidad"], fila["clasificadora"]), {}).get("indicadores_procesados", 0),
                         "Ratios pendientes": disponibles.get((fila.get("sha256"), fila["entidad"], fila["clasificadora"]), {}).get("indicadores_pendientes", 0),
                         "Discrepancias": "Revisar indicadores" if fila.get("sha256") in conflictivos else "Sin discrepancias detectadas",'''
assert s.count(old) == 1
s = s.replace(old, new)
modificaciones[p] = s

for rel, contenido in FILES.items():
    if rel.endswith('.py'):
        ast.parse(textwrap.dedent(contenido).lstrip('\n'), filename=rel)
    if (ROOT / rel).exists() and rel not in ('src/indicadores.py', 'src/dashboard_indicadores.py', 'README_indicadores.md'):
        raise FileExistsError(f'Ya existe, revisar antes de sobrescribir: {rel}')
for p, s in modificaciones.items():
    ast.parse(s, filename=str(p))
for rel, contenido in FILES.items():
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(contenido).lstrip('\n'), encoding='utf-8')
    print('Guardado:', rel)
for p, s in modificaciones.items():
    p.write_text(s, encoding='utf-8')
    print('Actualizado:', p.relative_to(ROOT))
print('Revisión estática completa. No se ejecutaron pruebas, extractores ni Streamlit.')
