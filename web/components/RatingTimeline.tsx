"use client";

import type { EChartsOption } from "echarts";
import Chart, { tooltipBase } from "./Chart";
import { etiquetaPeriodo, notaDeRango } from "@/lib/scale";
import type { Punto, Serie } from "@/lib/series";
export type { Punto, Serie };


/** Serie de tiempo de notas en una escala ordinal real (A+ arriba, E- abajo). */
export default function RatingTimeline({
  series,
  periodos,
  height = 380,
  ariaLabel,
}: {
  series: Serie[];
  periodos: string[];
  height?: number;
  ariaLabel: string;
}) {
  const valores = series.flatMap((s) => s.puntos.map((p) => p.r).filter((r): r is number => r != null));
  const min = Math.max(0, Math.floor(Math.min(...valores)) - 1); // 0 y 16: margen sin etiqueta
  const max = Math.min(16, Math.ceil(Math.max(...valores)) + 1);
  const etiquetasFinales = series.length <= 4;
  const movibles = series.filter((s) => s.id !== "sector").map((s) => s.id);
  const desplazamiento = (id: string) => {
    const k = movibles.indexOf(id);
    return k < 0 || movibles.length < 2 ? 0 : (k - (movibles.length - 1) / 2) * 0.09;
  };
  const especiales = series.flatMap((s) =>
    s.puntos.filter((p) => p.r == null).map((p) => ({ ...p, serie: s })),
  );

  const option: EChartsOption = {
    grid: { left: 44, right: etiquetasFinales ? 128 : 20, top: 24, bottom: 40 },
    legend: series.length > 1 && !etiquetasFinales ? { data: series.map((s) => s.nombre), bottom: 0, icon: "roundRect", itemWidth: 14, itemHeight: 4, textStyle: { color: "var(--ink-2)" } } : undefined,
    tooltip: {
      ...tooltipBase,
      trigger: "axis",
      axisPointer: { type: "line", lineStyle: { color: "var(--axis)" } },
      formatter: (params) => {
        const arr = Array.isArray(params) ? params : [params];
        const periodo = periodos[(arr[0] as { dataIndex: number }).dataIndex];
        const filas = series
          .map((s) => {
            const pt = s.puntos.find((x) => x.p === periodo);
            if (!pt) return "";
            const flecha = pt.s && pt.s > 0 ? ` <span style="color:var(--up)">▲ +${pt.s}</span>` : pt.s && pt.s < 0 ? ` <span style="color:var(--down)">▼ ${pt.s}</span>` : "";
            return `<div style="display:flex;gap:8px;align-items:center;justify-content:space-between"><span><span style="display:inline-block;width:10px;height:3px;border-radius:2px;background:${s.color};vertical-align:middle;margin-right:6px"></span>${s.nombre}</span><b>${pt.n}${flecha}</b></div>`;
          })
          .filter(Boolean)
          .join("");
        return `<div style="min-width:200px"><div style="color:var(--ink-2);margin-bottom:4px">${etiquetaPeriodo(periodo)}</div>${filas || "Sin notas"}</div>`;
      },
    },
    xAxis: {
      type: "category",
      data: periodos.map(etiquetaPeriodo),
      boundaryGap: false,
      axisLine: { lineStyle: { color: "var(--axis)" } },
      axisTick: { show: false },
      axisLabel: { color: "var(--ink-2)", hideOverlap: true },
    },
    yAxis: {
      type: "value",
      min,
      max,
      interval: 1,
      axisLabel: { color: "var(--ink-2)", formatter: (v: number) => notaDeRango(v) },
      splitLine: { lineStyle: { color: "var(--grid)" } },
    },
    series: [
      ...series.map((s) => ({
        // Separación visual mínima entre series para que las notas idénticas no se tapen.
        // Solo afecta al dibujo: eje y tooltip muestran la nota real.
        type: "line" as const,
        name: s.nombre,
        step: "end" as const,
        connectNulls: false,
        data: periodos.map((p) => {
          const pt = s.puntos.find((x) => x.p === p);
          return pt?.r == null ? null : pt.r + desplazamiento(s.id);
        }),
        symbol: "circle",
        symbolSize: 8,
        showSymbol: true,
        lineStyle: { width: 2, color: s.color, type: s.dashed ? ("dashed" as const) : ("solid" as const) },
        itemStyle: { color: s.color, borderColor: "var(--surface)", borderWidth: 2 },
        emphasis: { focus: "series" as const },
        labelLayout: { moveOverlap: "shiftY" as const },
        // Una serie de un solo punto no tiene "final": se etiqueta el propio punto.
        label: etiquetasFinales && s.puntos.length === 1
          ? { show: true, position: "right" as const, formatter: () => s.nombre, color: "var(--ink)", fontSize: 12 }
          : undefined,
        endLabel: etiquetasFinales && s.puntos.length > 1
          ? { show: true, color: "var(--ink)", formatter: () => s.nombre, distance: 8, fontSize: 12 }
          : undefined,
      })),
      ...(especiales.length
        ? [
            {
              type: "scatter" as const,
              name: "Especial",
              symbol: "diamond",
              symbolSize: 12,
              data: especiales.map((e) => ({
                value: [periodos.indexOf(e.p), min],
                itemStyle: { color: e.serie.color, borderColor: "var(--ink)", borderWidth: 1 },
                label: { show: true, formatter: e.n, position: "top" as const, color: "var(--ink)", fontSize: 11 },
              })),
              tooltip: { show: false },
            },
          ]
        : []),
    ],
  };
  return <Chart option={option} height={height} ariaLabel={ariaLabel} />;
}

