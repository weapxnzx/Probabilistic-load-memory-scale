ARTÍCULO MÍNIMO — PAQUETE REPRODUCIBLE PARA EL EQUIPO
Versión 0.1.0 | 1 de noviembre de 2026

QUÉ CONTIENE

Una carpeta autónoma para reconstruir las cuatro tablas, las dos figuras y los
suplementos del escenario4, y volver a ajustar sus modelos desde curvas diarias.
No importa módulos de experiments/ ni necesita rutas del ordenador del autor.
No contiene credenciales, modelos pickle ni descargas automáticas.

Hay DOS recorridos, claramente separados:
  reference: lee pérdidas diarias congeladas, recalcula contrastes/intervalos y exporta.
  results: lee las pérdidas generadas por el ajuste autónomo de los modelos.
El ajuste NO lee las pérdidas reference ni selecciona variantes por su resultado.
Su comparación con reference ocurre después y comprueba fidelidad de implementación.

INSTALACIÓN

Usar Python3.12, versión probada en Linux. Desde esta carpeta:
  python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt

Windows (instrucciones; todavía no ejecutado en Windows):
  py -3.12 -m venv .venv
  .venv\Scripts\python.exe -m pip install -r requirements.txt
En los comandos siguientes, sustituir .venv/bin/python por .venv\Scripts\python.exe.
No hace falta activar el entorno. La instalación necesita acceso a paquetes; los
comandos científicos posteriores pueden ejecutarse sin red.

RECORRIDO RÁPIDO: GENERAR EL PAPER DESDE RESULTADOS GUARDADOS

  .venv/bin/python run.py verify
  .venv/bin/python run.py build --source reference

Abrir outputs/reference/report.html. Se generan:
  tables/table1–table4.csv/.html/.tex, y table4A/table4B como paneles compactos.
  figures/figure1_method.png/.svg y figure2_contrasts.png/.svg.
  supplementary/S1_*: particiones, métricas absolutas, contrastes, intervalos,
    agregación por serie y comparaciones de memoria.
  supplementary/S2_methods.txt y S3_theory.txt / S3_theory_checks.json.
  validation.json y build_manifest.json con versiones y hashes de código/salidas.
LaTeX usa graphicx para resizebox. Las figuras SVG son vectoriales editables.

RECORRIDO COMPLETO: VOLVER A AJUSTAR Y EVALUAR

  .venv/bin/python run.py reproduce --workers 4

Esto verifica los datos, ajusta los siete modelos en37 cortes, repite la comparación
de memoria en29, calcula la sensibilidad de escenarios, reconstruye el paper y compara
pérdidas con la referencia congelada.
Abrir outputs/results/report.html.
Ninguna salida se mezcla con outputs/reference/. Los ajustes quedan en results/.

Comandos separados para inspeccionar/reanudar:
  .venv/bin/python run.py fit --workers 4
  .venv/bin/python run.py verify --source results
  .venv/bin/python run.py build --source results
  .venv/bin/python run.py compare

Prueba corta de un solo corte:
  .venv/bin/python run.py fit --case UCI-fixed_A --workers 1
  .venv/bin/python run.py compare
compare informa solo los cortes ajustados disponibles; una prueba corta no equivale
a reproducir37. build exige el conjunto completo para evitar exportar un paper parcial.
Usar --force con fit para volver a calcular un caso; la caché usa la huella del código
de ajuste/configuración/datos y complete.json. Si se alteran salidas manualmente,
volver a ejecutar fit --force y verify; no editar las cifras exportadas a mano.

SENSIBILIDAD NUMÉRICA

Después del ajuste:
  .venv/bin/python run.py sensitivity --workers 4
  .venv/bin/python run.py build --source results

Reevalúa los parámetros guardados con2048 escenarios/semilla123 sin reentrenar.
El suplemento S2_scenario_sensitivity.csv registra cambios de signo y magnitud.
En esta comprobación autónoma la nueva semilla afecta tanto los uniformes como
el remuestreo de plantillas ECC; no se afirma igualdad con la antigua sensibilidad
de route_search que mantenía fija la semilla de plantillas.
La sensibilidad de intervalos7/14/28d se calcula en cada build, también reference.

MAPA DE CÓDIGO

  run.py                    Entrada única, rutas relativas a su propia ubicación.
  config/protocol.json     37 cortes, modelos, semillas y reglas fijadas.
  src/loadpaper/data.py     Lectura, características temporales, calendario y hashes.
  src/loadpaper/models.py   Ridge/CV/OOF, PCA, escala, Gaussian/Mixed y QR.
  src/loadpaper/metrics.py  CRPS, NLL y VS con convenciones del estudio.
  src/loadpaper/fit.py      Ajuste, pérdidas diarias y parámetros/arrays inspeccionables.
  src/loadpaper/analysis.py Contrastes, bootstrap, agregación y comparación de ajustes.
  src/loadpaper/report.py   Exportadores de tablas1–4 y dibujo de figuras1–2.
  src/loadpaper/sensitivity.py Revaluación con otra semilla/tamaño.
  src/loadpaper/cli.py      Coordinación de comandos.
  tools/import_workspace.py Empaquetado inicial del estudio del autor; no se usa
                            para reproducir el paquete ya preparado.

DATOS Y PROCEDENCIA

data/processed/ contiene tres NPZ pequeños con curvas diarias, incluyendo la extensión
AEMO hasta2025. data/reference/ contiene pérdidas de prueba congeladas, no predicciones
que el ajuste pueda reutilizar. data/manifest.json comprueba integridad SHA256.
Leer data/DATA_DICTIONARY.txt para unidades, fuentes, transformaciones y límites.
data/provenance/ conserva declaraciones de selección y algoritmos originales de ingesta.

Este paquete reproduce DESDE CURVAS PROCESADAS. La descarga y transformación autónoma
desde todos los archivos brutos de operadores no está integrada en esta versión.
Los algoritmos originales de ingesta se incluyen para inspección; sus archivos.txt
no son entradas ejecutables portátiles. No confundir ambas capas de reproducibilidad.

INTERPRETACIÓN ESTADÍSTICA

La contribución es evaluar aportes complementarios de memoria, calendario y escala.
Full53 tiene53 columnas; el calendario ampliado añade17 y el diseño tiene70.
El factor calendario describe el predictor puntual; la escala también recibe calendario.
QR comparte las70 entradas del predictor, no todas las estadísticas móviles explícitas
de la capa de escala. La comparación tiene ese límite informativo.
RMSE es del punto base; QR usa mediana, Ridge un objetivo de MSE. NLL de QR=NA.
CRPS es principal. NLL es diferencia en nats/h; otros cambios se expresan en porcentaje.
Mediana dentro de serie y después entre series; también se muestran conteos por corte.
Los IC son descriptivos, condicionados al ajuste, con bloques calendario, sin incertidumbre
de selección/reentrenamiento ni independencia de países/cortes. No hay prueba global.
Los8periodos adicionales son7series/2familias; no validan A12/A29, solo modelos allí corridos.
El diseño del paper es retrospectivo y calendario+escala conserva su estado secundario.
Complementariedad no implica sinergia superaditiva ni una innovación matemática probada.
La auditoría informática no certifica novedad, disponibilidad operativa de toda entrada
ni superioridad general frente al estado del arte. Se conservan casos adversos.

TRABAJO DEL EQUIPO Y REPOSITORIO

Compartir la carpeta/ZIP; cada persona usa su propio entorno y genera outputs/ y results/.
Versionar src/,run.py,config/,requirements.txt,docs/,data/ y este README. .gitignore
excluye entornos,cachés,resultados regenerados y ZIP. No versionar .venv/.
Los datos congelados de referencia sí se incluyen en data/; son pequeños y trazables.
Antes de proponer cambios de método, copiar config y subir versión, documentando el
motivo y qué resultados ya se conocían. No regenerar el manifiesto para ocultar cambios.
La selección de licencia del código corresponde a los autores. Antes de hacer público
el conjunto, completar atribuciones/versiones/permisos de datos por proveedor. El
empaquetado local para el equipo no afirma permiso irrestricto de redistribución.

Se ejecutó en un entorno nuevo en Linux/Python3.12. El estado y los límites de la
verificación se documentan en docs/ESTADO_VALIDACION.txt. No se ha subido a un remoto.

Comprobación de entrega, después de generar reference y ejecutar reproduce:
  .venv/bin/python tools/check_delivery.py --portable
Comprueba las cuatro tablas, pérdidas, sensibilidades y enlaces; copia el paquete
a una carpeta temporal externa, genera el informe y ajusta un corte allí. También
comprueba que un archivo de datos alterado se rechaza por su hash.

Para crear un ZIP pequeño que el equipo pueda compartir:
  .venv/bin/python tools/package_team.py
Incluye código,configuración,datos procesados,pérdidas de referencia y documentación;
excluye entornos,cachés y salidas regenerables. El ZIP no sustituye una revisión de
las condiciones de publicación de los datos y de la licencia elegida por los autores.
