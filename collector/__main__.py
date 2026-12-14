"""CLI: python -m collector {descargar,construir,run,cobertura}"""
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
    if a.cmd == "cobertura":
        from .normalize import fuentes_crudas
        f = fuentes_crudas()
        print(f"{len(f)} periodos con fuente:")
        for p, ruta in f.items():
            print(f"  {p}  {ruta.relative_to(ruta.parents[2])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
