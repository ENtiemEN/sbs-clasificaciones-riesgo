# Clasificaciones de riesgo SBS · 2012–2026

Programa en Python que descarga **toda** la información de la consulta pública de la SBS
"Clasificaciones e Informes Semestrales de las Empresas Clasificadoras de Riesgo". Después la
normaliza, la analiza y la publica en un **dashboard de series de tiempo** (Next.js en Vercel).

- 30 informes semestrales (Mar 2012 – Sep 2026), 105 entidades y 6 clasificadoras
  (Apoyo & Asociados, Moody's Local, PCR, Class & Asociados, JCR Latino América, MicroRate).
- Escala ordinal de fortaleza financiera (Res. SBS N° 18400-2010): A+ = 15 … E- = 1.
- **Validación:** cada cambio de nota calculado se contrasta con la flecha de subida o bajada que
  publica la SBS. Coinciden 3.875 de 3.875 (100%).

## Estructura

```
collector/          Python: descarga, lectura, escalas, normalización, analítica, exportación
  tests/            pytest (lectura, escala, analítica)
data/raw/html/      tablas originales por periodo (evidencia)
data/raw/xls/       exportaciones manuales (respaldo)
data/processed/     dataset canónico (CSV y Parquet) y cobertura
web/                Next.js + ECharts; lee web/public/data/*.json
```

## Uso

```bash
uv venv --python 3.12 && uv pip install -e . pytest
.venv/Scripts/python -m playwright install chromium

.venv/Scripts/python -m collector descargar   # abre Chromium y guarda los 30 periodos (reanudable)
.venv/Scripts/python -m collector construir   # normaliza, analiza y exporta los JSON de la web
.venv/Scripts/python -m pytest                # pruebas

cd web && npm install && npm run dev          # http://localhost:3000
```

La SBS está protegida por Incapsula y rechaza servidores en la nube. Por eso la descarga se hace
en local con un navegador visible y Vercel solo publica los resultados estáticos. Si aparece una
verificación, se resuelve a mano en la ventana. No se usa ninguna técnica para evadirla.

## Despliegue en Vercel

Hay que importar el repositorio en Vercel y poner **Root Directory = `web`**. No necesita
variables de entorno.

## Páginas del dashboard

| Página | Contenido |
|---|---|
| Panorama | Composición por letra en el tiempo, nota promedio por sector, movimientos del semestre, mejoras y bajas por año |
| Entidad | **Serie de tiempo** por clasificadora frente a la mediana del sector, historial con enlaces a cada informe PDF, CSV |
| Entidades | Directorio con notas vigentes, trayectoria y tendencia a 2 años |
| Comparar | Hasta 4 entidades (nota de consenso o una sola clasificadora); la selección se guarda en la URL |
| Clasificadoras | Cobertura, discrepancias, exigencia relativa y coincidencia entre pares |
| Transiciones | Matriz de migración semestral por letra, con filtros por sector y años |
| Metodología | Proceso, control de calidad, escala, limitaciones y descarga del dataset |
