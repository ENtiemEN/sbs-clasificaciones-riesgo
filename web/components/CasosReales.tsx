"use client";

import { useState } from "react";
import { ECR_NOMBRE } from "@/lib/scale";
import type { Prediccion } from "@/lib/types";
import { CasoReal } from "./PrediccionCharts";

const TEXTO = {
  acierto: "Una baja lenta que el modelo siguió: el riesgo estimado pasó a nivel alto y la nota continuó cayendo.",
  fallo: "También falla: en marzo de 2017 daba riesgo bajo y la nota cayó. Reaccionó un año después, cuando el deterioro ya era visible.",
};

export default function CasosReales({ casos }: { casos: Prediccion["resumen"]["ejemplos"] }) {
  const [i, setI] = useState(0);
  const c = casos[i];
  return (
    <>
      <div className="mb-3 inline-flex flex-wrap rounded-lg border border-line p-0.5" role="group" aria-label="Caso">
        {casos.map((x, j) => (
          <button key={x.entidad_id} aria-pressed={i === j} onClick={() => setI(j)} className={`rounded-md px-3 py-1.5 text-sm ${i === j ? "bg-surface-2 font-medium" : "text-ink-2 hover:text-ink"}`}>
            {x.clase === "acierto" ? "Un acierto" : "Un fallo"}: {x.entidad}
          </button>
        ))}
      </div>
      <p className="mb-4 max-w-3xl text-sm text-ink-2">{TEXTO[c.clase]} Nota de {ECR_NOMBRE[c.ecr]}. El símbolo ▼ marca cuándo la nota bajó en los 12 meses siguientes.</p>
      <CasoReal key={c.entidad_id} puntos={c.puntos} nombre={c.entidad} />
    </>
  );
}
