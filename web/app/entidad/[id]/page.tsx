import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { entities, entityById, periodos, ratingsOf, sectors, ultimoPeriodo } from "@/lib/data";
import { ECR_NOMBRE, ECR_ORDEN, etiquetaPeriodo, notaDeRango, sectorCorto } from "@/lib/scale";
import { seriesPorClasificadora, type Serie } from "@/lib/series";
import RatingTimeline from "@/components/RatingTimeline";
import DownloadCsv from "@/components/DownloadCsv";
import { Cambio, EcrTag, Nota, PageHeader, Section, Stat, td, th } from "@/components/ui";

export function generateStaticParams() {
  return entities.map((e) => ({ id: e.id }));
}

export async function generateMetadata({ params }: PageProps<"/entidad/[id]">): Promise<Metadata> {
  const { id } = await params;
  const e = entityById.get(id);
  return { title: e ? e.nombre : "Entidad" };
}

export default async function EntidadPage({ params }: PageProps<"/entidad/[id]">) {
  const { id } = await params;
  const ent = entityById.get(id);
  if (!ent) notFound();

  const regs = ratingsOf(id);
  const rango = periodos.filter((p) => p >= ent.desde && p <= ent.hasta);
  const series: Serie[] = seriesPorClasificadora(regs);

  // Mediana del sector (tipo actual) como referencia.
  const medianas = sectors.filter((s) => s.tipo_actual === ent.tipo);
  if (medianas.length) {
    series.push({
      id: "sector",
      nombre: `Promedio ${sectorCorto(ent.tipo).toLowerCase()}`,
      color: "var(--ink-3)",
      dashed: true,
      puntos: medianas
        .filter((m) => rango.includes(m.periodo))
        .map((m) => ({ c: "sector", p: m.periodo, n: `${notaDeRango(Math.round(m.media))} (${m.media.toFixed(1)})`, r: m.media, s: null })),
    });
  }

  const ecrs = ECR_ORDEN.filter((c) => regs.some((r) => r.c === c));
  const ultimas = regs.filter((r) => r.p === ent.hasta);
  const mejoras = regs.filter((r) => r.m === "mejora").length;
  const bajas = regs.filter((r) => r.m === "baja").length;
  const ordinales = ultimas.map((r) => r.r).filter((r): r is number => r != null);
  const brecha = ordinales.length >= 2 ? Math.max(...ordinales) - Math.min(...ordinales) : null;

  // Cambio neto por clasificadora: primera vs. última nota ordinal.
  const netos = ecrs.map((c) => {
    const rs = regs.filter((r) => r.c === c && r.r != null);
    return { c, desde: rs[0], hasta: rs[rs.length - 1] };
  });

  const filas = [...rango].reverse().map((p) => ({ p, notas: Object.fromEntries(regs.filter((r) => r.p === p).map((r) => [r.c, r])) }));

  return (
    <div className="space-y-6">
      <div className="text-sm text-ink-2">
        <Link href="/entidades" className="link">Entidades</Link> / {sectorCorto(ent.tipo)}
      </div>
      <PageHeader
        titulo={ent.nombre}
        bajada={
          <>
            {ent.tipo} · clasificada entre {etiquetaPeriodo(ent.desde)} y {etiquetaPeriodo(ent.hasta)}
            {!ent.vigente && <> · <b>no figura en la publicación de {etiquetaPeriodo(ultimoPeriodo)}</b></>}
          </>
        }
      >
        <DownloadCsv
          archivo={`${ent.id}-clasificaciones.csv`}
          filas={regs.map((r) => ({
            periodo: r.p, entidad: ent.nombre, clasificadora: ECR_NOMBRE[r.c] ?? r.c, nota: r.o,
            rango_1_15: r.r, cambio_escalones: r.s, flecha_sbs: r.f, informe: r.u,
          }))}
        />
      </PageHeader>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          etiqueta={ent.vigente ? "Notas vigentes" : `Últimas notas (${etiquetaPeriodo(ent.hasta)})`}
          valor={
            <span className="flex flex-wrap gap-x-4 gap-y-1 text-xl">
              {ultimas.map((r) => <Nota key={r.c} nota={r.n} />)}
            </span>
          }
          detalle={ultimas.map((r) => ECR_NOMBRE[r.c]).join(" · ")}
        />
        <Stat etiqueta="Mejoras de nota" valor={<span className="text-up num">{mejoras}</span>} detalle="Subidas registradas en toda la serie" />
        <Stat etiqueta="Bajas de nota" valor={<span className="text-down num">{bajas}</span>} detalle="Bajadas registradas en toda la serie" />
        <Stat
          etiqueta="Brecha entre clasificadoras"
          valor={<span className="num">{brecha == null ? "—" : `${brecha} esc.`}</span>}
          detalle={brecha == null ? "Una sola clasificadora en el último periodo" : brecha === 0 ? "Todas coinciden en la última publicación" : "Diferencia entre la nota más alta y la más baja"}
        />
      </div>

      <Section
        titulo="Evolución de la clasificación"
        nota={<>Eje vertical en escala ordinal de fortaleza financiera (A+ arriba). Cada línea es una clasificadora; la línea punteada es el promedio de su sector como referencia. Los rombos marcan notas especiales (p. ej. RET = clasificación retirada). Las líneas que coinciden se dibujan ligeramente separadas para que no se tapen.</>}
      >
        <RatingTimeline series={series} periodos={rango} ariaLabel={`Serie de tiempo de las clasificaciones de ${ent.nombre}`} />
      </Section>

      <div className="grid gap-6 lg:grid-cols-3">
        <Section titulo="Cambio neto en el periodo" className="lg:col-span-1">
          <ul className="space-y-3 text-sm">
            {netos.map(({ c, desde, hasta }) => (
              <li key={c} className="flex items-center justify-between gap-3">
                <EcrTag c={c} nombre={ECR_NOMBRE[c]} />
                {desde && hasta ? (
                  <span className="flex items-center gap-2">
                    <Nota nota={desde.n} /> → <Nota nota={hasta.n} />
                    <span className="w-28 text-right text-xs"><Cambio s={(hasta.r ?? 0) - (desde.r ?? 0)} /></span>
                  </span>
                ) : (
                  <span className="text-ink-3">sin notas ordinales</span>
                )}
              </li>
            ))}
          </ul>
          {ent.nombres.length > 1 && (
            <p className="mt-4 text-xs text-ink-2">Nombres registrados: {ent.nombres.join(" · ")}</p>
          )}
        </Section>

        <Section titulo="Historial publicado" nota="Pulsa una nota para abrir el informe de la clasificadora en la SBS." className="lg:col-span-2">
          <div className="max-h-[420px] overflow-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-surface">
                <tr>
                  <th className={th}>Periodo</th>
                  {ecrs.map((c) => <th key={c} className={th}><EcrTag c={c} nombre={ECR_NOMBRE[c]} /></th>)}
                </tr>
              </thead>
              <tbody>
                {filas.map(({ p, notas }) => (
                  <tr key={p}>
                    <td className={`${td} whitespace-nowrap text-ink-2`}>{etiquetaPeriodo(p)}</td>
                    {ecrs.map((c) => {
                      const r = notas[c];
                      return (
                        <td key={c} className={td}>
                          {r ? (
                            <span className="flex items-center gap-2">
                              {r.u ? <a href={r.u} target="_blank" rel="noreferrer" className="hover:underline" title="Abrir informe"><Nota nota={r.n} /></a> : <Nota nota={r.n} />}
                              {r.s ? <span className={`text-xs ${r.s > 0 ? "text-up" : "text-down"}`}>{r.s > 0 ? `▲+${r.s}` : `▼${r.s}`}</span> : null}
                            </span>
                          ) : (
                            <span className="text-ink-3">·</span>
                          )}
                        </td>
                      );
                    })}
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
