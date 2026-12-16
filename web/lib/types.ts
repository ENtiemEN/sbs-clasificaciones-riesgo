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

export type Metricas = {
  n: number;
  macro_f1: number;
  balanced_acc: number;
  accuracy: number;
  brier?: number | null;
  roc_auc_baja?: number | null;
  pr_auc_baja?: number | null;
  recall_baja?: number | null;
  precision_baja?: number | null;
};
export type ResultadoModelo = Metricas & {
  ic_macro_f1: [number, number];
  dif_vs_base: { media: number; ic: [number, number] };
  confusion: number[][];
  por_tipo: Record<string, Metricas & { confusion: number[][] }>;
};
export type Objetivo = { clases: string[]; modelos: Record<string, ResultadoModelo>; mejor: string; frecuencias: number[] };
export type Vigente = {
  entidad_id: string;
  entidad: string;
  ecr: string;
  tipo: string;
  nota: string;
  p_baja: number;
  p_mantiene: number;
  p_sube: number;
  senal: "baja" | "mantiene" | "sube";
};
export type NivelRiesgo = "Bajo" | "Medio" | "Alto";
export type Prediccion = {
  periodos_prueba: [string, string];
  panel: { filas: number; con_objetivo: number; entidades: number; variables: number };
  nombres: Record<string, string>;
  cambio: Objetivo;
  letra: Objetivo;
  ablacion: Record<string, Metricas>;
  importancia: { familia: string; pr_auc: number }[];
  vigente: { origen: string; modelo: string; filas: Vigente[] };
  resumen: {
    niveles: { nivel: NivelRiesgo; n: number; bajas: number; tasa: number }[];
    revision: { revisado: number; encontrado: number; regla: number }[];
    ejemplos: { entidad_id: string; entidad: string; ecr: string; clase: "acierto" | "fallo"; puntos: { periodo: string; p: number; nota: string; rango: number; bajo: boolean }[] }[];
    tipos: { tipo: string; n: number; bajas: number; en_alerta: number }[];
    vigente: Record<NivelRiesgo, number>;
  };
};
