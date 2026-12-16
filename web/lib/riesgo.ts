import type { NivelRiesgo } from "./types";

// Mismos cortes que NIVELES en modelos/evaluar.py.
export const nivelDe = (p: number): NivelRiesgo => (p >= 0.15 ? "Alto" : p >= 0.05 ? "Medio" : "Bajo");
export const COLOR_NIVEL: Record<NivelRiesgo, string> = { Alto: "var(--down)", Medio: "var(--series-4)", Bajo: "var(--ink-3)" };
export const RANGO_NIVEL: Record<NivelRiesgo, string> = { Alto: "15% o más", Medio: "5% a 15%", Bajo: "menos de 5%" };
