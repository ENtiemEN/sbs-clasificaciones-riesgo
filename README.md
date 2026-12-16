# Predicción de riesgo en el sistema financiero peruano · SBS 2012–2026

**Serie de tiempo de las notas que las empresas clasificadoras de riesgo asignan a bancos, cajas,
financieras y aseguradoras del Perú, y modelos que anticipan si una nota bajará, se mantendrá o subirá en 12 meses.
Los datos se descargan de la SBS y se presentan en un dashboard interactivo.**

🔗 **Dashboard:** https://sbs-clasificaciones-riesgo.vercel.app

---

## Índice
1. [Qué problema resuelve](#1-qué-problema-resuelve)
2. [Resultados en cifras](#2-resultados-en-cifras)
3. [Cómo funciona](#3-cómo-funciona)
4. [Páginas del dashboard](#4-páginas-del-dashboard)
5. [Instalación](#5-instalación)
6. [Actualizar los datos (cada semestre)](#6-actualizar-los-datos-cada-semestre)
7. [Referencia de comandos](#7-referencia-de-comandos)
8. [Estructura del proyecto y archivos generados](#8-estructura-del-proyecto-y-archivos-generados)
9. [Escala de notas](#9-escala-de-notas)
10. [Calidad de los datos y limitaciones](#10-calidad-de-los-datos-y-limitaciones)
11. [Despliegue en Vercel](#11-despliegue-en-vercel)
12. [Predicción a 12 meses](#12-predicción-a-12-meses)

---

## 1. Qué problema resuelve

La SBS publica la consulta
[Clasificaciones e Informes Semestrales de las Empresas Clasificadoras de Riesgo](https://www.sbs.gob.pe/app/iece/paginas/MostrarResumenClasificaciones.aspx).
Solo se puede ver **un semestre a la vez**, en una tabla, y no hay forma de ver cómo evolucionó la nota de una entidad.

Este proyecto:
1. **Descarga** los 30 semestres disponibles con Python.
2. **Valida y unifica** los datos en un único dataset.
3. **Calcula** subidas, bajadas, transiciones y diferencias entre clasificadoras.
4. **Predice** cambios de nota cruzándola con indicadores financieros mensuales ([sección 12](#12-predicción-a-12-meses)).
5. **Publica** todo en un dashboard.

## 2. Resultados en cifras

| | |
|---|---|
| Semestres | **30** (marzo 2012 – septiembre 2026) |
| Notas publicadas | **4.215** |
| Entidades | **105** (bancos, financieras, cajas municipales y rurales, seguros…) |
| Clasificadoras | **6**: Apoyo & Asociados, Moody's Local, PCR, Class & Asociados, JCR Latino América, MicroRate |
| Validación | **232 de 232** subidas y bajadas publicadas por la SBS detectadas y coincidentes; ningún cambio inventado |

## 3. Cómo funciona

```
 SBS (web pública)
      │  1. descargar   Playwright abre Chromium y consulta cada semestre
      ▼
 data/raw/html/*.html            ← evidencia original, un archivo por semestre
      │  2. leer        valida encabezados, columnas, enlaces y duplicados
      ▼
      │  3. normalizar  une nombres de clasificadoras y entidades, convierte notas a escala 1–15
      ▼
 data/processed/clasificaciones.csv / .parquet
      │  4. analizar    cambios, transiciones, discrepancias, sectores, cobertura
      ▼
 web/public/data/*.json
      │  5. publicar    Next.js genera páginas estáticas
      ▼
 Vercel → dashboard
```

**¿Por qué la descarga es local y no en la nube?** La web de la SBS está protegida por Incapsula y
rechaza servidores en la nube. Por eso la descarga corre en tu PC con un navegador visible; Vercel
solo publica los resultados. Si aparece una verificación, se resuelve a mano en la ventana. No se usa
ninguna técnica para evadirla.

## 4. Páginas del dashboard

| Página | Pregunta que responde | Qué contiene |
|---|---|---|
| **Panorama** | ¿Cómo ha cambiado el riesgo del sistema? | Composición por letra en el tiempo, nota promedio por sector, movimientos del último semestre, mejoras y bajas por año |
| **Entidades** | ¿Cuál es la nota de cada entidad hoy? | Directorio con filtros, nota vigente por clasificadora, trayectoria y tendencia a 2 años |
| **Entidad** | ¿Cómo evolucionó esta entidad? | Serie de tiempo por clasificadora frente al **promedio** de su sector, historial con enlace al PDF de cada informe, descarga CSV |
| **Comparar** | ¿Cómo se comparan varias entidades? | Hasta 4 entidades en la misma escala (consenso o una sola clasificadora); la selección se guarda en la URL |
| **Clasificadoras** | ¿Qué tanto coinciden las clasificadoras? ¿Cuál es más exigente? | Cobertura, discrepancias en el tiempo, exigencia relativa y coincidencia entre pares |
| **Transiciones** | ¿Qué tan estables son las notas? | Matriz de migración semestral por letra, con filtros por sector y años |
| **Predicción** | ¿Qué notas podrían cambiar en 12 meses? | Probabilidades por entidad, comparación de modelos, variables que más pesan y resultados por tipo de entidad |
| **Metodología** | ¿Cómo se construyó y validó? | Proceso, control de calidad, escala, limitaciones y descarga del dataset completo |

## 5. Instalación

**Requisitos:** Python 3.12, [uv](https://docs.astral.sh/uv/), Node.js 20 o superior y git.

```bash
# 1. Entorno de Python
uv venv --python 3.12
uv pip install -e . pytest nbformat nbconvert ipykernel
.venv/Scripts/python -m playwright install chromium     # en Linux/Mac: .venv/bin/python

# 2. Pruebas
.venv/Scripts/python -m pytest                          # 45 pruebas

# 3. Dashboard en local
cd web
npm install
npm run dev                                              # http://localhost:3000
```

Para repetir los resultados con las mismas versiones: `uv pip install -r requirements-lock.txt`.

Los datos ya procesados vienen en el repositorio. Para ver el dashboard **no hace falta descargar nada**.

## 6. Actualizar los datos (cada semestre)

La SBS publica **dos veces al año**: el corte de marzo y el de septiembre. No hay datos diarios, así que el
proyecto se actualiza de forma **semiautomática**, no en tiempo real:

```bash
# 1. Descarga los semestres nuevos y reconstruye el dataset y los JSON
.venv/Scripts/python -m collector run
.venv/Scripts/python -m collector indicadores   # cuadros mensuales nuevos (ajustar HASTA en collector/indicadores.py)
.venv/Scripts/python -m collector modelar       # reentrena y actualiza la página Predicción (unos 25-35 min)

# 2. Comprueba que la lectura siga siendo correcta
.venv/Scripts/python -m pytest

# 3. Publica: Vercel redespliega solo al recibir el push
git add data web/public/data
git commit -m "Datos SBS: semestre AAAA-MM"
git push
```

- La descarga es **reanudable**: solo baja los semestres que faltan.
- Si la SBS corrige un semestre ya descargado:
  `python -m collector descargar --periodo 202601 --refrescar` y luego `python -m collector construir`.

## 7. Referencia de comandos

| Comando | Qué hace |
|---|---|
| `python -m collector descargar` | Abre Chromium y guarda la tabla de cada semestre en `data/raw/html/` |
| `  --periodo AAAA01` | Solo ese semestre (`01` = marzo, `02` = septiembre). Se puede repetir |
| `  --refrescar` | Vuelve a descargar aunque ya exista |
| `  --pausa 3` | Segundos de espera entre consultas (por defecto, 3) |
| `python -m collector construir` | Lee, valida, normaliza, analiza y exporta los datos de la web |
| `python -m collector run` | `descargar` + `construir` |
| `python -m collector indicadores` | Descarga y unifica los indicadores financieros mensuales (`--sin-descarga` solo reconstruye) |
| `python -m collector modelar` | Entrena, valida y compara los modelos; escribe `data/modelos/` y el JSON de la web |
| `python -m collector cobertura` | Muestra qué semestres hay descargados |

## 8. Estructura del proyecto y archivos generados

```
collector/                 Python
  config.py                rutas y URL de la SBS
  scrape.py                descarga con Playwright
  parse.py                 lectura y validación de cada tabla
  escalas.py               escala ordinal de notas
  normalize.py             unificación de nombres y dataset canónico
  analytics.py             cambios, transiciones, discrepancias, sectores, validación
  build_dataset.py         exportación CSV, Parquet y JSON
  tests/                   pytest
  indicadores.py           base complementaria: 945 Excel mensuales de la SBS
modelos/                   Python: predicción
  panel.py                 cruce temporal y variables, sin fuga de datos
  entrenar.py              modelos y validación con ventana creciente
  evaluar.py               métricas, intervalos, ablación, importancia, predicción vigente
  exportar.py              figuras, tablas LaTeX y JSON de la web
  tests/                   pruebas de fuga y de valores contra los Excel
notebooks/                 recorrido completo ejecutado
data/
  raw/html/                tabla original de cada semestre (evidencia)
  raw/xls/                 exportaciones manuales de respaldo
  raw/indicadores/         Excel originales de indicadores
  ref/                     mapa_entidades.csv: nombres entre las dos bases
  modelos/                 predicciones, métricas, figuras y tablas
  processed/               clasificaciones.csv / .parquet, cobertura.csv
web/                       dashboard (Next.js 16 + React 19 + ECharts + Tailwind)
  public/data/             JSON que consume la web + CSV descargable
```

| Archivo | Contenido |
|---|---|
| `data/processed/clasificaciones.csv` | Una fila por nota: semestre, entidad, tipo, clasificadora, nota, rango 1–15, flecha SBS, enlace al PDF |
| `web/public/data/clasificaciones_sbs_2012_2026.csv` | El mismo dataset, descargable desde la web |
| `web/public/data/*.json` | `entities`, `ratings`, `movements`, `transitions`, `divergence`, `sectors` y `meta` |

## 9. Escala de notas

Clasificación de fortaleza financiera según la Resolución SBS N° 18400-2010. Cada letra admite los modificadores + y −.

| Letra | Significado | Rango numérico |
|---|---|---|
| A | Muy alta fortaleza financiera | 15 · 14 · 13 |
| B | Buena fortaleza | 12 · 11 · 10 |
| C | Fortaleza aceptable | 9 · 8 · 7 |
| D | Fortaleza débil | 6 · 5 · 4 |
| E | Muy débil | 3 · 2 · 1 |

**Notas especiales**, que se conservan pero no reciben número: **RET** (clasificación retirada), **NC** (no
clasificada), **SC** (sin clasificación) y **EP** (en proceso).

## 10. Calidad de los datos y limitaciones

**Controles:**
- Cada tabla se valida al leerla: encabezados, número de columnas, que los enlaces correspondan al
  semestre y que no haya duplicados. Si algo no cuadra, el proceso se detiene.
- **Validación externa:** la SBS marca con una flecha cada nota que sube o baja. El programa calcula los
  cambios por su cuenta y los compara: **232 de 232** coinciden, sin falsos positivos.
- 45 pruebas automáticas cubren la lectura, la escala, la analítica y la ausencia de fuga de datos.

**Limitaciones:**
- **2012 es un año parcial:** la serie empieza en marzo de 2012.
- **Class & Asociados** deja de figurar en 2023, y a la vez Moody's Local pasa de unas 25 a unas 55 entidades.
- En la matriz de transiciones, las filas con **menos de 20 casos** se atenúan porque sus porcentajes son poco fiables.
- Solo se usan las notas de fortaleza financiera de la tabla resumen.
- La consulta de clasificaciones muestra el tipo de entidad **actual** en toda la serie. Los modelos usan el tipo de cada época.

## 11. Despliegue en Vercel

1. Importa el repositorio en Vercel.
2. **Root Directory:** `web` (el preset Next.js se detecta solo).
3. No necesita variables de entorno. Cada `git push` a `main` redespliega.

## 12. Predicción a 12 meses

**Pregunta:** ¿la clasificadora bajará, mantendrá o subirá la nota en los próximos 12 meses? Bancos, financieras, cajas municipales y cajas rurales.

**Respuesta corta:** en parte. El modelo separa bien las notas con más riesgo de las que tienen menos. En 1.482 casos de prueba:

| Riesgo que marcó el modelo | Bajaron de verdad |
|---|---|
| Alto (15 % o más) | 22,3 % |
| Medio (5 % a 15 %) | 9,7 % |
| Bajo (menos de 5 %) | 1,4 % |

Revisando solo el 20 % de notas con más riesgo se encuentra el 61 % de las bajas; con una regla simple basada en la letra actual, el 47 %; al azar, el 20 %. Se usa **XGBoost**: empata con MLP, regresión logística y GRU, y entre ellos tiene el menor error de Brier, por poco.

| Modelo | Macro-F1 | ROC-AUC baja | PR-AUC baja | Brier (menor es mejor) |
|---|---|---|---|---|
| Persistencia (línea base) | 0,308 | 0,500 | 0,074 | 0,283 |
| Matriz de transición | 0,308 | 0,719 | 0,139 | 0,240 |
| Regresión logística | 0,465 | 0,812 | 0,274 | 0,249 |
| Random Forest | 0,417 | 0,812 | 0,230 | 0,255 |
| XGBoost | 0,424 | 0,814 | 0,229 | 0,241 |
| MLP | 0,467 | 0,798 | 0,299 | 0,246 |
| GRU | 0,432 | 0,769 | 0,236 | 0,279 |

- **Fuente complementaria:** indicadores financieros mensuales de la SBS (solvencia, cartera, rentabilidad, eficiencia y liquidez), 2011–2026.
- **Sin fuga de datos:** indicadores con 2 meses de rezago y entrenamiento solo con resultados ya conocidos en cada fecha.
- **Validación:** ventana creciente, 18 cortes (marzo 2017 – septiembre 2025).
- **Lectura:** los modelos anticipan cambios mejor que suponer que nada cambia. Para la letra futura, en cambio, ninguno supera a repetir la actual.
- **Limitaciones:** pocos cambios de los que aprender, sin variables macroeconómicas, y sin Banco de la Nación, COFIDE ni Agrobanco.

---

> **Aviso:** las clasificaciones otorgadas por las empresas clasificadoras de riesgo reflejan la opinión
> independiente de estas; no representan la opinión de la SBS. Fuente: Superintendencia de Banca, Seguros y AFP.
