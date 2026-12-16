import type { Metadata } from "next";
import { meta } from "@/lib/data";
import { ECR_NOMBRE, ECR_ORDEN, etiquetaPeriodo } from "@/lib/scale";
import { Nota, PageHeader, Section, td, th } from "@/components/ui";

export const metadata: Metadata = { title: "Datos y metodología" };

const PASOS = [
  ["1. Descarga", "Un programa en Python (Playwright) abre la consulta pública de la SBS en un navegador visible, recorre los 30 periodos del selector sin filtrar por tipo de entidad y guarda la tabla completa de cada semestre, con los enlaces a los informes PDF."],
  ["2. Lectura y validación", "Cada tabla se lee celda por celda: tipo de entidad, entidad, clasificadora y nota. Se valida la estructura (número de columnas, encabezados, sin duplicados) y que cada enlace corresponda al periodo consultado. Si algo no cuadra, el proceso se detiene en vez de adivinar."],
  ["3. Normalización", "Las notas se convierten a una escala ordinal de 15 escalones (A+ = 15 … E- = 1). Los valores que no son categorías de riesgo (RET = clasificación retirada) se conservan y se marcan, sin asignarles un número."],
  ["4. Analítica", "Se calculan los cambios entre informes consecutivos, la matriz de transición, las discrepancias entre clasificadoras y su exigencia relativa, y la composición por sector."],
  ["5. Verificación", "La SBS publica una flecha cuando una nota sube o baja respecto al informe anterior. Cada cambio calculado se contrasta con esa flecha."],
  ["6. Predicción", "Las notas se cruzan con 945 cuadros mensuales de indicadores financieros de la SBS (solvencia, cartera, rentabilidad, eficiencia y liquidez), usando solo lo que ya se había publicado en cada fecha. Cinco modelos se comparan con una validación que avanza en el tiempo: siempre se entrena con el pasado y se prueba con el futuro."],
  ["7. Publicación", "Los resultados se exportan a archivos estáticos que alimentan este sitio (Next.js en Vercel). No hay servidor ni base de datos: todo lo que se ve es reproducible desde los archivos descargados."],
];

export default function Metodologia() {
  const v = meta.validacion;
  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Datos y metodología"
        bajada="Cómo se construyó la serie, qué significa cada nota y cuáles son sus límites."
      >
        <a href="/data/clasificaciones_sbs_2012_2026.csv" download className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-surface hover:opacity-90">
          Descargar dataset completo (CSV)
        </a>
      </PageHeader>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section titulo="Proceso">
          <ol className="space-y-4 text-sm leading-relaxed">
            {PASOS.map(([t, d]) => (
              <li key={t}>
                <div className="font-medium">{t}</div>
                <p className="text-ink-2">{d}</p>
              </li>
            ))}
          </ol>
        </Section>

        <div className="space-y-6">
          <Section titulo="Control de calidad">
            <p className="text-sm leading-relaxed text-ink-2">
              La SBS marca con una flecha cada nota que sube o baja respecto al informe anterior. Publicó{" "}
              <b className="text-ink num">{v.cambios_publicados}</b> flechas; el programa detectó por su cuenta{" "}
              <b className="text-ink num">{v.cambios_detectados}</b> cambios, y{" "}
              <b className="text-ink num">{v.cambios_coinciden}</b> coinciden en dirección: ningún cambio omitido ni inventado.
              En el resto de las {v.comparables.toLocaleString("es-PE")} comparaciones entre informes consecutivos tampoco hay discrepancias.
              Esto confirma que la lectura de las tablas y el orden de la escala son correctos.
            </p>
            <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
              {[
                ["Notas", meta.totales.registros.toLocaleString("es-PE")],
                ["Entidades", meta.totales.entidades],
                ["Semestres", meta.totales.periodos],
                ["Clasificadoras", meta.totales.clasificadoras],
              ].map(([k, val]) => (
                <div key={k} className="rounded-lg bg-surface-2 px-4 py-3">
                  <dt className="text-xs text-ink-2">{k}</dt>
                  <dd className="text-xl font-semibold num">{val}</dd>
                </div>
              ))}
            </dl>
          </Section>

          <Section titulo="Escala de fortaleza financiera" nota="Resolución SBS N° 18400-2010. Cada letra admite los modificadores + y −.">
            <table className="w-full text-sm">
              <tbody>
                {["A", "B", "C", "D", "E"].map((l) => {
                  const fila = meta.escala.filter((e) => e.nota[0] === l);
                  return (
                    <tr key={l}>
                      <td className={`${td} w-40`}>
                        <span className="flex gap-3">{fila.map((e) => <Nota key={e.nota} nota={e.nota} />)}</span>
                      </td>
                      <td className={`${td} text-ink-2`}>{fila[0].grupo}</td>
                      <td className={`${td} text-right text-ink-3 num`}>{fila.map((e) => e.rango).join(" · ")}</td>
                    </tr>
                  );
                })}
                {Object.entries(meta.especiales).map(([k, d]) => (
                  <tr key={k}>
                    <td className={td}><Nota nota={k} /></td>
                    <td className={`${td} text-ink-2`} colSpan={2}>{d} · sin valor en la escala</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Section>
        </div>
      </div>

      <Section titulo="Limitaciones y criterios">
        <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed text-ink-2">
          <li>La SBS presenta todas las clasificadoras con su nombre actual en todos los periodos (p. ej. Moody&apos;s Local), por lo que no se requieren equivalencias entre nombres antiguos.</li>
          <li>Las entidades se agrupan por su tipo más reciente; una financiera que se convirtió en banco aparece en su sector actual durante toda la serie.</li>
          <li>La escala ordinal permite promediar y comparar, pero la distancia entre escalones no es necesariamente uniforme: el “promedio” y la “nota de consenso” son resúmenes descriptivos.</li>
          <li>Que una entidad deje de figurar no implica un deterioro: puede deberse a fusiones, salida del mercado o al fin del contrato con la clasificadora.</li>
          <li>La predicción cubre bancos, financieras y cajas, salvo Banco de la Nación, COFIDE y Agrobanco, que no figuran en los cuadros de indicadores. Hay pocos cambios de nota de los que aprender y no se incluyen variables macroeconómicas, así que no anticipa una crisis.</li>
          <li>Las notas reflejan la opinión de cada clasificadora y no la de la SBS. Este sitio no constituye una recomendación de inversión.</li>
        </ul>
      </Section>

      <Section titulo="Cobertura por semestre" nota="Notas publicadas por cada clasificadora en cada informe semestral.">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Periodo</th>
                <th className={`${th} text-right`}>Entidades</th>
                <th className={`${th} text-right`}>Notas</th>
                {ECR_ORDEN.map((c) => <th key={c} className={`${th} text-right`}>{ECR_NOMBRE[c]}</th>)}
                <th className={`${th} text-right`}>Huella del archivo</th>
              </tr>
            </thead>
            <tbody>
              {[...meta.cobertura].reverse().map((c) => (
                <tr key={c.periodo}>
                  <td className={td}>{etiquetaPeriodo(c.periodo)}</td>
                  <td className={`${td} text-right num`}>{c.entidades}</td>
                  <td className={`${td} text-right num`}>{c.notas}</td>
                  {ECR_ORDEN.map((e) => <td key={e} className={`${td} text-right num ${Number(c[e] ?? 0) ? "" : "text-ink-3"}`}>{Number(c[e] ?? 0) || "·"}</td>)}
                  <td className={`${td} text-right font-mono text-xs text-ink-3`}>{meta.fuentes[`${c.periodo}.html`] ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
