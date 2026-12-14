// Escala y codificación visual compartida (sin datos: segura en cliente y servidor).

export const ESCALA = ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "E+", "E", "E-"];
export const RANGO: Record<string, number> = Object.fromEntries(ESCALA.map((n, i) => [n, ESCALA.length - i]));
export const notaDeRango = (r: number) => ESCALA[ESCALA.length - r] ?? "";

export const LETRAS = ["A", "B", "C", "D", "E"] as const;
export const GRUPOS: Record<string, string> = {
  A: "Muy alta fortaleza",
  B: "Buena fortaleza",
  C: "Fortaleza aceptable",
  D: "Fortaleza débil",
  E: "Muy débil",
};

// Orden fijo de clasificadoras → slot categórico (la identidad no cambia al filtrar).
export const ECR_ORDEN = ["apoyo", "moodys", "pcr", "class", "jcr", "microrate"] as const;
export const ECR_NOMBRE: Record<string, string> = {
  apoyo: "Apoyo & Asociados",
  moodys: "Moody's Local",
  pcr: "PCR",
  class: "Class & Asociados",
  jcr: "JCR Latino América",
  microrate: "MicroRate",
};
export const ecrSlot = (c: string) => {
  const i = ECR_ORDEN.indexOf(c as (typeof ECR_ORDEN)[number]);
  return `var(--series-${i < 0 ? 8 : i + 1})`;
};

// Rampa ordinal (azul, validada): A = más oscuro … E = más claro.
export const LETRA_VAR: Record<string, string> = {
  A: "var(--ord-5)",
  B: "var(--ord-4)",
  C: "var(--ord-3)",
  D: "var(--ord-2)",
  E: "var(--ord-1)",
};

export const etiquetaPeriodo = (p: string) => `${p.endsWith("01") ? "Mar" : "Sep"} ${p.slice(0, 4)}`;
export const etiquetaCorta = (p: string) => `${p.endsWith("01") ? "M" : "S"}${p.slice(2, 4)}`;

export const SECTORES_PRINCIPALES = [
  "Banco",
  "Seguros",
  "Caja Municipal de Ahorro y Crédito",
  "Caja Rural de Ahorro y Crédito",
  "Financiera",
];
export const SECTOR_CORTO: Record<string, string> = {
  Banco: "Bancos",
  Seguros: "Seguros",
  "Caja Municipal de Ahorro y Crédito": "Cajas municipales",
  "Caja Rural de Ahorro y Crédito": "Cajas rurales",
  Financiera: "Financieras",
  "Empresa de Créditos": "Empresas de créditos",
  Fondo: "Fondos",
  "Afianzadora y de Garantías": "Afianzadoras",
  "Cooperativa de Ahorro y Crédito - Nivel 2 A": "Cooperativas N2A",
  "Cooperativa de Ahorro y Crédito - Nivel 2 B": "Cooperativas N2B",
  "Cooperativa de Ahorro y Crédito - Nivel 3": "Cooperativas N3",
};
export const sectorCorto = (t: string) => SECTOR_CORTO[t] ?? t;
