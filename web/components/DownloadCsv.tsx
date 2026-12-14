"use client";

export default function DownloadCsv({
  filas,
  archivo,
  etiqueta = "Descargar CSV",
}: {
  filas: Record<string, string | number | null>[];
  archivo: string;
  etiqueta?: string;
}) {
  const descargar = () => {
    if (!filas.length) return;
    const cols = Object.keys(filas[0]);
    const esc = (v: unknown) => {
      const s = v == null ? "" : String(v);
      return /[",\n;]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const csv = "﻿" + [cols.join(","), ...filas.map((f) => cols.map((c) => esc(f[c])).join(","))].join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: archivo });
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <button type="button" onClick={descargar} className="rounded-md border border-line px-3 py-1.5 text-sm text-ink-2 hover:bg-surface-2 hover:text-ink">
      {etiqueta}
    </button>
  );
}
