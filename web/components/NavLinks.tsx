"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export const NAV = [
  ["/", "Panorama"],
  ["/entidades", "Entidades"],
  ["/comparar", "Comparar"],
  ["/clasificadoras", "Clasificadoras"],
  ["/transiciones", "Transiciones"],
  ["/prediccion", "Predicción"],
  ["/metodologia", "Metodología"],
] as const;

/** La sección a la que pertenece una ruta (/entidad/x cuenta como Entidades). */
export function seccionDe(path: string): string {
  if (path.startsWith("/entidad/")) return "/entidades";
  return NAV.find(([href]) => href !== "/" && path.startsWith(href))?.[0] ?? "/";
}

export default function NavLinks() {
  const activa = seccionDe(usePathname());
  return (
    <nav className="flex flex-wrap gap-1 text-sm" aria-label="Secciones">
      {NAV.map(([href, label]) => {
        const on = href === activa;
        return (
          <Link
            key={href}
            href={href}
            aria-current={on ? "page" : undefined}
            className={`relative rounded-md px-2.5 py-1.5 ${
              on ? "bg-surface-2 font-medium text-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink"
            }`}
          >
            {label}
            {on && <span aria-hidden className="absolute inset-x-2.5 -bottom-[9px] h-0.5 rounded-full bg-accent" />}
          </Link>
        );
      })}
    </nav>
  );
}
