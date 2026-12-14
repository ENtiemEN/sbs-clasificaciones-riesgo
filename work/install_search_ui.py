from pathlib import Path
import ast
import textwrap

ROOT = Path('/home/ehjk/EHJK/proyectos/sbs-riesgos')
FILES = {}
FILES['src/adquisicion/cache.py'] = r'''
"""Catálogo CSV reutilizable; solo escribe el proceso que posee el bloqueo."""
import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ENTIDADES = ['AGROBANCO', 'BANBIF', 'FINANCIERA QAPAQ']
COLUMNAS = ['periodo_fuente', 'etiqueta_periodo', 'tipo_entidad', 'entidad', 'clasificadora',
            'calificacion_original', 'url_informe', 'estado_enlace', 'url_consulta',
            'fecha_adquisicion_utc', 'estado_descarga', 'documento', 'sha256', 'bytes', 'url_final', 'error']
CONSULTAS = ['entidad', 'periodo_fuente', 'estado', 'fecha', 'error']


def ahora():
    return datetime.now(timezone.utc).isoformat()


def leer_csv(ruta):
    if not ruta.exists():
        return []
    with ruta.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def escribir_csv(ruta, filas, columnas):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columnas, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(filas)
    tmp.replace(ruta)


def escribir_json(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix('.tmp')
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(ruta)


def leer_json(ruta):
    try:
        return json.loads(ruta.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}


def pdf_valido(root, fila):
    if not fila.get('documento') or not re.fullmatch(r'[0-9a-f]{64}', fila.get('sha256', '')):
        return False
    ruta = (root / fila['documento']).resolve()
    if not ruta.is_relative_to((root / 'data/raw/pdf').resolve()) or not ruta.is_file():
        return False
    contenido = ruta.read_bytes()
    return b'%PDF-' in contenido[:1024] and hashlib.sha256(contenido).hexdigest() == fila['sha256']


class Cache:
    def __init__(self, root):
        self.root = Path(root)
        self.carpeta = self.root / 'data/busqueda'

    def iniciar(self):
        if (self.carpeta / 'importado.json').exists():
            return
        catalogo, consultas, opciones, versiones = {}, {}, {}, {}
        for carpeta in sorted((self.root / 'data/raw/adquisicion').glob('*')):
            filas = leer_csv(carpeta / 'catalogo.csv')
            entidades = {r['entidad'] for r in filas if r.get('entidad') in ENTIDADES}
            for r in filas:
                if r.get('entidad') not in ENTIDADES:
                    continue
                r = {k: r.get(k, '') for k in COLUMNAS}
                if r['documento'] and not pdf_valido(self.root, r):
                    r.update(documento='', sha256='', bytes='', estado_descarga='pendiente')
                clave = (r['entidad'], r['periodo_fuente'], r['clasificadora'])
                catalogo[clave] = r
                if r['sha256']:
                    versiones[clave + (r['sha256'], r['calificacion_original'])] = r
            for c in leer_csv(carpeta / 'consultas.csv'):
                if len(entidades) != 1 or c.get('estado') not in ('consultado', 'sin_coincidencia'):
                    continue
                entidad = next(iter(entidades))
                consultas[(entidad, c['periodo_fuente'])] = dict(
                    entidad=entidad, periodo_fuente=c['periodo_fuente'],
                    estado='ok' if c['estado'] == 'consultado' else 'sin_resultados',
                    fecha=max((r.get('fecha_adquisicion_utc', '') for r in filas), default=''), error='')
            for p in leer_csv(carpeta / 'periodos_disponibles.csv'):
                if re.fullmatch(r'\d{6}', p.get('codigo', '')):
                    opciones[p['codigo']] = p['etiqueta']
        escribir_csv(self.carpeta / 'catalogo.csv', catalogo.values(), COLUMNAS)
        escribir_csv(self.carpeta / 'consultas.csv', consultas.values(), CONSULTAS)
        escribir_csv(self.carpeta / 'versiones.csv', versiones.values(), COLUMNAS)
        self.guardar_opciones([{'codigo': k, 'etiqueta': v} for k, v in opciones.items()])
        escribir_json(self.carpeta / 'importado.json', {'fecha': ahora()})

    def guardar_opciones(self, opciones):
        validas = {o['codigo']: o['etiqueta'] for o in opciones if re.fullmatch(r'\d{6}', o.get('codigo', ''))}
        escribir_csv(self.carpeta / 'periodos.csv',
                     [{'codigo': k, 'etiqueta': validas[k]} for k in sorted(validas, reverse=True)], ['codigo', 'etiqueta'])

    def opciones(self):
        filas = leer_csv(self.carpeta / 'periodos.csv')
        if filas:
            return filas
        # Inventario previo, solo lectura hasta que el servicio inicialice la caché.
        for carpeta in sorted((self.root / 'data/raw/adquisicion').glob('*'), reverse=True):
            filas = leer_csv(carpeta / 'periodos_disponibles.csv')
            if filas:
                return [r for r in filas if re.fullmatch(r'\d{6}', r.get('codigo', ''))]
        return []

    def filas(self, entidad, periodos):
        return [r for r in leer_csv(self.carpeta / 'catalogo.csv')
                if r['entidad'] == entidad and r['periodo_fuente'] in periodos]

    def consulta(self, entidad, periodo):
        return next((r for r in leer_csv(self.carpeta / 'consultas.csv')
                     if r['entidad'] == entidad and r['periodo_fuente'] == periodo), {})

    def registrar_consulta(self, entidad, periodo, estado, error=''):
        rows = [r for r in leer_csv(self.carpeta / 'consultas.csv')
                if (r['entidad'], r['periodo_fuente']) != (entidad, periodo)]
        rows.append(dict(entidad=entidad, periodo_fuente=periodo, estado=estado, fecha=ahora(), error=error))
        escribir_csv(self.carpeta / 'consultas.csv', rows, CONSULTAS)

    def guardar_filas(self, entidad, periodo, nuevas):
        rows = [r for r in leer_csv(self.carpeta / 'catalogo.csv')
                if (r['entidad'], r['periodo_fuente']) != (entidad, periodo)]
        escribir_csv(self.carpeta / 'catalogo.csv', rows + nuevas, COLUMNAS)
        versiones = leer_csv(self.carpeta / 'versiones.csv')
        clave = lambda r: (r['entidad'], r['periodo_fuente'], r['clasificadora'], r.get('sha256', ''), r['calificacion_original'])
        indice = {clave(r): r for r in versiones}
        for r in nuevas:
            if r.get('sha256'):
                indice.setdefault(clave(r), r.copy())
        escribir_csv(self.carpeta / 'versiones.csv', indice.values(), COLUMNAS)

    def por_url(self, url):
        return next((r for r in leer_csv(self.carpeta / 'catalogo.csv')
                     if r['url_informe'] == url and pdf_valido(self.root, r)), None)
'''
FILES['src/adquisicion/servicio.py'] = r'''
"""Búsqueda reutilizable por la interfaz y por la CLI, sin entrada de terminal."""
import time

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

from .cache import Cache, ahora, pdf_valido
from .sbs import URL, SELECTOR_PERIODO, consultar, leer_catalogo, periodos_disponibles, descargar_pdf


class VerificacionNecesaria(Exception):
    pass


def diagnostico(root, error):
    from .cache import escribir_json
    escribir_json(root / '.local/busqueda/ultimo_error.json', {'fecha': ahora(), 'detalle': str(error)})


def abrir_sin_terminal(page):
    try:
        respuesta = page.goto(URL, wait_until='domcontentloaded', timeout=60000)
        if respuesta and respuesta.status in (403, 429):
            raise VerificacionNecesaria('El sitio solicita verificar el acceso.')
        page.locator(SELECTOR_PERIODO).wait_for(state='visible', timeout=15000)
    except PlaywrightTimeout as error:
        raise VerificacionNecesaria('No se pudo acceder al formulario en segundo plano.') from error


def verificar(root, progreso):
    progreso('verificando', 'Completa la verificación en la ventana abierta. Esperaremos hasta dos minutos.')
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            str(root / 'work/browser-profile-sbs'), headless=False, accept_downloads=True)
        try:
            page = context.pages[0] if context.pages else context.new_page()
            limite = time.monotonic() + 120
            try:
                page.goto(URL, wait_until='domcontentloaded', timeout=30000)
            except PlaywrightTimeout:
                pass
            restante = max(1, int((limite - time.monotonic()) * 1000))
            page.locator(SELECTOR_PERIODO).wait_for(state='visible', timeout=restante)
            cache = Cache(root)
            cache.iniciar()
            cache.guardar_opciones(periodos_disponibles(page))
        finally:
            context.close()
    return {'estado': 'verificado', 'mensaje': 'Acceso verificado. Pulsa Reintentar búsqueda.'}


def buscar(root, entidad, periodos, refrescar, progreso, solo_catalogo=False):
    cache = Cache(root)
    cache.iniciar()
    errores = []
    requiere_verificacion = False
    nuevos = []
    for codigo in periodos:
        consulta = cache.consulta(entidad, codigo)
        if refrescar or consulta.get('estado') not in ('ok', 'sin_resultados'):
            nuevos.append(codigo)
    filas_cache = cache.filas(entidad, periodos)
    faltan_pdf = not solo_catalogo and any(not pdf_valido(root, r) and r.get('url_informe') for r in filas_cache)
    if not nuevos and not refrescar and not faltan_pdf:
        problema = any(not pdf_valido(root, r) for r in filas_cache) and not solo_catalogo
        return {'estado': 'parcial' if problema else ('completado' if filas_cache else 'sin_resultados'),
                'mensaje': 'Resultados guardados recuperados.' if filas_cache else 'Sin resultados para la selección.',
                'errores': [], 'origen': 'guardados'}

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            str(root / 'work/browser-profile-sbs'), headless=True, accept_downloads=True)
        try:
            page = context.pages[0] if context.pages else context.new_page()
            progreso('buscando', 'Consultando la disponibilidad de informes…')
            abrir_sin_terminal(page)
            opciones = periodos_disponibles(page)
            cache.guardar_opciones(opciones)
            etiquetas = {r['codigo']: r['etiqueta'] for r in opciones}
            for codigo in nuevos:
                if codigo not in etiquetas:
                    cache.registrar_consulta(entidad, codigo, 'error', 'Periodo no disponible en la fuente.')
                    errores.append('Uno de los periodos seleccionados ya no está disponible.')
                    continue
                progreso('buscando', 'Buscando informes de ' + etiquetas[codigo] + '…')
                try:
                    html = consultar(page, codigo)
                    filas, _ = leer_catalogo(html, codigo, etiquetas[codigo], entidad)
                    anteriores = {r['clasificadora']: r for r in cache.filas(entidad, [codigo])}
                    for fila in filas:
                        fila.update(fecha_adquisicion_utc=ahora(), estado_descarga='pendiente',
                                    documento='', sha256='', bytes='', url_final='', error='')
                        anterior = anteriores.get(fila['clasificadora'])
                        if anterior and anterior['url_informe'] == fila['url_informe'] and pdf_valido(root, anterior):
                            for k in ('documento', 'sha256', 'bytes', 'url_final'):
                                fila[k] = anterior[k]
                            fila['estado_descarga'] = 'existente'
                    cache.guardar_filas(entidad, codigo, filas)
                    cache.registrar_consulta(entidad, codigo, 'ok' if filas else 'sin_resultados')
                except Exception as error:
                    diagnostico(root, error)
                    cache.registrar_consulta(entidad, codigo, 'error', str(error))
                    errores.append('No se pudo completar uno de los periodos.')
                    if 'HTTP 403' in str(error) or 'HTTP 429' in str(error):
                        requiere_verificacion = True
                    break
                time.sleep(2)

            visitadas = {}
            filas = cache.filas(entidad, periodos)
            destino = root / 'data/raw/pdf/descargados'
            destino.mkdir(parents=True, exist_ok=True)
            if not solo_catalogo and not requiere_verificacion:
                for i, fila in enumerate(filas):
                    url = fila.get('url_informe', '')
                    if not refrescar and pdf_valido(root, fila):
                        continue
                    if not url:
                        fila.update(estado_descarga='enlace_no_resuelto', error='No hay un enlace PDF directo.')
                        errores.append('Un informe no tiene enlace de descarga directo.')
                        continue
                    progreso('descargando', f'Descargando informes ({i + 1} de {len(filas)})…')
                    try:
                        if url not in visitadas:
                            reutilizable = cache.por_url(url) if not refrescar else None
                            if reutilizable:
                                resultado = {k: reutilizable.get(k, '') for k in ('sha256', 'documento', 'bytes', 'url_final')}
                                resultado.update(estado_descarga='existente', error='')
                            else:
                                resultado = descargar_pdf(context, url, destino)
                                time.sleep(2)
                            visitadas[url] = resultado
                        fila.update(visitadas[url])
                    except Exception as error:
                        diagnostico(root, error)
                        # Conservar un PDF anterior como respaldo, sin presentarlo como actualizado.
                        fila.update(estado_descarga='error_actualizacion' if pdf_valido(root, fila) else 'error', error=str(error))
                        errores.append('No se pudo descargar o actualizar uno de los informes.')
                        if 'HTTP 403' in str(error) or 'HTTP 429' in str(error):
                            requiere_verificacion = True
                    finally:
                        for periodo in periodos:
                            cache.guardar_filas(entidad, periodo, [r for r in filas if r['periodo_fuente'] == periodo])
                    if requiere_verificacion:
                        break
                # Persistir también los enlaces ausentes o pendientes, incluso si no hubo descarga.
                for periodo in periodos:
                    cache.guardar_filas(entidad, periodo, [r for r in filas if r['periodo_fuente'] == periodo])
        finally:
            context.close()
    filas = cache.filas(entidad, periodos)
    incompletas = not solo_catalogo and any(not pdf_valido(root, r) for r in filas)
    estado = 'verificacion' if requiere_verificacion else ('error' if errores and not filas else ('parcial' if errores or incompletas else ('completado' if filas else 'sin_resultados')))
    return {'estado': estado, 'mensaje': {'verificacion': 'La SBS solicita verificar el acceso.',
            'parcial': 'Resultados parciales. Puedes reintentar los informes pendientes.',
            'completado': 'Resultados encontrados.', 'sin_resultados': 'Sin resultados para la selección.',
            'error': 'No se pudo consultar la SBS. Puedes reintentar.'}[estado],
            'errores': list(dict.fromkeys(errores)), 'origen': 'actualizados'}
'''
FILES['src/adquisicion/trabajos.py'] = r'''
"""Un proceso de adquisición a la vez; estado atómico y bloqueo del perfil WSL."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import uuid

from .cache import ahora, escribir_json, leer_json, ENTIDADES

ACTIVOS = {'iniciando', 'buscando', 'descargando', 'verificando'}


def carpeta(root):
    return root / '.local/busqueda'


def bloqueo(root):
    carpeta(root).mkdir(parents=True, exist_ok=True)
    fd = os.open(carpeta(root) / 'navegador.lock', os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise RuntimeError('Ya hay una búsqueda o verificación en curso.')
    return fd


def ocupado(root):
    try:
        fd = bloqueo(root)
    except RuntimeError:
        return True
    os.close(fd)
    return False


def estado(root):
    datos = leer_json(carpeta(root) / 'estado.json')
    if datos.get('estado') in ACTIVOS and not ocupado(root):
        datos = dict(datos, estado='error', mensaje='La operación se interrumpió. Puedes reintentar.')
    return datos


def iniciar(root, entidad, periodos, refrescar=False, verificar=False):
    if entidad not in ENTIDADES or not periodos:
        raise ValueError('Selecciona una entidad y al menos un periodo.')
    fd = bloqueo(root)
    try:
        job = dict(id=uuid.uuid4().hex, entidad=entidad, periodos=list(dict.fromkeys(periodos)),
                   refrescar=bool(refrescar), verificar=bool(verificar), estado='iniciando',
                   mensaje='Preparando la búsqueda…', fecha=ahora())
        escribir_json(carpeta(root) / 'estado.json', job)
        with (carpeta(root) / 'ultimo_proceso.log').open('w', encoding='utf-8') as log:
            subprocess.Popen([sys.executable, '-m', 'src.adquisicion.trabajos', '--root', str(root),
                              '--job', job['id'], '--fd', str(fd)], cwd=root, pass_fds=(fd,),
                             stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        return job
    finally:
        # El hijo hereda el mismo bloqueo; cerrar aquí no lo libera en el hijo.
        os.close(fd)


def ejecutar(root, job, progreso):
    from .servicio import buscar, verificar, VerificacionNecesaria, diagnostico
    try:
        if job.get('verificar'):
            return verificar(root, progreso)
        return buscar(root, job['entidad'], job['periodos'], job.get('refrescar', False), progreso,
                      solo_catalogo=job.get('solo_catalogo', False))
    except VerificacionNecesaria as error:
        diagnostico(root, error)
        return {'estado': 'verificacion', 'mensaje': 'La SBS solicita verificar el acceso. Pulsa Verificar acceso.'}
    except Exception as error:
        diagnostico(root, error)
        return {'estado': 'error', 'mensaje': 'No se pudo consultar la SBS. Revisa tu conexión y reintenta; '
                'si la ventana de verificación se cerró o venció el plazo, vuelve a verificar el acceso.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--job', required=True)
    parser.add_argument('--fd', type=int, required=True)
    args = parser.parse_args()
    job = leer_json(carpeta(args.root) / 'estado.json')
    try:
        if job.get('id') != args.job:
            return
        def progreso(fase, mensaje):
            job.update(estado=fase, mensaje=mensaje, actualizado=ahora())
            escribir_json(carpeta(args.root) / 'estado.json', job)
        resultado = ejecutar(args.root, job, progreso)
        job.update(resultado, actualizado=ahora())
        escribir_json(carpeta(args.root) / 'estado.json', job)
    finally:
        os.close(args.fd)


if __name__ == '__main__':
    main()
'''
FILES['src/busqueda_informes.py'] = '''
"""Pantalla de búsqueda: los detalles de adquisición quedan en el servicio."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from src.adquisicion.cache import Cache, ENTIDADES, pdf_valido
from src.adquisicion.trabajos import iniciar, estado, ocupado, ACTIVOS


def fecha_visible(valor):
    try:
        return datetime.fromisoformat(valor).astimezone(ZoneInfo("America/Lima")).strftime("%d/%m/%Y %H:%M")
    except (ValueError, TypeError):
        return "Fecha no disponible"


@st.fragment(run_every="2s")
def panel_resultados(root):
    job = estado(root)
    if not job:
        st.info("Selecciona una entidad y sus periodos, y pulsa Buscar.")
        return
    fase = job.get("estado", "")
    activo = ocupado(root)
    if fase in ACTIVOS:
        st.info(job.get("mensaje", "Buscando…"))
    elif fase in ("parcial", "verificacion", "error"):
        st.warning(job.get("mensaje", "No se pudo completar la búsqueda."))
    elif fase == "sin_resultados":
        st.info("No se encontraron evaluaciones para la selección consultada.")
    else:
        st.success(job.get("mensaje", "Resultados encontrados."))

    st.caption("Resultados de: " + job["entidad"] + ". Los cambios en los filtros se aplican al pulsar Buscar.")
    cache = Cache(root)
    opciones = {o["codigo"]: o["etiqueta"] for o in cache.opciones()}
    st.caption("Periodos: " + ", ".join(opciones.get(p, p[:4] + " - " + {"01": "Marzo", "02": "Septiembre"}.get(p[4:], "")) for p in job["periodos"]))
    if fase == "verificacion" and not activo:
        if st.button("Verificar acceso", key="verificar_sbs"):
            try:
                iniciar(root, job["entidad"], job["periodos"], refrescar=job.get("refrescar", False), verificar=True)
            except RuntimeError as error:
                st.warning(str(error))
            st.rerun()
    if fase in ("parcial", "error", "verificado") and not activo:
        if st.button("Reintentar búsqueda", key="reintentar_sbs"):
            try:
                iniciar(root, job["entidad"], job["periodos"], refrescar=job.get("refrescar", False))
            except RuntimeError as error:
                st.warning(str(error))
            st.rerun()

    filas = cache.filas(job["entidad"], job["periodos"])
    if not filas:
        return
    visibles = []
    for fila in filas:
        valido = pdf_valido(root, fila)
        disponible = "Disponible" if valido else "Pendiente"
        if fila.get("estado_descarga") == "error_actualizacion":
            disponible = "Copia guardada; actualización pendiente"
        visibles.append({"Entidad": fila["entidad"], "Periodo": fila["etiqueta_periodo"],
                         "Clasificadora": fila["clasificadora"], "Calificación": fila["calificacion_original"],
                         "Informe": disponible, "Consultado": fecha_visible(fila.get("fecha_adquisicion_utc"))})
    st.dataframe(pd.DataFrame(visibles), hide_index=True)
    st.caption("Las clasificaciones son opiniones de las empresas clasificadoras. "
               "Los indicadores financieros de los PDF se procesan en una etapa separada.")
    for i, fila in enumerate(filas):
        with st.container(border=True):
            st.markdown(f"**{fila['clasificadora']}** · {fila['etiqueta_periodo']} · {fila['calificacion_original']}")
            a, b = st.columns(2)
            if pdf_valido(root, fila):
                nombre = f"{fila['entidad']}_{fila['periodo_fuente']}_{i+1}.pdf"
                a.download_button("Descargar PDF", (root / fila["documento"]).read_bytes(),
                                  file_name=nombre, mime="application/pdf", key=f"descarga_sbs_{i}")
            else:
                a.caption("Informe pendiente de descarga.")
            if fila.get("url_informe", "").startswith(("https://", "http://")):
                b.link_button("Abrir informe en SBS", fila["url_informe"])


def mostrar(root):
    st.subheader("Buscar informes de clasificación")
    st.write("Elige una entidad y los periodos que quieres consultar.")
    cache = Cache(root)
    opciones = cache.opciones()
    etiquetas = {r["codigo"]: r["etiqueta"] for r in opciones}
    codigos = sorted(etiquetas, reverse=True)
    with st.form("form_buscar_informes"):
        entidad = st.selectbox("Entidad", ENTIDADES)
        periodos = st.multiselect("Periodos", codigos, default=codigos[:2], format_func=etiquetas.get)
        a, b = st.columns(2)
        buscar = a.form_submit_button("Buscar", type="primary")
        actualizar = b.form_submit_button("Actualizar desde SBS")
    if buscar or actualizar:
        if not periodos:
            st.warning("Selecciona al menos un periodo.")
        else:
            try:
                iniciar(root, entidad, periodos, refrescar=actualizar)
            except (RuntimeError, ValueError) as error:
                st.warning(str(error))
    st.caption("Buscar reutiliza los informes guardados. Actualizar vuelve a consultar la SBS. "
               "La fecha mostrada corresponde a la consulta; no al corte financiero del informe.")
    panel_resultados(root)
'''
FILES['scripts/06_adquirir_sbs.py'] = '''
"""Entrada de terminal del mismo servicio usado por Streamlit."""
import argparse
import os
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src.adquisicion.cache import Cache, ENTIDADES
from src.adquisicion.trabajos import bloqueo, ejecutar


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entidad", choices=ENTIDADES)
    parser.add_argument("--periodo", action="append", default=[])
    parser.add_argument("--refrescar", action="store_true")
    parser.add_argument("--verificar-acceso", action="store_true")
    parser.add_argument("--solo-catalogo", action="store_true")
    parser.add_argument("--listar-periodos", action="store_true")
    args = parser.parse_args()
    if not args.listar_periodos and (not args.entidad or not args.periodo):
        parser.error("Indica --entidad y al menos un --periodo.")
    fd = bloqueo(RAIZ)
    try:
        cache = Cache(RAIZ)
        cache.iniciar()
        if args.listar_periodos:
            for r in cache.opciones():
                print(r["codigo"], "|", r["etiqueta"])
            return 0
        job = dict(entidad=args.entidad, periodos=args.periodo, refrescar=args.refrescar,
                   verificar=args.verificar_acceso, solo_catalogo=args.solo_catalogo)
        resultado = ejecutar(RAIZ, job, lambda fase, mensaje: print(mensaje, flush=True))
        print(resultado["mensaje"])
        print("Catálogo:", RAIZ / "data/busqueda/catalogo.csv")
        return 0 if resultado["estado"] in ("completado", "sin_resultados", "verificado") else 2
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
'''
FILES['tests/test_busqueda.py'] = r'''
"""Pruebas locales sin contactar la SBS: ejecutar con unittest."""
import csv
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.adquisicion.cache import Cache, COLUMNAS, escribir_csv, pdf_valido
from src.adquisicion.servicio import buscar
from src.adquisicion.trabajos import bloqueo, ocupado
import os


class BusquedaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cache = Cache(self.root)
        self.cache.iniciar()

    def fila(self):
        data = b'%PDF-1.4\nprueba local\n'
        sha = hashlib.sha256(data).hexdigest()
        path = self.root / 'data/raw/pdf/descargados' / (sha + '.pdf')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        row = {k: '' for k in COLUMNAS}
        row.update(entidad='AGROBANCO', periodo_fuente='202601', clasificadora='Apoyo',
                   calificacion_original='B+', documento=str(path.relative_to(self.root)), sha256=sha,
                   url_informe='https://example.test/informe', estado_descarga='descargado')
        return row

    def test_buscar_guardado_no_abre_navegador(self):
        row = self.fila()
        self.cache.guardar_filas('AGROBANCO', '202601', [row])
        self.cache.registrar_consulta('AGROBANCO', '202601', 'ok')
        with patch('src.adquisicion.servicio.sync_playwright', side_effect=AssertionError('No debe navegar')):
            result = buscar(self.root, 'AGROBANCO', ['202601'], False, lambda *a: None)
        self.assertEqual(result['estado'], 'completado')

    def test_ausencia_confirmada_no_es_error(self):
        self.cache.registrar_consulta('AGROBANCO', '202601', 'sin_resultados')
        with patch('src.adquisicion.servicio.sync_playwright', side_effect=AssertionError('No debe navegar')):
            self.assertEqual(buscar(self.root, 'AGROBANCO', ['202601'], False, lambda *a: None)['estado'], 'sin_resultados')

    def test_actualizar_fuerza_consulta(self):
        self.cache.guardar_filas('AGROBANCO', '202601', [self.fila()])
        self.cache.registrar_consulta('AGROBANCO', '202601', 'ok')
        with patch('src.adquisicion.servicio.sync_playwright', side_effect=RuntimeError('navegacion_solicitada')):
            with self.assertRaisesRegex(RuntimeError, 'navegacion_solicitada'):
                buscar(self.root, 'AGROBANCO', ['202601'], True, lambda *a: None)

    def test_versiones_y_catalogo_sin_duplicados(self):
        row = self.fila()
        self.cache.guardar_filas('AGROBANCO', '202601', [row])
        self.cache.guardar_filas('AGROBANCO', '202601', [row])
        self.assertEqual(len(self.cache.filas('AGROBANCO', ['202601'])), 1)
        with (self.cache.carpeta / 'versiones.csv').open(encoding='utf-8-sig') as f:
            self.assertEqual(len(list(csv.DictReader(f))), 1)

    def test_archivo_alterado_no_se_reutiliza(self):
        row = self.fila()
        (self.root / row['documento']).write_bytes(b'no pdf')
        self.assertFalse(pdf_valido(self.root, row))

    def test_bloqueo_compartido(self):
        fd = bloqueo(self.root)
        try:
            self.assertTrue(ocupado(self.root))
            with self.assertRaises(RuntimeError):
                bloqueo(self.root)
        finally:
            os.close(fd)
        self.assertFalse(ocupado(self.root))


if __name__ == '__main__':
    unittest.main()
'''
FILES['README_adquisicion.md'] = '''
# Buscar informes desde Streamlit

Desde WSL, con el entorno virtual activo:

```bash
python -m streamlit run app.py
```

La pantalla inicial es **Buscar informes**. Elige AGROBANCO, BANBIF o FINANCIERA
QAPAQ y los periodos; pulsa Buscar. No hacen falta comandos de adquisición.

- **Buscar** reutiliza consultas completas y verifica los PDF locales por SHA-256.
- **Actualizar desde SBS** vuelve a consultar y solicitar los PDF. Una versión
  previa sigue registrada; el contenido idéntico ocupa una sola copia.
- **Verificar acceso** abre Chromium únicamente si pulsas el botón tras un rechazo.
  Completa la verificación en la ventana. Hay un plazo total de dos minutos.
  Luego pulsa **Reintentar búsqueda**. No se pide Enter en la terminal.
- La página comprueba el progreso cada dos segundos; no inicia trabajos al refrescarse.
- Los resultados indican a qué selección corresponden aunque cambies los filtros.
- Un único bloqueo protege el navegador compartido por UI y CLI. El servidor se usa
  localmente en WSL, con escritorio gráfico disponible para la verificación asistida.
- Si el acceso en segundo plano sigue rechazado después de verificar, se informará;
  no se garantizan descargas frente a la protección del sitio ni se eluden controles.

Las otras vistas se mantienen. Buscar informes no incorpora automáticamente datos
numéricos al dashboard: solo obtiene clasificaciones y documentos.

## Almacenamiento

El catálogo, consultas, versiones y opciones reutilizables están en `data/busqueda/`.
La primera búsqueda importa los catálogos históricos válidos (incluyendo AGROBANCO),
sin modificar los CSV anteriores ni los datos numéricos. Un periodo consultado sin
coincidencias se distingue de una consulta fallida.

Los PDF siguen en `data/raw/pdf/descargados/`, uno por hash. El perfil del navegador
se conserva en su ubicación actual `work/browser-profile-sbs/`.

`.local/busqueda/` contiene solo el estado actual, un bloqueo, el último log de proceso
y el último diagnóstico de error. Se reemplazan, no se crea una carpeta por búsqueda.
No se guardan HTML exitosos ni cookies en los resultados visibles.

## Comprobaciones que ejecuta el usuario

Pruebas locales sin navegador ni red:

```bash
python -m unittest discover -s tests -p 'test_busqueda.py' -v
```

Prueba UI: AGROBANCO, marzo y septiembre de 2026 debe reutilizar dos PDF ya existentes.
Después usa Actualizar desde SBS para comprobar el acceso en segundo plano y, si
corresponde, la verificación asistida. Comprueba un periodo sin datos y una selección
de Qapaq. No confundir una ausencia con retiro de clasificación.

La CLI anterior usa ahora el mismo servicio:

```bash
python scripts/06_adquirir_sbs.py --entidad AGROBANCO --periodo 202601 --periodo 202602
```

Acepta `--refrescar`, `--solo-catalogo`, `--listar-periodos` y `--verificar-acceso`.
`--listar-periodos` muestra el inventario guardado; una consulta de red exitosa lo actualiza.
Las opciones previas de pausa/límite no se mantienen: la pausa es de dos segundos
y las descargas abarcan la selección explícita del usuario.

La implementación fue revisada estáticamente. El usuario ejecuta las pruebas y
la aplicación; no se hizo una búsqueda real nueva durante la edición.
'''

for rel, contenido in FILES.items():
    if rel.endswith('.py'):
        ast.parse(textwrap.dedent(contenido).lstrip('\n'), filename=rel)
    if (ROOT / rel).exists() and rel not in ('scripts/06_adquirir_sbs.py', 'README_adquisicion.md'):
        raise FileExistsError(f'Ya existe; revisar antes de sobrescribir: {rel}')

app = ROOT / 'app.py'
text = app.read_text(encoding='utf-8')
old = 'vista = st.sidebar.radio("Vista", ["Clasificaciones", "Indicadores financieros"])\nif vista == "Clasificaciones":'
new = ('vista = st.sidebar.radio("Vista", ["Buscar informes", "Clasificaciones", "Indicadores financieros"])\n'
       'if vista == "Buscar informes":\n  from src.busqueda_informes import mostrar as mostrar_busqueda\n  mostrar_busqueda(RAIZ)\n'
       'elif vista == "Clasificaciones":')
if text.count(old) != 1:
    raise ValueError('La navegación de app.py cambió. No se modifica automáticamente.')
text = text.replace(old, new)
ast.parse(text, filename='app.py')
for rel, contenido in FILES.items():
    destino = ROOT / rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(textwrap.dedent(contenido).lstrip('\n'), encoding='utf-8')
    print('Guardado:', rel)
app.write_text(text, encoding='utf-8')
gitignore = ROOT / '.gitignore'
actual = gitignore.read_text(encoding='utf-8') if gitignore.exists() else ''
if '.local/' not in actual.splitlines():
    gitignore.write_text(actual.rstrip() + '\n.local/\n', encoding='utf-8')
print('app.py actualizado. Sintaxis revisada. No se ejecutaron pruebas, navegador ni dashboard.')
