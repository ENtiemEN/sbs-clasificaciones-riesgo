export type Rating = {
  e: string; // entidad id
  c: string; // clasificadora id
  p: string; // periodo AAAA01/AAAA02
  n: string; // nota canónica
  o: string; // nota original
  r: number | null; // rango 1..15 (A+ = 15)
  m: "inicio" | "igual" | "mejora" | "baja" | "especial";
  s: number | null; // escalones vs registro previo
  f: "sube" | "baja" | null; // flecha publicada por la SBS
  u: string | null; // URL del informe
  t: string; // tipo de entidad en ese periodo
};

export type Entity = {
  id: string;
  nombre: string;
  tipo: string;
  nombres: string[];
  desde: string;
  hasta: string;
  vigente: boolean;
  ultimas: Record<string, string>;
  mejor: number | null;
};

export type Movement = { p: string; e: string; c: string; de: string; a: string; s: number };
export type Transition = { p: string; t: string; d: string; h: string; n: number };
export type SectorRow = {
  periodo: string;
  tipo_actual: string;
  entidades: number;
  notas: number;
  mediana: number;
  media: number;
} & Partial<Record<"A" | "B" | "C" | "D" | "E", number>>;

export type Divergence = {
  brechas: { p: string; e: string; n: number; b: number }[];
  sesgo: { c: string; obs: number; media: number; alta: number; baja: number }[];
};

export type Meta = {
  generado: string;
  fuente: string;
  aviso: string;
  periodos: { codigo: string; etiqueta: string; corte: string }[];
  clasificadoras: { id: string; nombre: string; nombres_sbs: string[] }[];
  tipos: string[];
  escala: { nota: string; rango: number; grupo: string }[];
  especiales: Record<string, string>;
  cobertura: ({ periodo: string; entidades: number; notas: number; con_informe: number } & Record<string, number | string>)[];
  validacion: { comparables: number; coincidencias: number; tasa: number | null; cambios_publicados: number; cambios_detectados: number; cambios_coinciden: number };
  totales: { registros: number; entidades: number; periodos: number; clasificadoras: number };
  fuentes: Record<string, string>;
};
