"""Descarga de la tabla completa de cada periodo desde la consulta pública de la SBS.

Se navega como lo haría una persona: Chromium visible, perfil propio del proyecto,
pausa entre consultas. Si el sitio muestra una verificación, la persona la resuelve
en la ventana y pulsa Enter en la terminal. No se aplica ninguna técnica de evasión;
ante un rechazo (403/429) se detiene y se puede reanudar más tarde: los periodos ya
guardados se omiten.
"""
from __future__ import annotations

import time

from . import parse
from .config import BROWSER_PROFILE, RAW_HTML, URL_SBS

SEL_PERIODO = 'select[name$="DdlPeriodos"]'
SEL_TIPO = 'select[name$="DdlTiposEntidad"]'
BTN_CONSULTAR = 'input[name$="BtnConsultar"], button[name$="BtnConsultar"]'


class Rechazo(RuntimeError):
    pass


def _esperar_formulario(page, intentos: int = 3) -> None:
    for i in range(intentos):
        try:
            page.wait_for_selector(SEL_PERIODO, timeout=20_000)
            return
        except Exception:
            print("\nNo aparece el formulario de la SBS. Si ves una verificación en la ventana,")
            print("resuélvela manualmente y luego pulsa Enter aquí (Ctrl+C para cancelar).")
            input()
    raise Rechazo("El formulario no apareció tras la intervención manual.")


def _abrir(page) -> None:
    page.goto(URL_SBS, wait_until="load", timeout=90_000)
    _esperar_formulario(page)
    page.wait_for_timeout(5_000)  # deja terminar los scripts propios de la página


def _consultar(page, periodo: str) -> str:
    """Envía la consulta (postback asíncrono de ASP.NET) y devuelve el cuerpo de la respuesta.

    La respuesta parcial contiene la tabla completa del periodo; leerla directamente evita
    confundirla con la tabla anterior, que permanece en la página hasta que se reemplaza.
    """
    for intento in range(3):
        page.select_option(SEL_PERIODO, periodo)
        if page.locator(SEL_TIPO).count():
            page.select_option(SEL_TIPO, "")
        with page.expect_response(lambda r: r.request.method == "POST" and "MostrarResumen" in r.url,
                                  timeout=90_000) as info:
            page.click(BTN_CONSULTAR)
        resp = info.value
        if resp.status in (403, 429):
            raise Rechazo(f"La SBS respondió HTTP {resp.status} en el periodo {periodo}.")
        cuerpo = resp.text()
        if "gridStyle" in cuerpo:
            page.wait_for_timeout(500)
            return cuerpo
        # La SBS devolvió su página de verificación en lugar de la tabla: se recarga la
        # página completa (como haría una persona) y se vuelve a consultar.
        print(f"  {periodo}: la SBS pidió verificar el navegador; recargando (intento {intento + 1}/3)")
        _abrir(page)
    raise Rechazo(f"No se obtuvo la tabla del periodo {periodo} tras recargar la página.")


def descargar(periodos: list[str] | None = None, refrescar: bool = False, pausa: float = 3.0) -> list[str]:
    from playwright.sync_api import sync_playwright

    RAW_HTML.mkdir(parents=True, exist_ok=True)
    BROWSER_PROFILE.mkdir(parents=True, exist_ok=True)
    guardados: list[str] = []
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(BROWSER_PROFILE), headless=False, locale="es-PE")
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            _abrir(page)
            disponibles = parse.leer_periodos_disponibles(page.content())
            print(f"Periodos publicados por la SBS: {len(disponibles)}")
            objetivo = periodos or [p for p, _ in disponibles]
            for periodo in objetivo:
                destino = RAW_HTML / f"{periodo}.html"
                if destino.exists() and not refrescar:
                    print(f"  {periodo}: ya existe, se omite")
                    continue
                html = _consultar(page, periodo)
                regs = parse.leer_tabla(html, periodo, destino.name)  # valida antes de guardar
                destino.write_text(html, encoding="utf-8")
                guardados.append(periodo)
                print(f"  {periodo}: {len(regs)} clasificaciones guardadas")
                time.sleep(pausa)
        finally:
            ctx.close()
    return guardados
