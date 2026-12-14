"use client";

import { useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import Chart, { tooltipBase } from "./Chart";
import type { Transition } from "@/lib/types";
import { GRUPOS, LETRAS, SECTORES_PRINCIPALES, sectorCorto } from "@/lib/scale";

const DESTINOS = [...LETRAS, "Sale"] as const;
const MIN_CASOS = 20;

export default function TransitionMatrix({ datos, anios }: { datos: Transition[]; anios: string[] }) {
  const [sector, setSector] = useState("");
  const [desde, setDesde] = useState(anios[0]);
  const [hasta, setHasta] = useState(anios[anios.length - 1]);

  const { celdas, totales, resumen } = useMemo(() => {
    const sel = datos.filter((t) => (!sector || t.t === sector) && t.p.slice(0, 4) >= desde && t.p.slice(0, 4) <= hasta);
    const cuenta = new Map<string, number>();
    for (const t of sel) cuenta.set(`${t.d}>${t.h}`, (cuenta.get(`${t.d}>${t.h}`) ?? 0) + t.n);
    const totales = LETRAS.map((d) => DESTINOS.reduce((a, h) => a + (cuenta.get(`${d}>${h}`) ?? 0), 0));
    const celdas = LETRAS.flatMap((d, i) =>
      DESTINOS.map((h, j) => {
        const n = cuenta.get(`${d}>${h}`) ?? 0;
        return { i, j, n, pct: totales[i] ? +((100 * n) / totales[i]).toFixed(1) : null };
      }),
    );
    let igual = 0, sube = 0, baja = 0, sale = 0;
    for (const t of sel) {
      if (t.h === "Sale") sale += t.n;
      else if (t.h === t.d) igual += t.n;
      else if (t.h < t.d) sube += t.n; // "A" < "B": hacia una letra mejor
      else baja += t.n;
    }
    const tot = igual + sube + baja + sale;
    return { celdas, totales, resumen: { tot, igual, sube, baja, sale } };
  }, [datos, sector, desde, hasta]);

  const option: EChartsOption = {
    grid: { left: 150, right: 16, top: 34, bottom: 8 },
    tooltip: {
      ...tooltipBase,
      formatter: (p) => {
        const d = (p as unknown as { data: { value: [number, number, number | null]; n: number } }).data;
        const [j, i] = d.value;
        return `${totales[i] < MIN_CASOS ? '<span style="color:var(--ink-2)">Muestra pequeña</span><br/>' : ""}Desde <b>${LETRAS[i]}</b> → ${DESTINOS[j] === "Sale" ? "<b>deja de figurar</b>" : `<b>${DESTINOS[j]}</b>`}<br/>${d.value[2] ?? 0}% · ${d.n} casos de ${totales[i]}`;
      },
    },
    xAxis: {
      type: "category",
      position: "top",
      data: DESTINOS.map((d) => (d === "Sale" ? "Sale / retiro" : `→ ${d}`)),
      axisLabel: { color: "var(--ink-2)", interval: 0 },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    yAxis: {
      type: "category",
      inverse: true,
      data: LETRAS.map((l, i) => `${l} · ${GRUPOS[l]} (${totales[i]})${totales[i] < MIN_CASOS ? " *" : ""}`),
      axisLabel: { color: "var(--ink-2)" },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    visualMap: { show: false, min: 0, max: 100, inRange: { color: ["var(--seq-0)", "var(--seq-1)"] } },
    series: [
      {
        type: "heatmap",
        data: celdas.map((c) => {
          const pequena = totales[c.i] < MIN_CASOS;
          return {
            value: [c.j, c.i, c.pct],
            n: c.n,
            itemStyle: pequena ? { opacity: 0.35 } : undefined,
            label: (c.pct ?? 0) > 55 && !pequena ? { color: "var(--seq-ink-hi)" } : undefined,
          };
        }),
        label: {
          show: true,
          color: "var(--ink)",
          formatter: (p) => {
            const v = (p.data as { value: (number | null)[] }).value[2];
            return v == null ? "—" : v === 0 ? "0" : `${v}%`;
          },
        },
        itemStyle: { borderColor: "var(--surface)", borderWidth: 2, borderRadius: 4 },
      },
    ],
  };

  const pct = (n: number) => (resumen.tot ? `${((100 * n) / resumen.tot).toFixed(1)}%` : "—");
  const sel = "rounded-md border border-line bg-surface px-3 py-1.5 text-sm";
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <select value={sector} onChange={(e) => setSector(e.target.value)} aria-label="Sector" className={sel}>
          <option value="">Todos los sectores</option>
          {SECTORES_PRINCIPALES.map((s) => <option key={s} value={s}>{sectorCorto(s)}</option>)}
        </select>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          De
          <select value={desde} onChange={(e) => setDesde(e.target.value)} className={sel}>
            {anios.filter((a) => a <= hasta).map((a) => <option key={a}>{a}</option>)}
          </select>
          a
          <select value={hasta} onChange={(e) => setHasta(e.target.value)} className={sel}>
            {anios.filter((a) => a >= desde).map((a) => <option key={a}>{a}</option>)}
          </select>
        </label>
      </div>
      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ["Mantiene la letra", resumen.igual, "text-ink"],
          ["Sube de letra", resumen.sube, "text-up"],
          ["Baja de letra", resumen.baja, "text-down"],
          ["Deja de figurar", resumen.sale, "text-ink-2"],
        ].map(([l, n, c]) => (
          <div key={l as string} className="rounded-lg bg-surface-2 px-4 py-3">
            <div className="text-xs text-ink-2">{l}</div>
            <div className={`text-xl font-semibold num ${c}`}>{pct(n as number)}</div>
            <div className="text-xs text-ink-3 num">{(n as number).toLocaleString("es-PE")} casos</div>
          </div>
        ))}
      </div>
      <Chart option={option} height={300} ariaLabel="Matriz de transición semestral entre letras de clasificación" />
      {totales.some((t) => t > 0 && t < MIN_CASOS) && (
        <p className="mt-2 text-xs text-ink-2">
          * Fila atenuada: menos de {MIN_CASOS} casos en la selección. Los porcentajes son poco fiables con muestras tan pequeñas.
        </p>
      )}
    </div>
  );
}
