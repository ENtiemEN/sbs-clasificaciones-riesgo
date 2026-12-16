"use client";

import { useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";

type Item = { id: string; nombre: string; tipo: string; vigente: boolean };

export const norm = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

export default function EntitySearch({ entidades }: { entidades: Item[] }) {
  const [q, setQ] = useState("");
  const [abierto, setAbierto] = useState(false);
  const [activo, setActivo] = useState(0);
  const router = useRouter();
  const ref = useRef<HTMLInputElement>(null);

  const resultados = useMemo(() => {
    const t = norm(q.trim());
    if (!t) return [];
    return entidades.filter((e) => norm(e.nombre).includes(t)).slice(0, 8);
  }, [q, entidades]);

  const ir = (id: string) => {
    setQ("");
    setAbierto(false);
    ref.current?.blur();
    router.push(`/entidad/${id}`);
  };

  return (
    <div className="relative">
      <input
        ref={ref}
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setAbierto(true);
          setActivo(0);
        }}
        onFocus={() => setAbierto(true)}
        onBlur={() => setTimeout(() => setAbierto(false), 150)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") setActivo((a) => Math.min(a + 1, resultados.length - 1));
          if (e.key === "ArrowUp") setActivo((a) => Math.max(a - 1, 0));
          if (e.key === "Enter" && resultados[activo]) ir(resultados[activo].id);
          if (e.key === "Escape") setAbierto(false);
        }}
        placeholder="Buscar entidad…"
        aria-label="Buscar entidad"
        className="w-44 rounded-md border border-line bg-surface px-3 py-1.5 text-sm outline-none placeholder:text-ink-3 focus:border-accent"
      />
      {abierto && resultados.length > 0 && (
        <ul className="card absolute right-0 z-20 mt-1 w-80 overflow-hidden p-1 shadow-lg" role="listbox">
          {resultados.map((r, i) => (
            <li key={r.id}>
              <button
                type="button"
                onMouseDown={() => ir(r.id)}
                className={`flex w-full items-baseline justify-between gap-3 rounded-md px-3 py-2 text-left text-sm ${i === activo ? "bg-surface-2" : ""}`}
              >
                <span className="truncate">{r.nombre}</span>
                <span className="shrink-0 text-xs text-ink-3">{r.vigente ? r.tipo : "histórica"}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
