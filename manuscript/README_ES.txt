BORRADOR REVISADO — F1–F14

Abrir draft_revised.pdf para leer. Editar draft_revised.tex para cambiar el texto.
El archivo principal en Overleaf es draft_revised.tex.

CONTENIDO
 - draft_revised.tex/.pdf: manuscrito corregido, con 6 secciones principales.
 - results_macros.tex: números del texto generados desde los mismos CSV que las tablas.
 - tables/: tablas principales 1, 3, 4 y sensibilidad. La tabla 2 y calendario están en el tex.
 - figures/: tres gráficos en PDF vectorial, PNG 240 dpi y SVG editable.
 - references.tex: 14 referencias incluidas directamente, no requiere BibTeX.
 - references.bib: la misma bibliografía para otros flujos editoriales.
 - data/: snapshot de resultados primarios, particiones, intervalos y sensibilidad.
 - provenance/: original recibido, selecciones, declaraciones, metadatos DOI y validación.
 - CAMBIOS_F1_F14.txt: mapa de cambios y su alcance.

COMPILAR
Las figuras, tablas, macros y referencias ya están generadas. Desde esta carpeta:
  tectonic --untrusted --keep-logs draft_revised.tex
o con una instalación TeX convencional, ejecutar dos veces:
  pdflatex -interaction=nonstopmode -halt-on-error -no-shell-escape draft_revised.tex
También puede ejecutarse bash compile.sh. La primera ejecución de Tectonic puede
descargar paquetes TeX; Overleaf dispone de los paquetes estándar utilizados.

REGENERAR TABLAS Y FIGURAS
Instalar numpy, pandas y matplotlib en un entorno aislado; versiones usadas:
numpy 2.5.4, pandas 3.0.6, matplotlib 3.11.2. Después:
  python rebuild_assets.py
  python build_references.py
  tectonic --untrusted --keep-logs draft_revised.tex
  python validate_manuscript.py
La verificación también requiere pdftotext (Poppler).

rebuild_assets.py usa solo los CSV del snapshot data/, sin las carpetas del proyecto
original. Regenera las tres figuras, tablas y macros numéricas. build_references.py
usa metadatos bibliográficos ya verificados y guardados; no requiere consultas web.
Los scripts no vuelven a entrenar modelos ni constituyen una validación independiente
de los resultados. Para ajustar modelos desde curvas procesadas, usar el paquete
paper_reproducible del estudio.

FUENTE NUMÉRICA
Se adoptó la ejecución primaria congelada documentada en el paquete del estudio.
Mixed: +0.0905% CRPS en desarrollo y +0.2205% en adicionales, con 11/29 y 4/8 cortes
favorables. La tabla y el texto usan esa misma fuente. La sensibilidad se presenta
por separado; no se mezcló su resultado con la ejecución primaria.

EDICIÓN Y TRAZABILIDAD
No editar a mano results_macros.tex ni tablas generadas. Si se adopta otra ejecución,
identificar y versionar el nuevo snapshot, generar de nuevo todas las salidas y documentar
qué resultados se conocían. Se mantienen resultados adversos y límites de información
con QR. El original recibido se conserva en provenance/draft_original.tex.

El título es de trabajo. Se mantuvo la lista de autores recibida. La referencia SMLC
se cita como manuscrito archivado; si tiene publicación formal, los autores deben
añadir sus datos bibliográficos definitivos. Una respuesta HTTP 403 automatizada de AEMO
se registra en provider_urls.json; se conservó su enlace oficial de procedencia archivado.
Antes de publicar datos o enviar a revista, corresponde revisar atribuciones, licencias,
autoría y las instrucciones editoriales. Esta carpeta no se publicó en un remoto.
