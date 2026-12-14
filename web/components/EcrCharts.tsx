"use client";

import type { EChartsOption } from "echarts";
import Chart, { tooltipBase } from "./Chart";
import { ECR_NOMBRE, ecrSlot, etiquetaPeriodo } from "@/lib/scale";

const ejeX = (periodos: string[]) => ({
  type: "category" as const,
  data: periodos.map(etiquetaPeriodo),
  axisLine: { lineStyle: { color: "var(--axis)" } },
  axisTick: { show: false },
  axisLabel: { color: "var(--ink-2)", hideOverlap: true },
});
const ejeY = (fmt = "{value}") => ({
  type: "value" as const,
  axisLabel: { color: "var(--ink-2)", formatter: fmt },
  splitLine: { lineStyle: { color: "var(--grid)" } },
});

export function Cobertura({ periodos, series }: { periodos: string[]; series: { c: string; valores: number[] }[] }) {
  const option: EChartsOption = {
    grid: { left: 40, right: 16, top: 12, bottom: 56 },
    legend: { bottom: 0, icon: "roundRect", itemWidth: 14, itemHeight: 4, textStyle: { color: "var(--ink-2)" } },
    tooltip: { ...tooltipBase, trigger: "axis" },
    xAxis: { ...ejeX(periodos), boundaryGap: false },
    yAxis: ejeY(),
    series: series.map((s) => ({
      name: ECR_NOMBRE[s.c],
      type: "line",
      symbol: "none",
      lineStyle: { width: 2, color: ecrSlot(s.c) },
      itemStyle: { color: ecrSlot(s.c) },
      data: s.valores,
    })),
  };
  return <Chart option={option} height={320} ariaLabel="Número de entidades clasificadas por cada clasificadora en el tiempo" />;
}

export function Divergencia({ periodos, una, dos }: { periodos: string[]; una: number[]; dos: number[] }) {
  const option: EChartsOption = {
    grid: { left: 44, right: 16, top: 12, bottom: 56 },
    legend: { bottom: 0, icon: "roundRect", itemWidth: 14, itemHeight: 4, textStyle: { color: "var(--ink-2)" } },
    tooltip: { ...tooltipBase, trigger: "axis", valueFormatter: (v) => `${v}%` },
    xAxis: { ...ejeX(periodos), boundaryGap: false },
    yAxis: { ...ejeY("{value}%"), max: 100 },
    series: [
      { name: "Difieren en ≥ 1 escalón", type: "line", symbol: "none", lineStyle: { width: 2, color: "var(--series-1)" }, itemStyle: { color: "var(--series-1)" }, data: una },
      { name: "Difieren en ≥ 2 escalones", type: "line", symbol: "none", lineStyle: { width: 2, color: "var(--series-2)" }, itemStyle: { color: "var(--series-2)" }, data: dos },
    ],
  };
  return <Chart option={option} height={300} ariaLabel="Porcentaje de entidades con notas distintas entre clasificadoras" />;
}

export function Acuerdo({ ecrs, matriz }: { ecrs: string[]; matriz: { i: number; j: number; v: number | null; n: number }[] }) {
  const nombres = ecrs.map((c) => ECR_NOMBRE[c]);
  const option: EChartsOption = {
    grid: { left: 130, right: 16, top: 8, bottom: 70 },
    tooltip: {
      ...tooltipBase,
      formatter: (p) => {
        const d = (p as unknown as { data: { value: [number, number, number | null]; n: number } }).data;
        const [i, j, v] = d.value;
        return v == null
          ? `${nombres[j]} · ${nombres[i]}<br/>Sin entidades en común`
          : `${nombres[j]} · ${nombres[i]}<br/><b>${v}%</b> de coincidencia exacta<br/><span style="color:var(--ink-2)">${d.n} pares entidad-semestre</span>`;
      },
    },
    xAxis: { type: "category", data: nombres, axisLabel: { color: "var(--ink-2)", rotate: 30, interval: 0 }, axisLine: { show: false }, axisTick: { show: false }, splitArea: { show: false } },
    yAxis: { type: "category", data: nombres, axisLabel: { color: "var(--ink-2)" }, axisLine: { show: false }, axisTick: { show: false } },
    visualMap: { show: false, min: 0, max: 100, inRange: { color: ["var(--seq-0)", "var(--seq-1)"] } },
    series: [
      {
        type: "heatmap",
        data: matriz.filter((m) => m.i !== m.j).map((m) => ({ value: [m.i, m.j, m.v], n: m.n, label: (m.v ?? 0) > 55 ? { color: "var(--seq-ink-hi)", textBorderWidth: 0 } : undefined })),
        label: { show: true, formatter: (p) => { const v = (p.data as { value: (number | null)[] }).value[2]; return v == null ? "—" : `${v}%`; }, color: "var(--ink)", fontSize: 11, textBorderColor: "var(--surface)", textBorderWidth: 2 },
        itemStyle: { borderColor: "var(--surface)", borderWidth: 2, borderRadius: 4 },
      },
    ],
  };
  return <Chart option={option} height={330} ariaLabel="Porcentaje de coincidencia exacta entre pares de clasificadoras" />;
}
