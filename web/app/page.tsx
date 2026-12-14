import Link from "next/link";
import { entityById, meta, movements, periodos, ratings, sectors, ultimoPeriodo } from "@/lib/data";
import { ECR_NOMBRE, etiquetaPeriodo, sectorCorto } from "@/lib/scale";
import { Distribucion, MedianasSector } from "@/components/PanoramaCharts";
import { Cambio, EcrTag, Nota, PageHeader, Section, Stat, td, th } from "@/components/ui";

export default function Panorama() {
  const actuales = ratings.filter((r) => r.p === ultimoPeriodo);
  const entidadesVigentes = new Set(actuales.map((r) => r.e)).size;
  const recientes = movements.filter((m) => m.p === ultimoPeriodo);
  const mejoras = recientes.filter((m) => m.s > 0);
  const bajas = recientes.filter((m) => m.s < 0);

  // Balance de mejoras y bajas por año (todas las clasificadoras).
  const porAnio = new Map<string, { up: number; down: number }>();
  for (const m of movements) {
    const a = m.p.slice(0, 4);
    const v = porAnio.get(a) ?? { up: 0, down: 0 };
    if (m.s > 0) v.up++;
    else v.down++;
    porAnio.set(a, v);
  }
  const anios = [...porAnio.entries()].sort();
  const maxMov = Math.max(...anios.flatMap(([, v]) => [v.up, v.down]));

  const t = meta.totales;
  return (
    <div className="space-y-6">
      <PageHeader
        titulo="¿Cómo ha cambiado el riesgo del sistema financiero peruano?"
        bajada={
          <>
            Las {t.registros.toLocaleString("es-PE")} clasificaciones de fortaleza financiera publicadas por la SBS entre{" "}
            {etiquetaPeriodo(periodos[0])} y {etiquetaPeriodo(ultimoPeriodo)}: {t.entidades} entidades, {t.clasificadoras} clasificadoras y{" "}
            {t.periodos} informes semestrales.
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat etiqueta={`Entidades clasificadas · ${etiquetaPeriodo(ultimoPeriodo)}`} valor={<span className="num">{entidadesVigentes}</span>} detalle={`${actuales.length} notas vigentes`} />
        <Stat etiqueta="Mejoras en el último semestre" valor={<span className="text-up num">▲ {mejoras.length}</span>} detalle="Subidas frente al informe anterior" />
        <Stat etiqueta="Bajas en el último semestre" valor={<span className="text-down num">▼ {bajas.length}</span>} detalle="Bajadas frente al informe anterior" />
        <Stat
          etiqueta="Validación contra la SBS"
          valor={<span className="num">{meta.validacion.cambios_coinciden} de {meta.validacion.cambios_publicados}</span>}
          detalle="Subidas y bajadas detectadas que coinciden con las flechas publicadas por la SBS, sin falsos positivos"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Section
          className="lg:col-span-3"
          titulo="Composición de las notas por letra"
          nota="Porcentaje de notas en cada categoría por semestre. A = muy alta fortaleza financiera … E = muy débil."
        >
          <Distribucion filas={sectors} periodos={periodos} />
        </Section>
        <Section className="lg:col-span-2" titulo="Nota promedio por sector" nota="Promedio de la escala ordinal (A+ = 15 … E- = 1) por tipo de entidad.">
          <MedianasSector filas={sectors} periodos={periodos} />
        </Section>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Section className="lg:col-span-3" titulo={`Movimientos de ${etiquetaPeriodo(ultimoPeriodo)}`} nota="Cambios frente al informe semestral anterior de la misma clasificadora.">
          {recientes.length === 0 ? (
            <p className="text-sm text-ink-2">Sin cambios de nota en este semestre.</p>
          ) : (
            <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr>
                  <th className={th}>Entidad</th>
                  <th className={th}>Clasificadora</th>
                  <th className={th}>Nota</th>
                  <th className={th}>Cambio</th>
                </tr>
              </thead>
              <tbody>
                {recientes.map((m) => {
                  const e = entityById.get(m.e);
                  return (
                    <tr key={`${m.e}-${m.c}`}>
                      <td className={td}>
                        <Link href={`/entidad/${m.e}`} className="link">{e?.nombre}</Link>
                        <div className="text-xs text-ink-3">{e && sectorCorto(e.tipo)}</div>
                      </td>
                      <td className={td}><EcrTag c={m.c} nombre={ECR_NOMBRE[m.c]} /></td>
                      <td className={`${td} whitespace-nowrap`}><Nota nota={m.de} /> → <Nota nota={m.a} /></td>
                      <td className={`${td} whitespace-nowrap`}><Cambio s={m.s} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            </div>
          )}
        </Section>
        <Section className="lg:col-span-2" titulo="Mejoras y bajas por año" nota="Número de cambios de nota publicados en cada año (dos informes semestrales).">
          <table className="w-full text-sm">
            <tbody>
              {anios.map(([a, v]) => (
                <tr key={a}>
                  <td className="w-12 py-1 text-ink-2 num">{a}{a === periodos[0].slice(0, 4) && "*"}</td>
                  <td className="py-1">
                    <div className="grid grid-cols-2 items-center gap-0.5">
                      <div className="flex justify-end">
                        <span className="mr-1.5 text-xs text-ink-2 num">{v.down}</span>
                        <span className="h-3 rounded-l-[3px]" style={{ width: `${(70 * v.down) / maxMov}%`, background: "var(--div-neg)" }} />
                      </div>
                      <div className="flex items-center">
                        <span className="h-3 rounded-r-[3px]" style={{ width: `${(70 * v.up) / maxMov}%`, background: "var(--div-pos)" }} />
                        <span className="ml-1.5 text-xs text-ink-2 num">{v.up}</span>
                      </div>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-2 grid grid-cols-2 text-xs text-ink-2">
            <span className="text-right pr-2">◀ bajas</span>
            <span className="pl-2">mejoras ▶</span>
          </div>
          <p className="mt-2 text-xs text-ink-3">* {periodos[0].slice(0, 4)} es parcial: la serie empieza en {etiquetaPeriodo(periodos[0])}, así que solo hay una comparación semestral.</p>
        </Section>
      </div>
    </div>
  );
}
