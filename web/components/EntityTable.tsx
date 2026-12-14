"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ECR_NOMBRE, ECR_ORDEN, etiquetaPeriodo, sectorCorto } from "@/lib/scale";
import { Nota } from "./ui";

export type FilaEntidad = {
  id: string;
  nombre: string;
  tipo: string;
  vigente: boolean;
  desde: string;
  hasta: string;
  ultimas: Record<string, string>;
  promedio: number | null;
  tendencia: number | null; // cambio del promedio en los últimos 4 semestres
  serie: (number | null)[]; // promedio por periodo (para la mini línea)
};

const norm = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function Mini({ serie }: { serie: (number | null)[] }) {
  const w = 96, h = 24;
  const pts = serie.map((v, i) => (v == null ? null : [(i / (serie.length - 1)) * w, h - ((v - 1) / 14) * h] as const));
  let d = "";
  let pen = false;
  for (const p of pts) {
    if (!p) { pen = false; continue; }
    d += `${pen ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`;
    pen = true;
  }
  return (
    <svg width={w} height={h} aria-hidden className="overflow-visible">
      <path d={d} fill="none" stroke="var(--accent)" strokeWidth={1.5} strokeLinejoin="round" />
    </svg>
  );
}

export default function EntityTable({ filas, tipos }: { filas: FilaEntidad[]; tipos: string[] }) {
  const [q, setQ] = useState("");
  const [tipo, setTipo] = useState("");
  const [soloVigentes, setSoloVigentes] = useState(true);
  const [orden, setOrden] = useState<"nombre" | "promedio" | "tendencia">("nombre");

  const vista = useMemo(() => {
    const t = norm(q);
    const r = filas.filter((f) => (!soloVigentes || f.vigente) && (!tipo || f.tipo === tipo) && norm(f.nombre).includes(t));
    return r.sort((a, b) =>
      orden === "nombre" ? a.nombre.localeCompare(b.nombre) : (b[orden] ?? -99) - (a[orden] ?? -99),
    );
  }, [filas, q, tipo, soloVigentes, orden]);

  // Oculta columnas de clasificadoras sin ninguna nota en la vista filtrada (p. ej. Class, que ya no publica).
  const columnas = ECR_ORDEN.filter((c) => vista.some((f) => f.ultimas[c]));

  const sel = "rounded-md border border-line bg-surface px-3 py-1.5 text-sm";
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filtrar por nombre…" aria-label="Filtrar por nombre" className={`${sel} w-60`} />
        <select value={tipo} onChange={(e) => setTipo(e.target.value)} aria-label="Tipo de entidad" className={sel}>
          <option value="">Todos los tipos</option>
          {tipos.map((t) => <option key={t} value={t}>{sectorCorto(t)}</option>)}
        </select>
        <select value={orden} onChange={(e) => setOrden(e.target.value as typeof orden)} aria-label="Ordenar" className={sel}>
          <option value="nombre">Orden: nombre</option>
          <option value="promedio">Orden: nota promedio</option>
          <option value="tendencia">Orden: tendencia (2 años)</option>
        </select>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          <input type="checkbox" checked={soloVigentes} onChange={(e) => setSoloVigentes(e.target.checked)} />
          Solo clasificadas en el último periodo
        </label>
        <span className="ml-auto text-sm text-ink-2 num">{vista.length} entidades</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-ink-2">
              <th className="px-3 py-2 font-medium">Entidad</th>
              {columnas.map((c) => <th key={c} className="px-3 py-2 font-medium whitespace-nowrap">{ECR_NOMBRE[c]}</th>)}
              <th className="px-3 py-2 font-medium">Trayectoria 2012–2026</th>
              <th className="px-3 py-2 font-medium">Tendencia 2 años</th>
            </tr>
          </thead>
          <tbody>
            {vista.map((f) => (
              <tr key={f.id} className="hover:bg-surface-2">
                <td className="border-t border-line px-3 py-2">
                  <Link href={`/entidad/${f.id}`} className="link font-medium">{f.nombre}</Link>
                  <div className="text-xs text-ink-3">
                    {sectorCorto(f.tipo)}
                    {!f.vigente && ` · hasta ${etiquetaPeriodo(f.hasta)}`}
                  </div>
                </td>
                {columnas.map((c) => (
                  <td key={c} className="border-t border-line px-3 py-2">
                    {f.ultimas[c] ? <Nota nota={f.ultimas[c]} /> : <span className="text-ink-3">·</span>}
                  </td>
                ))}
                <td className="border-t border-line px-3 py-2"><Mini serie={f.serie} /></td>
                <td className="border-t border-line px-3 py-2 num whitespace-nowrap">
                  {f.tendencia == null ? (
                    <span className="text-ink-3">—</span>
                  ) : f.tendencia > 0.05 ? (
                    <span className="text-up">▲ +{f.tendencia.toFixed(1)}</span>
                  ) : f.tendencia < -0.05 ? (
                    <span className="text-down">▼ {f.tendencia.toFixed(1)}</span>
                  ) : (
                    <span className="text-ink-2">= estable</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
