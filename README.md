# Scraper de Computrabajo (tecnologia)

Script en Python (solo stdlib) para scrapear ofertas de Computrabajo y generar un reporte HTML bonito con resumen de areas y salarios.

## Uso rapido

```bash
python scrape_computrabajo.py --query "software" --pages 3
```

## Parametros utiles

- `--base-url`: URL base del pais. Ejemplos:
  - Mexico: `https://mx.computrabajo.com`
  - Peru: `https://pe.computrabajo.com`
  - Colombia: `https://co.computrabajo.com`
- `--query`: palabra clave o consulta (ej: `software`, `devops`, `backend`).
- `--location`: filtra por ubicacion (ej: `ciudad de mexico`, `bogota`).
- `--pages`: cantidad de paginas a descargar.
- `--delay`: pausa entre paginas para no saturar.
- `--out-dir`: carpeta de salida.
- `--no-filter`: desactiva el filtro para roles tech (por defecto filtra titulos y descripcion).
- `--min-salary`: salario minimo mensual para considerar (default: 25000).
- `--no-details`: no consulta el detalle de cada oferta (menos preciso para salarios y keywords).

Ejemplo con ubicacion:

```bash
python scrape_computrabajo.py --base-url https://mx.computrabajo.com --query "desarrollador" --location "ciudad de mexico" --pages 5
```

## Salida

- `output/report.html`: reporte visual.
- `output/jobs.json`: datos crudos.

## Nota

Respeta los terminos de uso del sitio y evita scrapear en exceso.
