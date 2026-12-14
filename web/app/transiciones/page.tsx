import type { Metadata } from "next";
import { transitions } from "@/lib/data";
import TransitionMatrix from "@/components/TransitionMatrix";
import { PageHeader, Section } from "@/components/ui";

export const metadata: Metadata = { title: "Matriz de transición" };

export default function Transiciones() {
  const anios = [...new Set(transitions.map((t) => t.p.slice(0, 4)))].sort();
  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Matriz de transición de notas"
        bajada="Probabilidad empírica de que una nota pase de una letra a otra entre un informe semestral y el siguiente, para la misma entidad y clasificadora. Es la herramienta estándar de riesgo de crédito para medir la estabilidad de las calificaciones (migración de ratings)."
      />
      <Section
        titulo="Migración semestral por letra"
        nota="Cada fila suma 100%. La diagonal es la probabilidad de mantener la letra; “Sale / retiro” incluye entidades que dejan de figurar en la publicación (fusión, salida del mercado o fin del contrato con la clasificadora) y notas especiales como RET."
      >
        <TransitionMatrix datos={transitions} anios={anios} />
      </Section>
    </div>
  );
}
