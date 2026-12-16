"use client";

import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import RatingTimeline from "./RatingTimeline";
import type { Serie } from "@/lib/series";
import { ECR_NOMBRE, ECR_ORDEN, notaDeRango, RANGO, sectorCorto } from "@/lib/scale";

export type EntCompare = {
  id: string;
  nombre: string;
  tipo: string;
  consenso: (number | null)[];
  porEcr: Record<string, (string | null)[]>; // nota por periodo
};

const MAX = 4;
const INICIALES = ["mibanco", "banco-falabella", "banco-ripley", "alfin-banco"];
const sinCambios = () => () => {};

export default function Compare({ entidades, periodos }: { entidades: EntCompare[]; periodos: string[] }) {
  const [selElegida, setSel] = useState<string[] | null>(null);
  const [fuenteElegida, setFuente] = useState<string | null>(null);
  const [q, setQ] = useState("");

  // Estado en la URL para poder compartir la vista: manda lo elegido aquí; si no, lo que trae el enlace.
  const url = useSyncExternalStore(sinCambios, () => window.location.search, () => "");
  const deUrl = useMemo(() => {
    const u = new URLSearchParams(url);
    const existe = (id: string) => entidades.some((e) => e.id === id);
    const ids = (u.get("e") ?? "").split(",").filter(existe).slice(0, MAX);
    return { sel: ids.length ? ids : INICIALES.filter(existe), fuente: u.get("f") || "consenso" };
  }, [url, entidades]);
  const sel = selElegida ?? deUrl.sel;
  const fuente = fuenteElegida ?? deUrl.fuente;
  useEffect(() => {
    if (!selElegida && !fuenteElegida) return;
    const u = new URL(window.location.href);
    u.searchParams.set("e", sel.join(","));
    u.searchParams.set("f", fuente);
    window.history.replaceState(null, "", u);
  }, [sel, fuente, selElegida, fuenteElegida]);

  const byId = useMemo(() => new Map(entidades.map((e) => [e.id, e])), [entidades]);
  const sugerencias = q.trim()
    ? entidades.filter((e) => !sel.includes(e.id) && e.nombre.toLowerCase().includes(q.toLowerCase())).slice(0, 6)
    : [];

  const series: Serie[] = sel
    .map((id, i) => {
      const e = byId.get(id)!;
      const valores =
        fuente === "consenso"
          ? e.consenso.map((v, k) => ({ p: periodos[k], r: v, n: v == null ? "" : `${notaDeRango(Math.round(v))} (${v.toFixed(1)})` }))
          : (e.porEcr[fuente] ?? []).map((n, k) => ({ p: periodos[k], r: n ? (RANGO[n] ?? null) : null, n: n ?? "" }));
      return {
        id,
        nombre: e.nombre,
        color: `var(--series-${i + 1})`,
        puntos: valores.filter((v) => v.n).map((v) => ({ c: id, p: v.p, n: v.n, r: v.r, s: null })),
      };
    })
    .filter((s) => s.puntos.length);

  const conDatos = series.flatMap((s) => s.puntos.map((p) => p.p));
  const desde = conDatos.length ? conDatos.reduce((a, b) => (a < b ? a : b)) : periodos[0];
  const rango = periodos.filter((p) => p >= desde);

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        {sel.map((id, i) => (
          <span key={id} className="inline-flex items-center gap-2 rounded-full border border-line py-1 pl-3 pr-1 text-sm">
            <span className="inline-block h-[3px] w-3 rounded-full" style={{ background: `var(--series-${i + 1})` }} />
            {byId.get(id)?.nombre}
            <button type="button" onClick={() => setSel(sel.filter((x) => x !== id))} aria-label={`Quitar ${byId.get(id)?.nombre}`} className="rounded-full px-2 text-ink-3 hover:bg-surface-2 hover:text-ink">
              ×
            </button>
          </span>
        ))}
        {sel.length < MAX && (
          <div className="relative">
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Añadir entidad…" aria-label="Añadir entidad" className="w-52 rounded-md border border-line bg-surface px-3 py-1.5 text-sm" />
            {sugerencias.length > 0 && (
              <ul className="card absolute z-10 mt-1 w-72 p-1 shadow-lg">
                {sugerencias.map((e) => (
                  <li key={e.id}>
                    <button type="button" onClick={() => { setSel([...sel, e.id]); setQ(""); }} className="flex w-full justify-between gap-2 rounded px-3 py-1.5 text-left text-sm hover:bg-surface-2">
                      <span className="truncate">{e.nombre}</span>
                      <span className="text-xs text-ink-3">{sectorCorto(e.tipo)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <select value={fuente} onChange={(e) => setFuente(e.target.value)} aria-label="Fuente de la nota" className="ml-auto rounded-md border border-line bg-surface px-3 py-1.5 text-sm">
          <option value="consenso">Nota de consenso (promedio)</option>
          {ECR_ORDEN.map((c) => <option key={c} value={c}>Solo {ECR_NOMBRE[c]}</option>)}
        </select>
      </div>
      {series.length ? (
        <RatingTimeline series={series} periodos={rango} height={420} ariaLabel="Comparación de la evolución de las notas" />
      ) : (
        <p className="py-16 text-center text-sm text-ink-2">Elige entidades con notas de esta clasificadora.</p>
      )}
    </div>
  );
}

