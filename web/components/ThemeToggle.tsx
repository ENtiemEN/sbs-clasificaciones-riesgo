"use client";

export default function ThemeToggle() {
  const cambiar = () => {
    const root = document.documentElement;
    const nuevo = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = nuevo;
    try {
      localStorage.setItem("tema", nuevo);
    } catch {}
  };
  return (
    <button
      type="button"
      onClick={cambiar}
      aria-label="Cambiar entre tema claro y oscuro"
      className="rounded-md border border-line px-2.5 py-1.5 text-sm text-ink-2 hover:bg-surface-2 hover:text-ink"
    >
      <span className="dark:hidden">Oscuro</span>
      <span className="hidden dark:inline">Claro</span>
    </button>
  );
}
