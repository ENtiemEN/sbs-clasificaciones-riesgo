import type { Rating } from "./types";

/** Promedio de las notas ordinales de todas las clasificadoras por periodo (nota de consenso). */
export function consenso(regs: Rating[], periodos: string[]): (number | null)[] {
  return periodos.map((p) => {
    const v = regs.filter((r) => r.p === p && r.r != null).map((r) => r.r as number);
    return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
  });
}
