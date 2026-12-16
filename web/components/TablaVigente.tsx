"use client";

import Link from "next/link";
import { useState } from "react";
import { ECR_NOMBRE } from "@/lib/scale";
import type { Vigente } from "@/lib/types";
import { Nota, td, th } from "./ui";

const pct = (v: number) => `${(100 * v).toFixed(0)}%`;

export default function TablaVigente({ filas }: { filas: Vigente[] }) {
  const tipos = [...new Set(filas.map((f) => f.tipo))].sort();
  const [tipo, setTipo] = useState("");
  const [orden, setOrden] = useState<"p_baja" | "p_sube">("p_baja");
  const [todo, setTodo] = useState(false);
  const lista = filas.filter((f) => !tipo || f.tipo === tipo).sort((a, b) => b[orden] - a[orden]);
  const control = "rounded-md border border-line bg-surface px-3 py-1.5 text-sm";
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-3">
        <select aria-label="Tipo de entidad" className={control} value={tipo} onChange={(e) => setTipo(e.target.value)}>
          <option value="">Todos los tipos</option>
          {tipos.map((t) => <option key={t}>{t}</option>)}
        </select>
        <select aria-label="Orden" className={control} value={orden} onChange={(e) => setOrden(e.target.value as typeof orden)}>
          <option value="p_baja">Mayor probabilidad de baja</option>
          <option value="p_sube">Mayor probabilidad de subida</option>
        </select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm max-sm:[&_td]:px-1.5 max-sm:[&_th]:px-1.5">
          <thead>
            <tr>
              <th className={th}>Entidad</th><th className={`${th} hidden sm:table-cell`}>Tipo</th><th className={th}>Clasificadora</th><th className={th}>Nota hoy</th>
              <th className={`${th} text-right`}>Baja</th><th className={`${th} text-right`}>Se mantiene</th><th className={`${th} text-right`}>Sube</th>
            </tr>
          </thead>
          <tbody>
            {(todo ? lista : lista.slice(0, 12)).map((f) => (
              <tr key={f.entidad_id + f.ecr}>
                <td className={td}><Link href={`/entidad/${f.entidad_id}`} className="font-medium hover:underline">{f.entidad}</Link></td>
                <td className={`${td} hidden text-ink-2 sm:table-cell`}>{f.tipo}</td>
                <td className={`${td} text-ink-2`}>{ECR_NOMBRE[f.ecr]}</td>
                <td className={td}><Nota nota={f.nota} /></td>
                <td className={`${td} text-right num ${orden === "p_baja" ? "font-semibold" : ""}`}>{pct(f.p_baja)}</td>
                <td className={`${td} text-right num text-ink-2`}>{pct(f.p_mantiene)}</td>
                <td className={`${td} text-right num ${orden === "p_sube" ? "font-semibold" : ""}`}>{pct(f.p_sube)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {lista.length > 12 && (
        <button onClick={() => setTodo(!todo)} className="mt-3 text-sm font-medium text-accent hover:underline">
          {todo ? "Ver menos" : `Ver las ${lista.length}`}
        </button>
      )}
    </>
  );
}
