type Fila = { nombre: string; bajas: number; falsas: number; elegido: boolean };

/** Bajas encontradas y falsas alarmas de cada modelo. Cada columna tiene su propia escala. */
export default function ModelosResumen({ filas, total }: { filas: Fila[]; total: number }) {
  const tope = Math.max(...filas.map((f) => f.falsas));
  const barra = (valor: number, max: number, color: string) => (
    <span className="flex items-center gap-2">
      <span className="h-4 shrink-0 rounded-r" style={{ width: `${(72 * valor) / max}%`, background: color }} />
      <span className="text-sm num">{valor}</span>
    </span>
  );
  return (
    <table className="w-full table-fixed text-sm">
      <thead>
        <tr className="text-left text-xs text-ink-2">
          <th className="w-[34%] pb-2 font-medium sm:w-[26%]">Modelo</th>
          <th className="pb-2 font-medium">Bajas encontradas (de {total})</th>
          <th className="pb-2 font-medium">Falsas alarmas</th>
        </tr>
      </thead>
      <tbody>
        {filas.map((f) => (
          <tr key={f.nombre} className={f.elegido ? "font-semibold" : ""}>
            <td className="py-1.5 pr-3">
              {f.nombre}
              {f.elegido && <span className="block text-xs font-normal text-ink-2">el que se usa</span>}
            </td>
            <td className="py-1.5">{barra(f.bajas, total, "var(--series-1)")}</td>
            <td className="py-1.5">{barra(f.falsas, tope, "var(--ink-3)")}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
