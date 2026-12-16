"use client";

import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { norm } from "./EntitySearch";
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
const INICIALES = ["mibanco", "banco-falabella", "alfin-banco"];
const sinCambios = () => () => {};

export default function Compare({ entidades, periodos }: { entidades: EntCompare[]; periodos: string[] }) {
  const [selElegida, setSel] = useState<string[] | null>(null);
  const [fuenteElegida, setFuente] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [abierto, setAbierto] = useState(false);
  const [activo, setActivo] = useState(0);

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
  const lleno = sel.length >= MAX;
  const opciones = entidades.filter((e) => !sel.includes(e.id) && norm(e.nombre).includes(norm(q.trim())));
  const anadir = (id: string) => {
    setSel([...sel, id]);
    setQ("");
    setActivo(0);
    setAbierto(false);
  };
  const mover = (paso: number) => {
    const i = Math.max(0, Math.min(activo + paso, opciones.length - 1));
    setActivo(i);
    if (opciones[i]) document.getElementById(`opcion-${opciones[i].id}`)?.scrollIntoView({ block: "nearest" });
  };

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
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <div className="relative w-full sm:w-80">
          <input
            value={q}
            disabled={lleno}
            onChange={(e) => {
              setQ(e.target.value);
              setAbierto(true);
              setActivo(0);
            }}
            onFocus={() => setAbierto(true)}
            onClick={() => setAbierto(true)}
            onBlur={() => setAbierto(false)}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                setAbierto(true);
                mover(e.key === "ArrowDown" ? 1 : -1);
              }
              if (e.key === "Enter" && abierto && opciones[activo]) anadir(opciones[activo].id);
              if (e.key === "Escape") setAbierto(false);
            }}
            role="combobox"
            aria-expanded={abierto && !lleno}
            aria-controls="opciones-comparar"
            aria-activedescendant={abierto && opciones[activo] ? `opcion-${opciones[activo].id}` : undefined}
            aria-label="Añadir entidad"
            autoComplete="off"
            placeholder={lleno ? `Máximo ${MAX}: quita una para añadir otra` : "Buscar y añadir entidad…"}
            className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm outline-none placeholder:text-ink-2 focus:border-accent disabled:cursor-not-allowed disabled:bg-surface-2"
          />
          {abierto && !lleno && (
            <ul id="opciones-comparar" role="listbox" onMouseDown={(e) => e.preventDefault()} className="card absolute z-20 mt-1 max-h-72 w-full overflow-y-auto p-1 shadow-lg">
              {opciones.map((e, i) => (
                <li
                  key={e.id}
                  id={`opcion-${e.id}`}
                  role="option"
                  aria-selected={i === activo}
                  onClick={() => anadir(e.id)}
                  className={`flex cursor-pointer items-baseline justify-between gap-3 rounded px-3 py-2 text-sm hover:bg-surface-2 ${i === activo ? "bg-surface-2" : ""}`}
                >
                  <span className="truncate">{e.nombre}</span>
                  <span className="shrink-0 text-xs text-ink-3">{sectorCorto(e.tipo)}</span>
                </li>
              ))}
              {!opciones.length && <li className="px-3 py-2 text-sm text-ink-2">Sin resultados</li>}
            </ul>
          )}
        </div>
        <select value={fuente} onChange={(e) => setFuente(e.target.value)} aria-label="Fuente de la nota" className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm sm:ml-auto sm:w-auto">
          <option value="consenso">Nota de consenso (promedio)</option>
          {ECR_ORDEN.map((c) => <option key={c} value={c}>Solo {ECR_NOMBRE[c]}</option>)}
        </select>
      </div>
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
      </div>
      {series.length ? (
        <RatingTimeline series={series} periodos={rango} height={420} ariaLabel="Comparación de la evolución de las notas" />
      ) : (
        <p className="py-16 text-center text-sm text-ink-2">Elige entidades con notas de esta clasificadora.</p>
      )}
    </div>
  );
}

