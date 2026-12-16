"use client";

import Link from "next/link";
import { useState } from "react";
import { COLOR_NIVEL, nivelDe } from "@/lib/riesgo";
import { ECR_NOMBRE } from "@/lib/scale";
import type { Vigente } from "@/lib/types";
import { Nota } from "./ui";

/** Ranking de notas con mayor probabilidad de cambio. Cada fila lleva a la ficha de la entidad. */
export default function Vigilar({ filas }: { filas: Vigente[] }) {
  const tipos = [...new Set(filas.map((f) => f.tipo))].sort();
  const [tipo, setTipo] = useState("");
  const [campo, setCampo] = useState<"p_baja" | "p_sube">("p_baja");
  const [todo, setTodo] = useState(false);
  const lista = filas.filter((f) => !tipo || f.tipo === tipo).sort((a, b) => b[campo] - a[campo]);
  const tope = Math.max(...filas.map((f) => f[campo]));
  const boton = (on: boolean) => `rounded-md px-3 py-1.5 text-sm ${on ? "bg-surface-2 font-medium text-ink" : "text-ink-2 hover:text-ink"}`;
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex rounded-lg border border-line p-0.5" role="group" aria-label="Tipo de cambio">
          <button aria-pressed={campo === "p_baja"} className={boton(campo === "p_baja")} onClick={() => setCampo("p_baja")}>Podrían bajar</button>
          <button aria-pressed={campo === "p_sube"} className={boton(campo === "p_sube")} onClick={() => setCampo("p_sube")}>Podrían subir</button>
        </div>
        <select aria-label="Tipo de entidad" className="rounded-md border border-line bg-surface px-3 py-1.5 text-sm" value={tipo} onChange={(e) => setTipo(e.target.value)}>
          <option value="">Todos los tipos</option>
          {tipos.map((t) => <option key={t}>{t}</option>)}
        </select>
      </div>
      <ul>
        {(todo ? lista : lista.slice(0, 10)).map((f) => {
          const p = f[campo];
          const n = nivelDe(p);
          return (
            <li key={f.entidad_id + f.ecr}>
              <Link
                href={`/entidad/${f.entidad_id}`}
                title={`Baja ${Math.round(100 * f.p_baja)}% · se mantiene ${Math.round(100 * f.p_mantiene)}% · sube ${Math.round(100 * f.p_sube)}%`}
                className="grid grid-cols-[minmax(0,1fr)_3.5rem] items-center gap-x-4 gap-y-1 rounded-md px-2 py-2 hover:bg-surface-2 sm:grid-cols-[17rem_3.5rem_minmax(0,1fr)]"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium">{f.entidad}</span>
                  <span className="block truncate text-xs text-ink-2">{f.tipo} · {ECR_NOMBRE[f.ecr]}</span>
                </span>
                <span className="text-sm"><Nota nota={f.nota} /></span>
                <span className="col-span-2 flex items-center gap-2 sm:col-span-1">
                  <span className="h-4 rounded-r" style={{ width: `${(62 * p) / tope}%`, minWidth: 2, background: campo === "p_baja" ? COLOR_NIVEL[n] : "var(--up)" }} />
                  <span className="text-sm font-semibold num">{Math.round(100 * p)}%</span>
                  {campo === "p_baja" && <span className="whitespace-nowrap text-xs text-ink-2">riesgo {n.toLowerCase()}</span>}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
      {lista.length > 10 && (
        <button onClick={() => setTodo(!todo)} className="mt-3 px-2 text-sm font-medium text-accent hover:underline">
          {todo ? "Ver solo las 10 primeras" : `Ver las ${lista.length}`}
        </button>
      )}
      {campo === "p_sube" && <p className="mt-3 px-2 text-xs text-ink-2">Las subidas se anticipan peor que las bajas: toma esta lista solo como orientación.</p>}
    </>
  );
}
