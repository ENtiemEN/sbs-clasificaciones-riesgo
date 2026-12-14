import type { Metadata } from "next";
import { entities, periodos, ratings } from "@/lib/data";
import { consenso } from "@/lib/consenso";
import Compare, { type EntCompare } from "@/components/Compare";
import { PageHeader, Section } from "@/components/ui";

export const metadata: Metadata = { title: "Comparar entidades" };

export default function Comparar() {
  const datos: EntCompare[] = entities.map((e) => {
    const regs = ratings.filter((r) => r.e === e.id);
    const porEcr: EntCompare["porEcr"] = {};
    for (const c of new Set(regs.map((r) => r.c))) {
      porEcr[c] = periodos.map((p) => regs.find((r) => r.c === c && r.p === p)?.n ?? null);
    }
    return {
      id: e.id,
      nombre: e.nombre,
      tipo: e.tipo,
      consenso: consenso(regs, periodos).map((v) => (v == null ? null : +v.toFixed(2))),
      porEcr,
    };
  });
  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Comparar entidades"
        bajada="Hasta cuatro entidades en la misma escala. Por defecto se compara la nota de consenso (promedio de las clasificadoras que la evalúan en cada semestre); también puedes aislar una clasificadora. El enlace de esta página conserva la selección."
      />
      <Section titulo="Evolución comparada">
        <Compare entidades={datos} periodos={periodos} />
      </Section>
    </div>
  );
}
