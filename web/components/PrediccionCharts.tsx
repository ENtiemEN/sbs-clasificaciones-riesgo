"use client";

import type { EChartsOption } from "echarts";
import Chart, { tooltipBase } from "./Chart";
import { COLOR_NIVEL, nivelDe } from "@/lib/riesgo";
import { etiquetaPeriodo, notaDeRango } from "@/lib/scale";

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

const pct0 = (v: number) => `${Math.round(v)}%`;

/** Cuántas bajas se encuentran al revisar las notas de mayor a menor riesgo. */
export function CurvaRevision({ puntos }: { puntos: { revisado: number; encontrado: number; regla: number }[] }) {
  const clave = puntos.find((p) => Math.round(100 * p.revisado) === 20)!;
  const option: EChartsOption = {
    grid: { left: 8, right: 20, top: 36, bottom: 28, containLabel: true },
    legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 14, itemHeight: 3, textStyle: { color: "var(--ink-2)" }, data: ["Con el modelo", "Regla simple", "Al azar"] },
    tooltip: {
      ...tooltipBase,
      trigger: "axis",
      formatter: (p) => {
        const [x, y] = (p as unknown as { value: [number, number] }[])[0].value;
        const regla = puntos.find((q) => Math.abs(100 * q.revisado - x) < 0.01)?.regla ?? 0;
        return `Revisando el <b>${pct0(x)}</b> de las notas<br/>se encuentra el <b>${pct0(y)}</b> de las bajas<br/><span style="color:var(--ink-2)">Regla simple: ${pct0(100 * regla)}<br/>Al azar: ${pct0(x)}</span>`;
      },
    },
    xAxis: { type: "value", max: 100, name: "Notas revisadas, de mayor a menor riesgo", nameLocation: "middle", nameGap: 28, nameTextStyle: { color: "var(--ink-2)" }, axisLabel: { color: "var(--ink-2)", formatter: "{value}%" }, splitLine: { show: false } },
    yAxis: { type: "value", max: 100, axisLabel: { color: "var(--ink-2)", formatter: "{value}%" }, splitLine: { lineStyle: { color: "var(--grid)" } } },
    series: [
      {
        name: "Con el modelo",
        type: "line",
        symbol: "none",
        lineStyle: { width: 2.5, color: "var(--series-1)" },
        itemStyle: { color: "var(--series-1)" },
        data: puntos.map((p) => [100 * p.revisado, 100 * p.encontrado]),
        markPoint: {
          symbol: "circle",
          symbolSize: 11,
          itemStyle: { color: "var(--series-1)", borderColor: "var(--surface)", borderWidth: 2 },
          label: { show: false },
          data: [{ name: "20%", coord: [20, 100 * clave.encontrado] }],
        },
      },
      {
        name: "Regla simple",
        type: "line",
        symbol: "none",
        lineStyle: { width: 2, color: "var(--series-2)" },
        itemStyle: { color: "var(--series-2)" },
        data: puntos.map((p) => [100 * p.revisado, 100 * p.regla]),
      },
      {
        name: "Al azar",
        type: "line",
        silent: true,
        symbol: "none",
        lineStyle: { width: 1.5, type: "dashed", color: "var(--ink-3)" },
        itemStyle: { color: "var(--ink-3)" },
        data: [[0, 0], [100, 100]],
      },
    ],
  };
  return <Chart option={option} height={290} ariaLabel={`Revisando el 20% de las notas con más riesgo se encuentra el ${pct0(100 * clave.encontrado)} de las bajas`} />;
}

type Punto = { periodo: string; p: number; nota: string; rango: number; bajo: boolean };

/** Nota y riesgo estimado en dos gráficos alineados que comparten el eje de tiempo. */
export function CasoReal({ puntos, nombre }: { puntos: Punto[]; nombre: string }) {
  const x = puntos.map((p) => etiquetaPeriodo(p.periodo));
  const rangos = puntos.map((p) => p.rango);
  const eje = { type: "category" as const, data: x, axisTick: { show: false }, axisLine: { lineStyle: { color: "var(--axis)" } } };
  const option: EChartsOption = {
    axisPointer: { link: [{ xAxisIndex: "all" }] },
    grid: [{ left: 48, right: 12, top: 28, height: 100 }, { left: 48, right: 12, top: 172, height: 130 }],
    title: [
      { text: "Nota publicada", left: 0, top: 0, textStyle: { fontSize: 12, fontWeight: 600, color: "var(--ink)" } },
      { text: "Riesgo de baja estimado entonces", left: 0, top: 144, textStyle: { fontSize: 12, fontWeight: 600, color: "var(--ink)" } },
    ],
    tooltip: {
      ...tooltipBase,
      trigger: "axis",
      formatter: (q) => {
        const d = puntos[(q as unknown as { dataIndex: number }[])[0].dataIndex];
        return `<b>${etiquetaPeriodo(d.periodo)}</b><br/>Nota: ${d.nota}<br/>Riesgo estimado: ${pct0(100 * d.p)} (${nivelDe(d.p).toLowerCase()})<br/>${d.bajo ? "▼ La nota bajó en los 12 meses siguientes" : "No bajó en los 12 meses siguientes"}`;
      },
    },
    xAxis: [{ ...eje, gridIndex: 0, axisLabel: { show: false } }, { ...eje, gridIndex: 1, axisLabel: { color: "var(--ink-2)", hideOverlap: true } }],
    yAxis: [
      { type: "value", gridIndex: 0, min: Math.min(...rangos) - 0.5, max: Math.max(...rangos) + 0.5, interval: 0.5, axisLabel: { color: "var(--ink-2)", formatter: (v: number) => (Number.isInteger(v) ? notaDeRango(v) : "") }, splitLine: { show: false } },
      { type: "value", gridIndex: 1, max: 35, interval: 10, axisLabel: { color: "var(--ink-2)", formatter: (v: number) => (v > 30 ? "" : `${v}%`) }, splitLine: { lineStyle: { color: "var(--grid)" } } },
    ],
    series: [
      { type: "line", step: "middle", symbol: "none", lineStyle: { width: 2.5, color: "var(--ink)" }, data: rangos },
      {
        type: "bar",
        xAxisIndex: 1,
        yAxisIndex: 1,
        barMaxWidth: 26,
        data: puntos.map((p) => ({ value: 100 * p.p, itemStyle: { color: COLOR_NIVEL[nivelDe(p.p)], borderRadius: [4, 4, 0, 0] }, label: { show: p.bajo, position: "top", formatter: "▼", color: "var(--ink)" } })),
      },
    ],
  };
  return <Chart option={option} height={332} ariaLabel={`Nota y riesgo estimado de ${nombre} en el tiempo`} />;
}
