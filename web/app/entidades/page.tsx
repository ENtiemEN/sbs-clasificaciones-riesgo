import type { Metadata } from "next";
import { entities, meta, periodos, ratings } from "@/lib/data";
import { consenso } from "@/lib/consenso";
import { etiquetaPeriodo } from "@/lib/scale";
import EntityTable, { type FilaEntidad } from "@/components/EntityTable";
import { PageHeader, Section } from "@/components/ui";

export const metadata: Metadata = { title: "Entidades" };

export default function Entidades() {
  const porEntidad = new Map<string, typeof ratings>();
  for (const r of ratings) porEntidad.set(r.e, [...(porEntidad.get(r.e) ?? []), r]);

  const filas: FilaEntidad[] = entities.map((e) => {
    const serie = consenso(porEntidad.get(e.id) ?? [], periodos);
    const idx = periodos.indexOf(e.hasta);
    const actual = serie[idx];
    const antes = idx >= 4 ? serie[idx - 4] : null;
    return {
      id: e.id, nombre: e.nombre, tipo: e.tipo, vigente: e.vigente, desde: e.desde, hasta: e.hasta,
      ultimas: e.ultimas,
      promedio: actual,
      tendencia: actual != null && antes != null ? actual - antes : null,
      serie: serie.map((v) => (v == null ? null : +v.toFixed(2))),
    };
  });

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Entidades clasificadas"
        bajada={<>Nota vigente de cada clasificadora y trayectoria de la nota de consenso (promedio de todas las clasificadoras) desde {etiquetaPeriodo(periodos[0])}. La tendencia compara el último periodo con el de dos años antes.</>}
      />
      <Section titulo="Directorio">
        <EntityTable filas={filas} tipos={meta.tipos} />
      </Section>
    </div>
  );
}
