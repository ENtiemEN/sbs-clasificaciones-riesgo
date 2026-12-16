// Datos generados por `python -m collector construir`. Se leen en el build (server components).
import ratingsJson from "@/public/data/ratings.json";
import entitiesJson from "@/public/data/entities.json";
import metaJson from "@/public/data/meta.json";
import movementsJson from "@/public/data/movements.json";
import transitionsJson from "@/public/data/transitions.json";
import sectorsJson from "@/public/data/sectors.json";
import divergenceJson from "@/public/data/divergence.json";
import prediccionJson from "@/public/data/prediccion.json";
import type { Divergence, Entity, Meta, Movement, Prediccion, Rating, SectorRow, Transition } from "./types";

export const ratings = ratingsJson as unknown as Rating[];
export const entities = entitiesJson as unknown as Entity[];
export const meta = metaJson as unknown as Meta;
export const movements = movementsJson as unknown as Movement[];
export const transitions = transitionsJson as unknown as Transition[];
export const sectors = sectorsJson as unknown as SectorRow[];
export const divergence = divergenceJson as unknown as Divergence;
export const prediccion = prediccionJson as unknown as Prediccion;

export const entityById = new Map(entities.map((e) => [e.id, e]));
export const periodos = meta.periodos.map((p) => p.codigo);
export const ultimoPeriodo = periodos[periodos.length - 1];

export function ratingsOf(id: string) {
  return ratings.filter((r) => r.e === id);
}
