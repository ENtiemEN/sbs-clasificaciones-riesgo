"use client";

import { useState } from "react";
import type { EChartsOption } from "echarts";
import Chart, { tooltipBase } from "./Chart";
import type { SectorRow } from "@/lib/types";
import { etiquetaPeriodo, GRUPOS, LETRA_VAR, LETRAS, notaDeRango, SECTORES_PRINCIPALES, sectorCorto } from "@/lib/scale";

const leyenda = { bottom: 0, icon: "roundRect", itemWidth: 14, itemHeight: 8, textStyle: { color: "var(--ink-2)" } };
const ejeX = (periodos: string[]) => ({
  type: "category" as const,
  data: periodos.map(etiquetaPeriodo),
  boundaryGap: false,
  axisLine: { lineStyle: { color: "var(--axis)" } },
  axisTick: { show: false },
  axisLabel: { color: "var(--ink-2)", hideOverlap: true },
});

export function Distribucion({ filas, periodos }: { filas: SectorRow[]; periodos: string[] }) {
  const [sector, setSector] = useState("todos");
  const opciones = ["todos", ...SECTORES_PRINCIPALES];
  const sel = filas.filter((f) => sector === "todos" || f.tipo_actual === sector);
  const totales = periodos.map((p) => sel.filter((f) => f.periodo === p).reduce((a, f) => a + LETRAS.reduce((b, l) => b + (f[l] ?? 0), 0), 0));
  const datos = (l: (typeof LETRAS)[number]) =>
    periodos.map((p, i) => {
      const n = sel.filter((f) => f.periodo === p).reduce((a, f) => a + (f[l] ?? 0), 0);
      return totales[i] ? +((100 * n) / totales[i]).toFixed(1) : 0;
    });
  const option: EChartsOption = {
    grid: { left: 40, right: 16, top: 12, bottom: 56 },
    legend: { ...leyenda, data: LETRAS.map((l) => `${l} · ${GRUPOS[l]}`) },
    tooltip: {
      ...tooltipBase,
      trigger: "axis",
      valueFormatter: (v) => `${v}%`,
    },
    xAxis: ejeX(periodos),
    yAxis: { type: "value", max: 100, axisLabel: { color: "var(--ink-2)", formatter: "{value}%" }, splitLine: { lineStyle: { color: "var(--grid)" } } },
    series: LETRAS.map((l) => ({
      name: `${l} · ${GRUPOS[l]}`,
      type: "line",
      stack: "total",
      symbol: "none",
      areaStyle: { color: LETRA_VAR[l], opacity: 1 },
      lineStyle: { width: 2, color: "var(--surface)" },
      itemStyle: { color: LETRA_VAR[l] },
      data: datos(l),
    })),
  };
  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="Filtrar por sector">
        {opciones.map((o) => (
          <button
            key={o}
            type="button"
            onClick={() => setSector(o)}
            aria-pressed={sector === o}
            className={`rounded-full border px-3 py-1 text-xs ${sector === o ? "border-accent bg-accent text-surface" : "border-line text-ink-2 hover:bg-surface-2"}`}
          >
            {o === "todos" ? "Todo el sistema" : sectorCorto(o)}
          </button>
        ))}
      </div>
      <Chart option={option} height={340} ariaLabel="Distribución porcentual de las notas por letra a lo largo del tiempo" />
    </div>
  );
}

export function MedianasSector({ filas, periodos }: { filas: SectorRow[]; periodos: string[] }) {
  const option: EChartsOption = {
    grid: { left: 44, right: 136, top: 12, bottom: 32 },
    tooltip: {
      ...tooltipBase,
      trigger: "axis",
      valueFormatter: (v) => (typeof v === "number" ? `${notaDeRango(Math.round(v))} (${v.toFixed(1)})` : "—"),
    },
    xAxis: ejeX(periodos),
    yAxis: {
      type: "value",
      min: 6,
      max: 15,
      interval: 1,
      axisLabel: { color: "var(--ink-2)", formatter: (v: number) => notaDeRango(v) },
      splitLine: { lineStyle: { color: "var(--grid)" } },
    },
    series: SECTORES_PRINCIPALES.map((s, i) => ({
      name: sectorCorto(s),
      type: "line",
      symbol: "none",
      lineStyle: { width: 2, color: `var(--series-${i + 1})` },
      itemStyle: { color: `var(--series-${i + 1})` },
      endLabel: { show: true, formatter: sectorCorto(s), color: "var(--ink)", fontSize: 12 },
      labelLayout: { moveOverlap: "shiftY" },
      data: periodos.map((p) => filas.find((f) => f.periodo === p && f.tipo_actual === s)?.media ?? null),
    })),
  };
  return (
    <div>
      <Chart option={option} height={320} ariaLabel="Nota promedio por sector en el tiempo" />
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2">
        {SECTORES_PRINCIPALES.map((s, i) => (
          <li key={s} className="flex items-center gap-1.5">
            <span className="inline-block h-[3px] w-3 rounded-full" style={{ background: `var(--series-${i + 1})` }} />
            {sectorCorto(s)}
          </li>
        ))}
      </ul>
    </div>
  );
}
