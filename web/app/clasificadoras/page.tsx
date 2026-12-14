import type { Metadata } from "next";
import Link from "next/link";
import { divergence, entityById, meta, periodos, ratings, ultimoPeriodo } from "@/lib/data";
import { ECR_NOMBRE, ECR_ORDEN, etiquetaPeriodo, sectorCorto } from "@/lib/scale";
import { Acuerdo, Cobertura, Divergencia } from "@/components/EcrCharts";
import { EcrTag, Nota, PageHeader, Section, td, th } from "@/components/ui";

export const metadata: Metadata = { title: "Clasificadoras" };

export default function Clasificadoras() {
  const ecrs = ECR_ORDEN.filter((c) => meta.clasificadoras.some((m) => m.id === c));
  const cobertura = ecrs.map((c) => ({ c, valores: periodos.map((p) => Number(meta.cobertura.find((x) => x.periodo === p)?.[c] ?? 0)) }));

  // Brechas por periodo (entidades con ≥ 2 notas ordinales).
  const una = periodos.map((p) => {
    const b = divergence.brechas.filter((x) => x.p === p);
    return b.length ? +((100 * b.filter((x) => x.b >= 1).length) / b.length).toFixed(1) : 0;
  });
  const dos = periodos.map((p) => {
    const b = divergence.brechas.filter((x) => x.p === p);
    return b.length ? +((100 * b.filter((x) => x.b >= 2).length) / b.length).toFixed(1) : 0;
  });

  // Coincidencia exacta entre pares de clasificadoras (misma entidad, mismo semestre).
  const clave = new Map<string, number>();
  for (const r of ratings) if (r.r != null) clave.set(`${r.p}|${r.e}|${r.c}`, r.r);
  const matriz: { i: number; j: number; v: number | null; n: number }[] = [];
  ecrs.forEach((a, i) =>
    ecrs.forEach((b, j) => {
      let n = 0, igual = 0;
      for (const r of ratings) {
        if (r.c !== a || r.r == null) continue;
        const o = clave.get(`${r.p}|${r.e}|${b}`);
        if (o == null) continue;
        n++;
        if (o === r.r) igual++;
      }
      matriz.push({ i, j, v: n ? Math.round((100 * igual) / n) : null, n });
    }),
  );

  const sesgo = ecrs.map((c) => divergence.sesgo.find((s) => s.c === c)).filter((s): s is NonNullable<typeof s> => !!s);
  const maxSesgo = Math.max(...sesgo.map((s) => Math.abs(s.media)), 0.5);

  const actuales = ratings.filter((r) => r.p === ultimoPeriodo);
  const mayoresBrechas = divergence.brechas
    .filter((b) => b.p === ultimoPeriodo && b.b >= 1)
    .sort((a, b) => b.b - a.b)
    .slice(0, 10);

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Las clasificadoras"
        bajada={`Seis empresas clasificadoras de riesgo (ECR) publican sus notas en la SBS. ¿A cuántas entidades cubre cada una, cuánto coinciden y cuál tiende a ser más exigente?`}
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {meta.clasificadoras
          .slice()
          .sort((a, b) => ECR_ORDEN.indexOf(a.id as never) - ECR_ORDEN.indexOf(b.id as never))
          .map((c) => {
            const vig = actuales.filter((r) => r.c === c.id).length;
            const hist = new Set(ratings.filter((r) => r.c === c.id).map((r) => r.e)).size;
            return (
              <div key={c.id} className="card px-5 py-4">
                <div className="font-medium"><EcrTag c={c.id} nombre={c.nombre} /></div>
                <div className="mt-1 text-xs text-ink-3">{c.nombres_sbs.join(" · ")}</div>
                <div className="mt-3 flex gap-6 text-sm">
                  <div><span className="text-xl font-semibold num">{vig}</span> <span className="text-ink-2">entidades hoy</span></div>
                  <div><span className="text-xl font-semibold num">{hist}</span> <span className="text-ink-2">en toda la serie</span></div>
                </div>
              </div>
            );
          })}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section titulo="Cobertura en el tiempo" nota="Número de entidades clasificadas por cada ECR en cada informe semestral. Class & Asociados deja de publicar en 2023 y, desde entonces, buena parte de las entidades que clasificaba aparecen con Moody's Local.">
          <Cobertura periodos={periodos} series={cobertura} />
        </Section>
        <Section titulo="¿Cuánto discrepan?" nota="De las entidades evaluadas por dos o más clasificadoras, porcentaje cuyas notas no son idénticas.">
          <Divergencia periodos={periodos} una={una} dos={dos} />
        </Section>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section
          titulo="Exigencia relativa de cada clasificadora"
          nota="Diferencia media, en escalones, entre la nota de una ECR y el promedio de las demás para la misma entidad y semestre. Negativo = más exigente que sus pares."
        >
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={th}>Clasificadora</th>
                <th className={`${th} w-1/2 text-center`}>Más exigente ◀ ▶ más benévola</th>
                <th className={`${th} text-right`}>Obs.</th>
              </tr>
            </thead>
            <tbody>
              {sesgo.map((s) => (
                <tr key={s.c}>
                  <td className={td}><EcrTag c={s.c} nombre={ECR_NOMBRE[s.c]} /></td>
                  <td className={td}>
                    <div className="grid grid-cols-2 items-center">
                      <div className="flex justify-end">
                        {s.media < 0 && <span className="mr-1.5 text-xs num">{s.media.toFixed(2)}</span>}
                        {s.media < 0 && <span className="h-3 rounded-l-[3px]" style={{ width: `${(85 * -s.media) / maxSesgo}%`, background: "var(--div-neg)" }} />}
                      </div>
                      <div className="flex items-center border-l border-[var(--axis)]">
                        {s.media >= 0 && <span className="h-3 rounded-r-[3px]" style={{ width: `${(85 * s.media) / maxSesgo}%`, background: "var(--div-pos)" }} />}
                        {s.media >= 0 && <span className="ml-1.5 text-xs num">+{s.media.toFixed(2)}</span>}
                      </div>
                    </div>
                  </td>
                  <td className={`${td} text-right text-ink-2 num`}>{s.obs.toLocaleString("es-PE")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
        <Section titulo="Coincidencia exacta entre pares" nota="Porcentaje de veces que dos clasificadoras asignan exactamente la misma nota a la misma entidad en el mismo semestre.">
          <Acuerdo ecrs={ecrs} matriz={matriz} />
        </Section>
      </div>

      <Section titulo={`Mayores discrepancias · ${etiquetaPeriodo(ultimoPeriodo)}`} nota="Entidades con la mayor distancia entre su nota más alta y la más baja.">
        <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr>
              <th className={th}>Entidad</th>
              <th className={th}>Notas</th>
              <th className={`${th} text-right`}>Brecha</th>
            </tr>
          </thead>
          <tbody>
            {mayoresBrechas.map((b) => {
              const e = entityById.get(b.e);
              const notas = actuales.filter((r) => r.e === b.e);
              return (
                <tr key={b.e}>
                  <td className={td}>
                    <Link href={`/entidad/${b.e}`} className="link">{e?.nombre}</Link>
                    <div className="text-xs text-ink-3">{e && sectorCorto(e.tipo)}</div>
                  </td>
                  <td className={td}>
                    <div className="flex flex-wrap gap-x-4 gap-y-1">
                      {notas.map((r) => (
                        <span key={r.c} className="inline-flex items-center gap-1.5 text-xs text-ink-2">
                          {ECR_NOMBRE[r.c]} <Nota nota={r.n} />
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className={`${td} text-right num`}>{b.b} esc.</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        </div>
      </Section>
    </div>
  );
}
