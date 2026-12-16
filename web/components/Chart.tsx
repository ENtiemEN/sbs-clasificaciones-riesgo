"use client";

import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import ReactECharts from "echarts-for-react";
import type { EChartsOption } from "echarts";

// ECharts pinta en canvas y no entiende var(--x): se resuelven los tokens del tema
// actual y se vuelve a pintar cuando cambia el tema.
function useThemeTick() {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const obs = new MutationObserver(() => setTick((t) => t + 1));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => obs.disconnect();
  }, []);
  return tick;
}

const sinCambios = () => () => {};

const VAR_RE = /var\((--[\w-]+)\)/g;

function resolve<T>(value: T, css: CSSStyleDeclaration): T {
  if (typeof value === "string") {
    return value.replace(VAR_RE, (_, name) => css.getPropertyValue(name).trim() || "#888") as T;
  }
  if (Array.isArray(value)) return value.map((v) => resolve(v, css)) as T;
  if (value && typeof value === "object" && Object.getPrototypeOf(value) === Object.prototype) {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, resolve(v, css)])) as T;
  }
  return value;
}

export const baseText = { color: "var(--ink-2)", fontFamily: "system-ui, -apple-system, Segoe UI, sans-serif" };

export const tooltipBase = {
  backgroundColor: "var(--surface)",
  borderColor: "var(--line)",
  borderWidth: 1,
  textStyle: { color: "var(--ink)", fontSize: 12 },
  extraCssText: "box-shadow:0 4px 16px rgba(0,0,0,.12);border-radius:8px;",
};

export default function Chart({
  option,
  height = 320,
  ariaLabel,
  onClick,
}: {
  option: EChartsOption;
  height?: number;
  ariaLabel: string;
  onClick?: (params: { data?: unknown; name?: string; seriesName?: string; value?: unknown }) => void;
}) {
  const tick = useThemeTick();
  const mounted = useSyncExternalStore(sinCambios, () => true, () => false);
  const resolved = useMemo(() => {
    if (!mounted) return null;
    const css = getComputedStyle(document.documentElement);
    return resolve({ textStyle: baseText, animationDuration: 400, ...option }, css) as EChartsOption;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [option, tick, mounted]);

  return (
    <div role="img" aria-label={ariaLabel} style={{ height }}>
      {resolved && (
        <ReactECharts
          option={resolved}
          notMerge
          style={{ height: "100%", width: "100%" }}
          opts={{ renderer: "svg" }}
          onEvents={onClick ? { click: onClick } : undefined}
        />
      )}
    </div>
  );
}
