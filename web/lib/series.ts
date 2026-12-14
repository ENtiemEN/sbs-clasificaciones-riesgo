import { ECR_NOMBRE, ECR_ORDEN, ecrSlot } from "./scale";

export type Punto = { c: string; p: string; n: string; r: number | null; s: number | null };
export type Serie = { id: string; nombre: string; color: string; puntos: Punto[]; dashed?: boolean };

export function seriesPorClasificadora(puntos: Punto[]): Serie[] {
  return ECR_ORDEN.filter((c) => puntos.some((p) => p.c === c)).map((c) => ({
    id: c,
    nombre: ECR_NOMBRE[c],
    color: ecrSlot(c),
    puntos: puntos.filter((p) => p.c === c),
  }));
}
