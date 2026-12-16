"use client";

import type { EChartsOption } from "echarts";
import Chart, { tooltipBase } from "./Chart";

const num = (v: number, d = 3) => v.toLocaleString("es-PE", { minimumFractionDigits: d, maximumFractionDigits: d });

/** Macro-F1 por modelo con su intervalo del 95 %. Gris = línea base. */
export function ComparaModelos({ filas }: { filas: { nombre: string; f1: number; ic: [number, number]; base: boolean }[] }) {
  const d = [...filas].reverse();
  const color = (b: boolean) => (b ? "var(--ink-3)" : "var(--series-1)");
  const option: EChartsOption = {
    grid: { left: 8, right: 56, top: 8, bottom: 28, containLabel: true },
    tooltip: {
      ...tooltipBase,
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { opacity: 0.08 } },
      formatter: (p) => {
        const f = d[(p as unknown as { dataIndex: number }[])[0].dataIndex];
        return `${f.nombre}<br/>Macro-F1 <b>${num(f.f1)}</b><br/>Intervalo 95 %: ${num(f.ic[0])} a ${num(f.ic[1])}`;
      },
    },
    xAxis: { type: "value", min: 0.2, max: 0.6, interval: 0.1, axisLabel: { color: "var(--ink-2)", formatter: (v: number) => num(v, 1) }, splitLine: { lineStyle: { color: "var(--grid)" } } },
    yAxis: { type: "category", data: d.map((f) => f.nombre), axisLabel: { color: "var(--ink)" }, axisLine: { show: false }, axisTick: { show: false } },
    series: [
      ...d.map((f, i) => ({
        type: "line" as const,
        silent: true,
        symbol: "none",
        lineStyle: { width: 2, color: color(f.base), opacity: 0.45 },
        data: [[f.ic[0], i], [f.ic[1], i]],
      })),
      {
        type: "scatter",
        symbolSize: 11,
        data: d.map((f, i) => ({ value: [f.f1, i], itemStyle: { color: color(f.base), borderColor: "var(--surface)", borderWidth: 2 } })),
        label: { show: true, position: "top", distance: 4, color: "var(--ink)", formatter: (p) => num((p.value as number[])[0]) },
      },
    ],
  };
  return <Chart option={option} height={330} ariaLabel="Macro-F1 de cada modelo con intervalo de confianza" />;
}

export function Importancia({ filas }: { filas: { familia: string; pr_auc: number }[] }) {
  const d = [...filas].reverse();
  const option: EChartsOption = {
    grid: { left: 8, right: 24, top: 8, bottom: 28, containLabel: true },
    tooltip: { ...tooltipBase, trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { opacity: 0.08 } }, valueFormatter: (v) => num(v as number) },
    xAxis: { type: "value", axisLabel: { color: "var(--ink-2)", hideOverlap: true, formatter: (v: number) => num(v, 2) }, splitLine: { lineStyle: { color: "var(--grid)" } } },
    yAxis: { type: "category", data: d.map((f) => f.familia), axisLabel: { color: "var(--ink)" }, axisLine: { show: false }, axisTick: { show: false } },
    series: [{ name: "Caída de PR-AUC", type: "bar", barMaxWidth: 18, itemStyle: { color: "var(--series-1)", borderRadius: [0, 4, 4, 0] }, data: d.map((f) => f.pr_auc) }],
  };
  return <Chart option={option} height={330} ariaLabel="Importancia de cada familia de variables para anticipar bajas" />;
}
