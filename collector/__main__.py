"""CLI: python -m collector {descargar,construir,run,cobertura,indicadores,modelar}"""
from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="collector", description="Clasificaciones de riesgo SBS")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("descargar", help="Descarga la tabla de cada periodo (navegador visible)")
    d.add_argument("--periodo", action="append", help="AAAA01/AAAA02; repetible. Por defecto todos.")
    d.add_argument("--refrescar", action="store_true", help="Vuelve a descargar periodos ya guardados")
    d.add_argument("--pausa", type=float, default=3.0)
    sub.add_parser("construir", help="Normaliza, analiza y exporta los JSON de la web")
    r = sub.add_parser("run", help="descargar + construir")
    r.add_argument("--pausa", type=float, default=3.0)
    sub.add_parser("cobertura", help="Muestra qué periodos hay en data/raw")
    i = sub.add_parser("indicadores", help="Descarga y unifica los indicadores financieros mensuales de la SBS")
    i.add_argument("--sin-descarga", action="store_true", help="Solo reconstruye desde data/raw/indicadores")
    i.add_argument("--pausa", type=float, default=1.0)
    sub.add_parser("modelar", help="Entrena, valida y compara los modelos; escribe data/modelos y la web")
    a = ap.parse_args(argv)

    if a.cmd in ("descargar", "run"):
        from .scrape import descargar, Rechazo
        try:
            descargar(getattr(a, "periodo", None), getattr(a, "refrescar", False), a.pausa)
        except Rechazo as e:
            print(f"Detenido: {e} Lo ya guardado se conserva; reintenta más tarde.")
            if a.cmd == "descargar":
                return 2
    if a.cmd in ("construir", "run"):
        from .build_dataset import construir
        meta = construir()
        t, v = meta["totales"], meta["validacion"]
        print(f"Registros: {t['registros']} · entidades: {t['entidades']} · periodos: {t['periodos']} "
              f"· clasificadoras: {t['clasificadoras']}")
        if v["comparables"]:
            print(f"Coincidencia con las flechas de la SBS: {v['coincidencias']}/{v['comparables']} ({v['tasa']:.1%})")
        if meta["alias_pendientes"]:
            print(f"Hay {meta['alias_pendientes']} posibles alias de entidades por revisar: "
                  "data/processed/propuestas_alias.csv")
    if a.cmd == "indicadores":
        from . import indicadores
        if not a.sin_descarga:
            r = indicadores.descargar(a.pausa)
            print(f"Archivos nuevos: {r['nuevos']}")
            for u in r["faltan"]:
                print("  No disponible:", u)
        d = indicadores.construir()
        print(f"Indicadores: {len(d)} filas · {d['entidad_id'].nunique()} entidades · {d['mes'].min()} a {d['mes'].max()}")
    if a.cmd == "modelar":
        import warnings
        warnings.filterwarnings("ignore", category=FutureWarning)  # aviso repetido de scikit-learn; no afecta al resultado
        from modelos import evaluar, exportar
        evaluar.ejecutar()
        exportar.todo()
    if a.cmd == "cobertura":
        from .normalize import fuentes_crudas
        f = fuentes_crudas()
        print(f"{len(f)} periodos con fuente:")
        for p, ruta in f.items():
            print(f"  {p}  {ruta.relative_to(ruta.parents[2])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
