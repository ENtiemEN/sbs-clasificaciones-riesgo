import type { Metadata } from "next";
import { prediccion as d } from "@/lib/data";
import { COLOR_NIVEL, RANGO_NIVEL } from "@/lib/riesgo";
import { etiquetaPeriodo } from "@/lib/scale";
import CasosReales from "@/components/CasosReales";
import { ComparaModelos, CurvaRevision, Importancia } from "@/components/PrediccionCharts";
import Vigilar from "@/components/Vigilar";
import { PageHeader, Section, td, th } from "@/components/ui";

export const metadata: Metadata = { title: "Predicción" };

const n = (v: number | null | undefined, dec = 3) =>
  v == null ? "—" : v.toLocaleString("es-PE", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const pct = (v: number | null | undefined) => (v == null ? "—" : `${(100 * v).toFixed(0)}%`);
const BASES = ["persistencia", "transicion"];
const ETIQUETA = ["Baja", "Se mantiene", "Sube"];
const FAMILIA: Record<string, string> = {
  Rentabilidad: "Rentabilidad (¿gana dinero?)",
  "Calidad de cartera": "Cartera (¿le pagan?)",
  "Nota actual": "Nota actual",
  "Historial de la nota": "Historial de la nota",
  Eficiencia: "Eficiencia (gastos)",
  "Otras clasificadoras": "Otras clasificadoras",
  "Identidad de la clasificadora": "Quién clasifica",
  "Tipo de entidad": "Tipo de entidad",
  Liquidez: "Liquidez",
  Solvencia: "Solvencia (capital)",
};

export default function PaginaPrediccion() {
  const c = d.cambio;
  const v = d.vigente;
  const r = d.resumen;
  const uso = c.modelos[v.modelo];
  const ids = Object.keys(c.modelos);
  const niveles = [...r.niveles].reverse();
  const tope = Math.max(...niveles.map((x) => x.tasa));
  const encontrado = r.revision.find((x) => Math.round(100 * x.revisado) === 20)!.encontrado;
  return (
    <div className="space-y-6">
      <PageHeader
        titulo={`${r.vigente.Alto} de ${v.filas.length} notas tienen riesgo alto de bajar en 12 meses`}
        bajada={`Estimación desde ${etiquetaPeriodo(v.origen)} para bancos, financieras y cajas, según el historial de cada nota y los indicadores financieros que publica la SBS. Incluso con riesgo alto, lo más probable es que la nota se mantenga.`}
      />

      <div className="grid gap-4 sm:grid-cols-3">
        {niveles.map((x) => (
          <div key={x.nivel} className="card px-5 py-4">
            <div className="flex items-center gap-2 text-[13px] text-ink-2">
              <span aria-hidden className="h-2.5 w-2.5 rounded-sm" style={{ background: COLOR_NIVEL[x.nivel] }} />
              Riesgo {x.nivel.toLowerCase()} ({RANGO_NIVEL[x.nivel]})
            </div>
            <div className="mt-1 text-[28px] font-semibold leading-none tracking-tight">{r.vigente[x.nivel]} notas</div>
          </div>
        ))}
      </div>

      <Section titulo="¿A quién vigilar?" nota="Probabilidad de que la nota cambie en 12 meses. Una fila por entidad y clasificadora; pulsa una para ver su historia. Ejercicio académico, no es una recomendación de inversión.">
        <Vigilar filas={v.filas} />
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section titulo="¿Se puede confiar en los niveles?" nota={`Se probó con ${uso.n.toLocaleString("es-PE")} casos de ${etiquetaPeriodo(d.periodos_prueba[0])} a ${etiquetaPeriodo(d.periodos_prueba[1])} que el modelo no había visto. Esto es lo que pasó de verdad.`}>
          <div className="space-y-5 pt-2">
            {niveles.map((x) => (
              <div key={x.nivel}>
                <div className="mb-1 text-sm">De las notas con <b>riesgo {x.nivel.toLowerCase()}</b> bajó el</div>
                <div className="flex items-center gap-3">
                  <span className="h-7 rounded-r" style={{ width: `${(52 * x.tasa) / tope}%`, background: COLOR_NIVEL[x.nivel] }} />
                  <span className="text-xl font-semibold num">{n(100 * x.tasa, 1)}%</span>
                  <span className="whitespace-nowrap text-xs text-ink-2">{x.bajas} de {x.n}</span>
                </div>
              </div>
            ))}
          </div>
        </Section>
        <Section titulo={`Revisando 1 de cada 5 notas se encuentra el ${pct(encontrado)} de las bajas`} nota="Si se revisan primero las notas que el modelo marca con más riesgo, se encuentran muchas más bajas que eligiendo al azar.">
          <CurvaRevision puntos={r.revision} />
        </Section>
      </div>

      <Section titulo="¿Cómo le fue en un caso real?">
        <CasosReales casos={r.ejemplos} />
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section titulo="¿En qué se fija el modelo?" nota="Cuánto empeora la detección de bajas si se desordena cada tipo de información. Cerca de cero: casi no la necesita.">
          <Importancia filas={d.importancia.map((x) => ({ ...x, familia: FAMILIA[x.familia] ?? x.familia }))} />
        </Section>
        <Section titulo="¿Dónde avisa mejor?" nota="Bajas ocurridas que el modelo había marcado con riesgo medio o alto, por tipo de entidad.">
          <div className="space-y-5 pt-2">
            {r.tipos.map((t) => (
              <div key={t.tipo}>
                <div className="mb-1 flex justify-between text-sm"><span>{t.tipo}</span><span className="num"><b>{t.en_alerta}</b> de {t.bajas} bajas avisadas</span></div>
                <div className="h-3 overflow-hidden rounded bg-surface-2"><div className="h-full rounded" style={{ width: `${(100 * t.en_alerta) / t.bajas}%`, background: "var(--series-1)" }} /></div>
              </div>
            ))}
          </div>
          <p className="mt-5 text-[13px] leading-relaxed text-ink-2">
            En bancos se escapa la mitad: casi nunca bajan y hay pocos casos de los que aprender. Para lograr esta cobertura, el modelo marca cerca de la mitad de todas las notas.
          </p>
        </Section>
      </div>

      <details className="group">
        <summary className="card cursor-pointer px-5 py-4 text-[15px] font-semibold">
          Detalle técnico: comparación de los cinco modelos y métricas
        </summary>
        <div className="mt-6 space-y-6">
          <p className="max-w-3xl text-sm leading-relaxed text-ink-2">
            Todos los modelos superan a suponer que nada cambia. {d.nombres[c.mejor]} tiene el macro-F1 más alto, pero su ventaja sobre otros tres cae dentro del margen de error. Entre los empatados se usa {d.nombres[v.modelo]}, porque sus probabilidades son las que mejor coinciden con lo que ocurre.
          </p>
        <Section titulo="Comparación de modelos" nota="Macro-F1: promedio del acierto en bajas, permanencias y subidas, con el mismo peso para cada una. La línea es el intervalo del 95%. En gris, las referencias sin aprendizaje automático.">
          <ComparaModelos filas={ids.map((m) => ({ nombre: d.nombres[m], f1: c.modelos[m].macro_f1, ic: c.modelos[m].ic_macro_f1, base: BASES.includes(m) }))} />
        </Section>
      <Section titulo="Resultados por modelo" nota="Macro-F1: promedio del acierto en las tres clases. ROC-AUC: qué tan bien ordena el riesgo (0.5 es azar; 1, perfecto). PR-AUC: calidad de los avisos de baja (el azar daría 0.07). La exactitud se muestra solo como referencia: repetir siempre la nota actual logra una exactitud alta sin anticipar ningún cambio.">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Modelo</th>
                {["Macro-F1", "Exactitud balanceada", "ROC-AUC baja", "PR-AUC baja", "Bajas detectadas", "Avisos de baja correctos", "Exactitud"].map((x) => <th key={x} className={`${th} text-right`}>{x}</th>)}
              </tr>
            </thead>
            <tbody>
              {ids.map((m) => {
                const r = c.modelos[m];
                return (
                  <tr key={m} className={m === v.modelo ? "font-semibold" : ""}>
                    <td className={td}>{d.nombres[m]}</td>
                    {[n(r.macro_f1), n(r.balanced_acc), n(r.roc_auc_baja), n(r.pr_auc_baja), pct(r.recall_baja), pct(r.precision_baja), pct(r.accuracy)].map((x, j) => <td key={j} className={`${td} text-right num`}>{x}</td>)}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section titulo={`Aciertos y errores: ${d.nombres[v.modelo]}`} nota="Cada fila es lo que ocurrió; cada columna, lo que predijo el modelo.">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr><th className={th}>Ocurrió</th>{ETIQUETA.map((e) => <th key={e} className={`${th} text-right`}>Predijo: {e.toLowerCase()}</th>)}</tr></thead>
              <tbody>
                {uso.confusion.map((fila, i) => {
                  const total = fila.reduce((a, b) => a + b, 0);
                  return (
                    <tr key={i}>
                      <td className={td}>{ETIQUETA[i]}</td>
                      {fila.map((v, j) => <td key={j} className={`${td} text-right num ${i === j ? "font-semibold" : "text-ink-2"}`}>{v.toLocaleString("es-PE")} <span className="text-xs text-ink-3">({pct(v / total)})</span></td>)}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Section>
        <Section titulo="Por tipo de entidad" nota="Con pocos cambios por tipo, estas cifras son orientativas.">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr><th className={th}>Tipo</th>{["Casos", "Bajas", "Macro-F1", "ROC-AUC baja", "Bajas detectadas"].map((x) => <th key={x} className={`${th} text-right`}>{x}</th>)}</tr></thead>
              <tbody>
                {Object.entries(uso.por_tipo).map(([t, r]) => (
                  <tr key={t}>
                    <td className={td}>{t}</td>
                    {[r.n.toLocaleString("es-PE"), r.confusion[0].reduce((a, b) => a + b, 0), n(r.macro_f1), n(r.roc_auc_baja), pct(r.recall_baja)].map((x, j) => <td key={j} className={`${td} text-right num`}>{x}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      </div>
        </div>
      </details>
    </div>
  );
}
