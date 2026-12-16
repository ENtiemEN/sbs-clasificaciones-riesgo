"use client";

import { useEffect, useSyncExternalStore } from "react";
import { usePathname, useRouter } from "next/navigation";
import { NAV } from "./NavLinks";

const CLAVE = "ruta-previa";

/** Registra la ruta anterior dentro del sitio (para saber si "volver" se queda en la web). */
export function RouteTracker() {
  const path = usePathname();
  useEffect(() => {
    try {
      const actual = sessionStorage.getItem("ruta-actual");
      if (actual && actual !== path) sessionStorage.setItem(CLAVE, actual);
      sessionStorage.setItem("ruta-actual", path);
    } catch {}
  }, [path]);
  return null;
}

const sinCambios = () => () => {};
const leePrevia = () => {
  try {
    return sessionStorage.getItem(CLAVE);
  } catch {
    return null;
  }
};

/** "← Volver": regresa a la página anterior del sitio o, si se entró directo, a la sección madre. */
export default function BackLink() {
  const path = usePathname();
  const router = useRouter();
  const previa = useSyncExternalStore(sinCambios, leePrevia, () => null);

  if (path === "/") return null;
  const madre = path.startsWith("/entidad/") ? "/entidades" : "/";
  const destino = previa && previa !== path ? previa : madre;
  const nombre = NAV.find(([h]) => h === destino)?.[1]; // solo si el destino es una sección

  return (
    <button
      type="button"
      onClick={() => (previa && previa !== path ? router.back() : router.push(madre))}
      className="mb-3 inline-flex items-center gap-1.5 rounded-md text-sm text-ink-2 hover:text-ink"
    >
      <span aria-hidden>←</span> Volver{nombre ? ` a ${nombre}` : ""}
    </button>
  );
}
