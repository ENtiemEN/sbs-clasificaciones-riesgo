from pathlib import Path
import ast
import textwrap

ROOT = Path('/home/ehjk/EHJK/proyectos/sbs-riesgos')
FILES = {}
FILES['requirements-adquisicion.txt'] = 'playwright>=1.40\nbeautifulsoup4>=4.12\n'
FILES['src/adquisicion/__init__.py'] = ''
FILES['src/adquisicion/sbs.py'] = r'''
"""Navegación normal de la consulta SBS, sin evasión de verificaciones."""
import hashlib
import re
import unicodedata
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import TimeoutError as PlaywrightTimeout

URL = 'https://www.sbs.gob.pe/app/iece/paginas/MostrarResumenClasificaciones.aspx'
SELECTOR_PERIODO = 'select[name$="DdlPeriodos"]'
SELECTOR_TIPO = 'select[name$="DdlTiposEntidad"]'
BOTON_CONSULTAR = 'input[name$="BtnConsultar"], button[name$="BtnConsultar"]'


def normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto)
    return ' '.join(''.join(c for c in texto if not unicodedata.combining(c)).upper().split())


def periodos_disponibles(page):
    return page.locator(SELECTOR_PERIODO + ' option').evaluate_all(
        '(options) => options.map(o => ({codigo:o.value, etiqueta:o.textContent.trim()}))'
    )


def abrir(page):
    try:
        page.goto(URL, wait_until='domcontentloaded', timeout=60000)
    except PlaywrightTimeout:
        print('La navegación tardó más de 60 segundos; se revisará la ventana abierta.')
    try:
        page.locator(SELECTOR_PERIODO).wait_for(state='visible', timeout=20000)
    except PlaywrightTimeout:
        print('\nNo se ve el formulario. Revisa el navegador: puede haber una verificación o un rechazo.')
        input('Si puedes acceder normalmente, complétalo manualmente y pulsa Enter aquí. Si no, Ctrl+C: ')
        page.locator(SELECTOR_PERIODO).wait_for(state='visible', timeout=20000)


def consultar(page, codigo):
    selector = page.locator(SELECTOR_PERIODO)
    selector.select_option(value=codigo)
    tipo = page.locator(SELECTOR_TIPO)
    if tipo.count():
        opciones = tipo.locator('option').evaluate_all(
            '(options) => options.map(o => ({value:o.value, text:o.textContent.trim()}))'
        )
        sin_filtro = [o for o in opciones if 'SELECCIONE' in normalizar(o['text'])]
        if len(sin_filtro) != 1:
            raise ValueError('No se identificó la opción sin filtro de tipo de entidad.')
        tipo.select_option(value=sin_filtro[0]['value'])

    # Detectar que el resultado realmente se actualizó, no solo el selector.
    page.evaluate("""() => {
        window.__sbsCambios = 0;
        if (window.__sbsObserver) window.__sbsObserver.disconnect();
        window.__sbsObserver = new MutationObserver(() => window.__sbsCambios++);
        window.__sbsObserver.observe(document.body, {childList:true, subtree:true});
    }""")

    def es_consulta(response):
        request = response.request
        if request.method != 'POST' or urlparse(response.url).path != urlparse(URL).path:
            return False
        campos = parse_qs(request.post_data or '', keep_blank_values=True)
        return any(k.endswith('DdlPeriodos') and v == [codigo] for k, v in campos.items())

    with page.expect_response(es_consulta, timeout=60000) as pendiente:
        page.locator(BOTON_CONSULTAR).click()
    response = pendiente.value
    response.finished()
    if response.status != 200:
        raise RuntimeError(f'Consulta rechazada: HTTP {response.status}. No se reintenta automáticamente.')

    cuerpo = response.text()
    if '<table' not in cuerpo.lower():
        raise RuntimeError('La respuesta no contiene una tabla. No se guardará como una consulta exitosa.')
    page.wait_for_function("""() => {
        const manager = window.Sys && Sys.WebForms && Sys.WebForms.PageRequestManager;
        return window.__sbsCambios > 0 && (!manager || !manager.getInstance().get_isInAsyncPostBack());
    }""", timeout=30000)
    if page.locator(SELECTOR_PERIODO).input_value() != codigo:
        raise RuntimeError('El periodo seleccionado cambió durante la consulta.')
    return page.content()


def leer_catalogo(html, periodo, etiqueta, entidad):
    soup = BeautifulSoup(html, 'html.parser')
    candidatas = []
    for tabla in soup.find_all('table'):
        cabecera = tabla.find('tr', class_='gridHeader')
        if cabecera:
            nombres = [c.get_text(' ', strip=True) for c in cabecera.find_all('th', recursive=False)]
            if len(nombres) >= 3 and normalizar(nombres[1]) == 'ENTIDAD':
                candidatas.append((tabla, nombres))
    if len(candidatas) != 1:
        raise ValueError('No se identificó una única tabla de clasificaciones. Revisar snapshot HTML.')
    tabla, nombres = candidatas[0]
    filas = tabla.find_all('tr', class_='data')
    registros = []
    entidades = set()
    for fila in filas:
        celdas = fila.find_all('td', recursive=False)
        if len(celdas) != len(nombres):
            raise ValueError('La cantidad de celdas no coincide con la cabecera.')
        nombre = celdas[1].get_text(' ', strip=True)
        entidades.add(nombre)
        if normalizar(nombre) != normalizar(entidad):
            continue
        for clasificadora, celda in zip(nombres[2:], celdas[2:]):
            categoria = celda.select_one('.categoria')
            if categoria is None:
                # No inventar una calificación para una celda vacía.
                if celda.get_text(' ', strip=True):
                    raise ValueError(f'Estructura no reconocida en la celda de {nombre}, {clasificadora}.')
                continue
            valor = categoria.get_text(' ', strip=True)
            if not valor:
                raise ValueError('Categoría sin texto.')
            enlaces = celda.find_all('a', href=True)
            urls = []
            for enlace in enlaces:
                href = enlace['href'].strip()
                if href and not href.startswith(('#', 'javascript:')):
                    absoluta = urljoin(URL, href)
                    if urlparse(absoluta).scheme in ('http', 'https'):
                        urls.append(absoluta)
            urls = list(dict.fromkeys(urls))
            registros.append({
                'periodo_fuente': periodo, 'etiqueta_periodo': etiqueta,
                'tipo_entidad': celdas[0].get_text(' ', strip=True),
                'entidad': nombre, 'clasificadora': clasificadora,
                'calificacion_original': valor,
                'url_informe': urls[0] if len(urls) == 1 else '',
                'estado_enlace': 'directo' if len(urls) == 1 else ('ausente_o_javascript' if not urls else 'ambiguo'),
                'url_consulta': URL,
            })
    claves = [(r['entidad'], r['clasificadora']) for r in registros]
    if len(claves) != len(set(claves)):
        raise ValueError('Hay evaluaciones duplicadas en la tabla del periodo.')
    return registros, sorted(entidades)


def descargar_pdf(context, url, carpeta):
    response = context.request.get(url, timeout=60000)
    try:
        if response.status != 200:
            raise RuntimeError(f'PDF: HTTP {response.status}; no se reintenta automáticamente.')
        contenido = response.body()
        if b'%PDF-' not in contenido[:1024]:
            raise ValueError('La descarga no contiene una firma PDF; puede ser HTML de error/verificación.')
        huella = hashlib.sha256(contenido).hexdigest()
        ruta = carpeta / f'{huella}.pdf'
        existente = ruta.exists()
        if existente:
            if hashlib.sha256(ruta.read_bytes()).hexdigest() != huella:
                raise ValueError(f'El archivo existente no coincide con su hash: {ruta.name}')
        else:
            temporal = ruta.with_suffix('.pdf.tmp')
            temporal.write_bytes(contenido)
            temporal.replace(ruta)
        return {'sha256': huella, 'documento': 'data/raw/pdf/descargados/' + ruta.name,
                'bytes': len(contenido), 'estado_descarga': 'existente' if existente else 'descargado',
                'url_final': response.url, 'error': ''}
    finally:
        response.dispose()
'''
FILES['scripts/06_adquirir_sbs.py'] = r'''
"""Piloto repetible: catálogo por periodo y descarga de PDF públicos enlazados."""
import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path
import sys
import time
import uuid

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from playwright.sync_api import sync_playwright
from src.adquisicion.sbs import abrir, consultar, leer_catalogo, periodos_disponibles, descargar_pdf


def guardar_csv(ruta, filas, columnas):
    temporal = ruta.with_suffix('.csv.tmp')
    with temporal.open('w', newline='', encoding='utf-8-sig') as archivo:
        writer = csv.DictWriter(archivo, fieldnames=columnas, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(filas)
    temporal.replace(ruta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entidad', help='Nombre completo de la entidad; comparación sin acentos ni distinción de mayúsculas.')
    parser.add_argument('--periodo', action='append', default=[], help='Código real del selector; repetir para varios periodos.')
    parser.add_argument('--listar-periodos', action='store_true', help='Solo inventariar opciones del selector.')
    parser.add_argument('--solo-catalogo', action='store_true', help='Guardar la tabla y enlaces sin descargar PDF.')
    parser.add_argument('--pausa', type=float, default=2.0, help='Segundos entre consultas/descargas (mínimo 1).')
    parser.add_argument('--limite-pdf', type=int, default=10, help='Máximo de URL PDF distintas solicitadas por ejecución.')
    args = parser.parse_args()
    if not args.listar_periodos and (not args.entidad or not args.periodo):
        parser.error('Indica --entidad y al menos un --periodo, o usa --listar-periodos.')
    if args.pausa < 1 or args.limite_pdf < 1:
        parser.error('--pausa debe ser >= 1 y --limite-pdf >= 1.')

    ejecucion = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:6]
    carpeta = RAIZ / 'data/raw/adquisicion' / ejecucion
    carpeta.mkdir(parents=True)
    pdfs = RAIZ / 'data/raw/pdf/descargados'
    pdfs.mkdir(parents=True, exist_ok=True)
    print('Evidencias de esta ejecución:', carpeta, flush=True)
    print('Se abrirá Chromium. Si aparece una verificación, resuélvela manualmente; no se elude.', flush=True)
    catalogo, periodos_log, descargas = [], [], {}
    columnas = ['periodo_fuente', 'etiqueta_periodo', 'tipo_entidad', 'entidad', 'clasificadora',
                'calificacion_original', 'url_informe', 'estado_enlace', 'url_consulta',
                'fecha_adquisicion_utc', 'snapshot_html', 'estado_descarga', 'documento',
                'sha256', 'bytes', 'url_final', 'error']
    columnas_log = ['periodo_fuente', 'etiqueta_periodo', 'estado', 'evaluaciones', 'error']
    fallos = 0
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            str(RAIZ / 'work/browser-profile-sbs'), headless=False, accept_downloads=True,
        )
        context.set_default_timeout(30000)
        page = context.pages[0] if context.pages else context.new_page()
        try:
            abrir(page)
            opciones = periodos_disponibles(page)
            guardar_csv(carpeta / 'periodos_disponibles.csv', opciones, ['codigo', 'etiqueta'])
            if args.listar_periodos:
                for opcion in opciones:
                    print(opcion['codigo'], '|', opcion['etiqueta'])
                return 0
            disponibles = {o['codigo']: o['etiqueta'] for o in opciones}
            solicitados = list(dict.fromkeys(args.periodo))
            for codigo in solicitados:
                if codigo not in disponibles or 'SELECCIONE' in disponibles[codigo].upper():
                    raise ValueError(f'Periodo no válido: {codigo}. Consulta periodos_disponibles.csv.')

            for codigo in solicitados:
                etiqueta = disponibles[codigo]
                print(f'\nConsultando {etiqueta} ({codigo})...', flush=True)
                try:
                    html = consultar(page, codigo)
                    snapshot = carpeta / f'consulta_{codigo}.html'
                    snapshot.write_text(html, encoding='utf-8')
                    filas, entidades = leer_catalogo(html, codigo, etiqueta, args.entidad)
                    guardar_csv(carpeta / f'entidades_{codigo}.csv', [{'entidad': e} for e in entidades], ['entidad'])
                    if not filas:
                        print('Entidad sin evaluaciones en esta tabla. No se interpreta como retiro.')
                    for fila in filas:
                        fila.update(fecha_adquisicion_utc=datetime.now(timezone.utc).isoformat(),
                                    snapshot_html=str(snapshot.relative_to(RAIZ)),
                                    estado_descarga='no_solicitada', documento='', sha256='', bytes='', url_final='', error='')
                        catalogo.append(fila)
                    periodos_log.append({'periodo_fuente': codigo, 'etiqueta_periodo': etiqueta,
                                         'estado': 'sin_coincidencia' if not filas else 'consultado',
                                         'evaluaciones': len(filas), 'error': ''})
                    print(f'{len(filas)} evaluaciones de {args.entidad}; enlaces conservados.', flush=True)
                except Exception as error:
                    fallos += 1
                    periodos_log.append({'periodo_fuente': codigo, 'etiqueta_periodo': etiqueta,
                                         'estado': 'error', 'evaluaciones': '', 'error': str(error)})
                    print('ERROR:', error, flush=True)
                    try:
                        (carpeta / f'error_{codigo}.html').write_text(page.content(), encoding='utf-8')
                        page.screenshot(path=str(carpeta / f'error_{codigo}.png'), full_page=True)
                    except Exception:
                        pass
                    # Detener las consultas ante el primer error: no confundir resultados viejos con nuevos.
                    break
                finally:
                    guardar_csv(carpeta / 'consultas.csv', periodos_log, columnas_log)
                    guardar_csv(carpeta / 'catalogo.csv', catalogo, columnas)
                time.sleep(args.pausa)

            if not args.solo_catalogo and not fallos:
                intentos = 0
                acceso_rechazado = False
                for fila in catalogo:
                    url = fila['url_informe']
                    if not url:
                        fila['estado_descarga'] = 'enlace_no_resuelto'
                        fila['error'] = fila['estado_enlace']
                        fallos += 1
                    elif url in descargas:
                        fila.update(descargas[url])
                        if fila['estado_descarga'] in ('descargado', 'existente'):
                            fila['estado_descarga'] = 'reutilizado_en_ejecucion'
                    elif acceso_rechazado or intentos >= args.limite_pdf:
                        fila['estado_descarga'] = 'pendiente'
                        fila['error'] = 'Acceso rechazado previamente o límite de PDF alcanzado.'
                        fallos += 1
                    else:
                        intentos += 1
                        try:
                            fila.update(descargar_pdf(context, url, pdfs))
                            print(f"PDF {fila['entidad']} / {fila['clasificadora']}: {fila['estado_descarga']}", flush=True)
                        except Exception as error:
                            fallos += 1
                            fila.update(estado_descarga='error', error=str(error))
                            print('ERROR PDF:', error, flush=True)
                            if 'HTTP 403' in str(error) or 'HTTP 429' in str(error):
                                acceso_rechazado = True
                        descargas[url] = {k: fila.get(k, '') for k in ['estado_descarga', 'error', 'documento', 'sha256', 'bytes', 'url_final']}
                        time.sleep(args.pausa)
                    guardar_csv(carpeta / 'catalogo.csv', catalogo, columnas)

            if catalogo:
                documentos = {}
                for fila in catalogo:
                    if fila['sha256']:
                        documentos.setdefault(fila['sha256'], set()).add(fila['periodo_fuente'])
                for huella, codigos in documentos.items():
                    if len(codigos) > 1:
                        print('AVISO: mismo PDF enlazado en varios periodos:', ', '.join(sorted(codigos)), huella[:12])
                print('\nEvaluaciones catalogadas:', len(catalogo))
                print('Documentos PDF distintos disponibles:', len(documentos))
            print('Resultado:', carpeta / 'catalogo.csv')
            print('Estado de consultas:', carpeta / 'consultas.csv')
            print('No se modificaron historico.csv ni indicadores_financieros.csv.')
            return 2 if fallos else 0
        except Exception as error:
            (carpeta / 'error_inicio.txt').write_text(str(error), encoding='utf-8')
            print('ERROR DE INICIO:', error, file=sys.stderr)
            return 2
        finally:
            context.close()


if __name__ == '__main__':
    raise SystemExit(main())
'''
FILES['README_adquisicion.md'] = '''
# Adquisición SBS con navegador: piloto

## Instalación y primera ejecución (WSL, .venv activo)

```bash
python -m pip install -r requirements-adquisicion.txt
python -m playwright install --with-deps chromium
python scripts/06_adquirir_sbs.py --entidad AGROBANCO --periodo 202601 --periodo 202602
```

La instalación de dependencias del navegador puede pedir contraseña sudo.
Se requiere escritorio gráfico accesible desde WSL (por ejemplo WSLg).
Si Chromium no abre por falta de DISPLAY/servidor gráfico, comparte ese error:
no es un fallo del extractor ni se debe resolver añadiendo flags de evasión.

Se abrirá una ventana Chromium con un perfil propio del proyecto. No usa ni copia
cookies de tu navegador habitual. Si aparece una verificación, resuélvela de forma
manual si el sitio lo permite. El programa espera inicialmente 20 segundos por
el formulario; si no aparece, pide Enter en la terminal tras tu intervención.
Si el acceso continúa rechazado, termina con Ctrl+C. No hay garantías de que
Incapsula permita esta sesión automatizada; es la primera prueba de acceso.

Para consultar las opciones reales del selector:

```bash
python scripts/06_adquirir_sbs.py --listar-periodos
```

Para guardar solo la tabla y los enlaces, sin solicitar los PDF:

```bash
python scripts/06_adquirir_sbs.py --entidad AGROBANCO --periodo 202601 --periodo 202602 --solo-catalogo
```

## Qué hace

1. Lee los códigos y etiquetas reales de los periodos.
2. Selecciona periodo, deja el tipo de entidad sin filtro y pulsa Consultar.
3. Comprueba HTTP 200, el periodo enviado en el POST y la actualización de la página.
4. Guarda una instantánea HTML, el inventario de entidades y las evaluaciones
   de la entidad cuyo nombre coincide (sin acentos, espacios repetidos o mayúsculas).
5. Conserva los href públicos de las calificaciones y descarga los PDF usando
   el contexto de solicitudes asociado al navegador (misma sesión).
6. Valida HTTP y firma PDF; conserva el contenido original con nombre SHA-256.

Los enlaces ausentes, JavaScript o ambiguos se registran para revisión. El programa
no adivina endpoints ni inventa enlaces. Los selectores y estructura se basan en
el formulario y tablas observados durante la exploración; necesitan confirmación
en esta primera ejecución real. Si cambió la estructura, se detiene.

## Archivos y repetibilidad

- `data/raw/adquisicion/<ejecucion>/periodos_disponibles.csv`: inventario.
- `.../consulta_<periodo>.html`: tabla y página capturadas; puede contener estado de sesión.
- `.../entidades_<periodo>.csv`: permite revisar nombres o ausencia de la entidad.
- `.../consultas.csv`: éxito, ausencia de coincidencia o error por periodo.
- `.../catalogo.csv`: entidad, clasificadora, periodo, categoría, URL, fecha UTC,
  HTML de respaldo, estado de descarga, PDF, hash y errores.
- `data/raw/pdf/descargados/<sha256>.pdf`: una copia por contenido.
- `work/browser-profile-sbs/`: sesión local, excluida de Git.

Cada ejecución tiene una carpeta propia; no sobrescribe las evidencias anteriores.
URLs repetidas se solicitan una sola vez durante la ejecución. Un PDF idéntico no
genera otro archivo aunque aparezca en periodos distintos; esa relación se mantiene
en el catálogo y se muestra un aviso. No implica que la fecha interna del PDF
coincida con el periodo: hay que inspeccionarla antes de incorporarlo al histórico.

Las descargas pueden fallar aunque la tabla abra. Un 403 o 429 detiene nuevas URL
PDF en esa ejecución; quedan como pendientes. No hay reintentos automáticos ni
intentos de eludir controles. El límite inicial es de 10 URL distintas, configurable
con `--limite-pdf`. Hay una pausa de 2 segundos, configurable con `--pausa` (mínimo 1).

Una ejecución parcial conserva lo obtenido y termina con código 2 si hay errores
o descargas pendientes. Consulta el catálogo, no solo el resumen de la terminal.
La ausencia de coincidencia se registra sin interpretarla como retiro de riesgo.

## Integración posterior

Este recolector NO modifica los CSV que alimentan el dashboard. Primero debemos
contrastar catálogo, periodos y fechas internas de los informes de AGROBANCO.
Después ampliaremos entidades y desarrollaremos el importador, con controles de
duplicados y conflictos. Los PDF nuevos no son compatibles automáticamente con
los dos extractores piloto de Qapaq y BANBIF.

El recolector no fue ejecutado durante la edición: instalación, acceso al sitio
y prueba de descargas quedan a cargo del usuario, según lo acordado.
'''

for nombre, contenido in FILES.items():
    destino = ROOT / nombre
    if destino.exists():
        raise FileExistsError(f'Ya existe; revisar antes de sobrescribir: {destino}')
    if nombre.endswith('.py'):
        ast.parse(textwrap.dedent(contenido).lstrip('\n'), filename=nombre)

for nombre, contenido in FILES.items():
    destino = ROOT / nombre
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(textwrap.dedent(contenido).lstrip('\n'), encoding='utf-8')
    print('Creado:', nombre)

ignorar = ROOT / '.gitignore'
actual = ignorar.read_text(encoding='utf-8') if ignorar.exists() else ''
entradas = ['work/browser-profile-sbs/', 'data/raw/adquisicion/*/*.html', 'data/raw/adquisicion/*/*.png']
nuevas = [e for e in entradas if e not in actual.splitlines()]
if nuevas:
    ignorar.write_text(actual.rstrip() + '\n\n# Estado local de adquisición SBS\n' + '\n'.join(nuevas) + '\n', encoding='utf-8')
print('Sintaxis revisada estáticamente. No se ejecutó el recolector ni se instalaron dependencias.')
