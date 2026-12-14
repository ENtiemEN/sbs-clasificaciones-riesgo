import type { ReactNode } from "react";
import { ecrSlot, LETRA_VAR } from "@/lib/scale";
import BackLink from "./BackLink";

export function PageHeader({ titulo, bajada, children }: { titulo: string; bajada?: ReactNode; children?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        <BackLink />
        <h1 className="text-2xl font-semibold tracking-tight sm:text-[28px]">{titulo}</h1>
        {bajada && <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{bajada}</p>}
      </div>
      {children}
    </div>
  );
}

export function Section({ titulo, nota, children, className = "" }: { titulo: string; nota?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card min-w-0 p-5 ${className}`}>
      <div className="mb-4">
        <h2 className="text-[15px] font-semibold">{titulo}</h2>
        {nota && <p className="mt-1 text-[13px] leading-relaxed text-ink-2">{nota}</p>}
      </div>
      {children}
    </section>
  );
}

export function Stat({ etiqueta, valor, detalle }: { etiqueta: string; valor: ReactNode; detalle?: ReactNode }) {
  return (
    <div className="card px-5 py-4">
      <div className="text-[13px] text-ink-2">{etiqueta}</div>
      <div className="mt-1 text-[28px] font-semibold leading-none tracking-tight">{valor}</div>
      {detalle && <div className="mt-2 text-xs text-ink-2">{detalle}</div>}
    </div>
  );
}

/** Nota con chip de color ordinal por letra; la letra siempre va escrita. */
export function Nota({ nota }: { nota: string }) {
  const letra = nota[0];
  const color = LETRA_VAR[letra];
  return (
    <span className="inline-flex items-center gap-1.5 font-semibold num">
      <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: color ?? "transparent", border: color ? undefined : "1px dashed var(--ink-3)" }} />
      {nota}
    </span>
  );
}

export function Cambio({ s }: { s: number | null | undefined }) {
  if (!s) return <span className="text-ink-3">—</span>;
  return s > 0 ? (
    <span className="font-medium text-up num">▲ +{s} {Math.abs(s) === 1 ? "escalón" : "escalones"}</span>
  ) : (
    <span className="font-medium text-down num">▼ {s} {Math.abs(s) === 1 ? "escalón" : "escalones"}</span>
  );
}

export function EcrTag({ c, nombre }: { c: string; nombre: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span aria-hidden className="inline-block h-[3px] w-3 rounded-full" style={{ background: ecrSlot(c) }} />
      {nombre}
    </span>
  );
}

export const th = "px-3 py-2 text-left text-xs font-medium text-ink-2";
export const td = "px-3 py-2 border-t border-line";
