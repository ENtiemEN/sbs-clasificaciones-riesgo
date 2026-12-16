import type { Metadata } from "next";
import { prediccion as d } from "@/lib/data";
import { etiquetaPeriodo } from "@/lib/scale";
import { ComparaModelos, Importancia } from "@/components/PrediccionCharts";
import TablaVigente from "@/components/TablaVigente";
import { PageHeader, Section, Stat, td, th } from "@/components/ui";

export const metadata: Metadata = { title: "Predicción" };

const n = (v: number | null | undefined, dec = 3) =>
  v == null ? "—" : v.toLocaleString("es-PE", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const pct = (v: number | null | undefined) => (v == null ? "—" : `${(100 * v).toFixed(0)}%`);
const BASES = ["persistencia", "transicion"];
const ETIQUETA = ["Baja", "Se mantiene", "Sube"];

export default function PaginaPrediccion() {
  const c = d.cambio;
  const mejor = c.modelos[c.mejor];
  const base = c.modelos.persistencia;
  const ids = Object.keys(c.modelos);
  return (
    <div className="space-y-6">
      <PageHeader
        titulo="¿Qué notas podrían cambiar en 12 meses?"
        bajada="Modelos que estiman si una clasificadora bajará, mantendrá o subirá la nota de una entidad, a partir de su historial y de los indicadores financieros mensuales que publica la SBS. Bancos, financieras y cajas."
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat etiqueta="Mejor modelo" valor={d.nombres[c.mejor]} detalle={`Macro-F1 ${n(mejor.macro_f1)}; repetir la nota actual: ${n(base.macro_f1)}`} />
        <Stat etiqueta="Bajas que anticipa" valor={pct(mejor.recall_baja)} detalle={`De cada 100 avisos de baja, ${Math.round(100 * (mejor.precision_baja ?? 0))} se cumplen`} />
        <Stat etiqueta="Notas que bajan en 12 meses" valor={pct(c.frecuencias[0])} detalle={`${pct(c.frecuencias[1])} se mantiene y ${pct(c.frecuencias[2])} sube`} />
        <Stat etiqueta="Casos de prueba" valor={mejor.n.toLocaleString("es-PE")} detalle={`${etiquetaPeriodo(d.periodos_prueba[0])} a ${etiquetaPeriodo(d.periodos_prueba[1])}, nunca vistos al entrenar`} />
      </div>

      <Section
        titulo={`Probabilidades a 12 meses desde ${etiquetaPeriodo(d.vigente.origen)}`}
        nota={`Una fila por entidad y clasificadora. Se usa ${d.nombres[d.vigente.modelo]}: entre los modelos que empatan con el mejor, es el de probabilidades más fiables. Una probabilidad de baja del 20% equivale a una de cada cinco; lo más probable sigue siendo que la nota se mantenga. Ejercicio académico; no es una recomendación de inversión.`}
      >
        <TablaVigente filas={d.vigente.filas} />
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section titulo="Comparación de modelos" nota="Macro-F1: promedio del acierto en bajas, permanencias y subidas, con el mismo peso para cada una. La línea es el intervalo del 95%. En gris, las referencias sin aprendizaje automático.">
          <ComparaModelos filas={ids.map((m) => ({ nombre: d.nombres[m], f1: c.modelos[m].macro_f1, ic: c.modelos[m].ic_macro_f1, base: BASES.includes(m) }))} />
        </Section>
        <Section titulo={`¿En qué se fija ${d.nombres[c.mejor]}?`} nota="Cuánto empeora la detección de bajas (PR-AUC) al desordenar cada grupo de variables. Valores cercanos a cero o negativos: el grupo no aporta por sí solo.">
          <Importancia filas={d.importancia} />
        </Section>
      </div>

      <Section titulo="Resultados por modelo" nota="La exactitud se muestra solo como referencia: repetir siempre la nota actual logra una exactitud alta sin anticipar ningún cambio.">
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
                  <tr key={m} className={m === c.mejor ? "font-semibold" : ""}>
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
        <Section titulo={`Aciertos y errores: ${d.nombres[c.mejor]}`} nota="Cada fila es lo que ocurrió; cada columna, lo que predijo el modelo.">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr><th className={th}>Ocurrió</th>{ETIQUETA.map((e) => <th key={e} className={`${th} text-right`}>Predijo: {e.toLowerCase()}</th>)}</tr></thead>
              <tbody>
                {mejor.confusion.map((fila, i) => {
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
                {Object.entries(mejor.por_tipo).map(([t, r]) => (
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
  );
}
