import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { meta } from "@/lib/data";
import ThemeToggle from "@/components/ThemeToggle";
import EntitySearch from "@/components/EntitySearch";
import { entities } from "@/lib/data";

export const metadata: Metadata = {
  title: { default: "Clasificaciones de riesgo · Sistema financiero del Perú", template: "%s · Clasificaciones SBS" },
  description:
    "Serie histórica 2012–2026 de las clasificaciones de riesgo publicadas por la SBS: 6 clasificadoras, más de 100 entidades.",
};

const NAV = [
  ["/", "Panorama"],
  ["/entidades", "Entidades"],
  ["/comparar", "Comparar"],
  ["/clasificadoras", "Clasificadoras"],
  ["/transiciones", "Transiciones"],
  ["/metodologia", "Metodología"],
] as const;

// Evita el parpadeo: fija el tema antes de pintar.
const themeScript = `try{var t=localStorage.getItem('tema');if(!t)t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  const lista = entities.map((e) => ({ id: e.id, nombre: e.nombre, tipo: e.tipo, vigente: e.vigente }));
  return (
    <html lang="es" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen antialiased">
        <header className="border-b border-line bg-surface">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-8 gap-y-3 px-5 py-4">
            <Link href="/" className="leading-tight">
              <span className="block text-[15px] font-semibold tracking-tight">Clasificaciones de riesgo</span>
              <span className="block text-xs text-ink-2">Sistema financiero y de seguros del Perú · 2012–2026</span>
            </Link>
            <nav className="flex flex-wrap gap-1 text-sm">
              {NAV.map(([href, label]) => (
                <Link key={href} href={href} className="rounded-md px-2.5 py-1.5 text-ink-2 hover:bg-surface-2 hover:text-ink">
                  {label}
                </Link>
              ))}
            </nav>
            <div className="ml-auto flex items-center gap-2">
              <EntitySearch entidades={lista} />
              <ThemeToggle />
            </div>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-5 py-8">{children}</main>
        <footer className="border-t border-line">
          <div className="mx-auto max-w-7xl space-y-1 px-5 py-6 text-xs text-ink-2">
            <p>
              Fuente:{" "}
              <a className="link" href={meta.fuente} target="_blank" rel="noreferrer">
                SBS · Clasificaciones e Informes Semestrales de las Empresas Clasificadoras de Riesgo
              </a>
              . Datos actualizados el {new Date(meta.generado).toLocaleDateString("es-PE", { dateStyle: "long" })}.
            </p>
            <p>{meta.aviso}</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
