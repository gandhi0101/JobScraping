#!/usr/bin/env python3
import argparse
import datetime as dt
import html
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0 Safari/537.36"

AREA_KEYWORDS = {
    "Software": [
        "desarroll", "developer", "programador", "frontend", "backend", "full stack",
        "fullstack", "software", "ingeniero de software", "devops", "sre", "microservicios",
        "api", "arquitecto", "arquitecta", "tech lead", "lider tecnico", "mobile", "android",
        "ios", "react", "angular", "vue", "node", "java", "python", "c#", "golang", "go",
        "ruby", "php", "dotnet", ".net", "typescript", "javascript", "kotlin", "swift",
    ],
    "Datos": [
        "data", "datos", "bi", "analytics", "analista de datos", "cientifico de datos",
        "machine learning", "ml", "ai", "ia", "big data",
    ],
    "Infraestructura": [
        "redes", "network", "infraestructura", "sistemas", "sysadmin", "administrador de sistemas",
        "cloud", "nube", "servidores",
    ],
    "Seguridad": [
        "seguridad", "ciber", "cyber", "infosec", "soc",
    ],
    "Soporte": [
        "soporte", "help desk", "mesa de ayuda", "tecnico", "tecnica", "field service",
        "servicio tecnico",
    ],
    "QA": [
        "qa", "quality", "pruebas", "testing",
    ],
    "Producto y Diseno": [
        "product", "producto", "ux", "ui", "diseno", "designer",
    ],
    "ERP/CRM": [
        "sap", "oracle", "salesforce", "crm", "erp",
    ],
    "Telecom": [
        "telecom", "telecomunicaciones",
    ],
}

TECH_FILTER_KEYWORDS = [
    "software", "desarroll", "developer", "programador", "programacion", "full stack", "fullstack",
    "frontend", "backend", "devops", "sre", "qa", "testing", "tdd", "ci/cd", "cicd",
    "javascript", "typescript", "python", "java", "c#", ".net", "dotnet", "node", "node.js",
    "react", "angular", "vue", "vue.js", "php", "laravel", "html", "css", "sql", "git", "github",
    "rest", "api", "apis", "agile", "scrum", "docker", "kubernetes", "aws", "azure", "google cloud",
    "gcp", "base de datos", "database", "firebase", "nosql", "mongodb", "postgres", "postgresql",
    "mysql", "microservicios", "arquitectura de software", "seguridad informatica", "blockchain",
    "machine learning", "inteligencia artificial", "ia", "ml", "poo", "orientada a objetos",
    "comunicacion efectiva", "trabajo en equipo", "resolucion de problemas", "liderazgo tecnico",
    "ingles tecnico", "dev", "devops", "cloud",
]


def normalize_text(text):
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return text


def slugify(text):
    text = normalize_text(text)
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"\s+", "-", text).strip("-")
    return text


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def extract_articles(html_text):
    return re.findall(r"<article[\s\S]*?</article>", html_text)


def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def parse_salary(salary_text):
    if not salary_text:
        return None
    txt = normalize_text(salary_text)
    if "convenir" in txt or "no especific" in txt or "a tratar" in txt:
        return None
    nums = re.findall(r"\d[\d.,]*", salary_text)
    if not nums:
        return None
    values = []
    for n in nums:
        if "," in n and "." in n:
            n = n.replace(",", "")
        else:
            n = n.replace(",", "")
        try:
            values.append(float(n))
        except ValueError:
            continue
    if not values:
        return None
    return sum(values) / len(values)

def parse_salary_candidates(texts):
    values = []
    for text in texts:
        value = parse_salary(text)
        if value:
            values.append((value, text))
    if not values:
        return None, ""
    value, text = max(values, key=lambda x: x[0])
    return value, text


def parse_article(article_html, base_url):
    title = ""
    url = ""
    company = ""
    location = ""
    salary_text = ""
    posted = ""

    m = re.search(r'<a class="js-o-link[^\"]*" href="([^"]+)">\s*([\s\S]*?)\s*</a>', article_html)
    if m:
        url = urllib.parse.urljoin(base_url, m.group(1))
        title = clean_text(m.group(2))

    m = re.search(r'<p class="dFlex vm_fx fs16 fc_base mt5">\s*([\s\S]*?)\s*</p>', article_html)
    if m:
        company = clean_text(m.group(1))

    m = re.search(r'<p class="fs16 fc_base mt5">\s*([\s\S]*?)\s*</p>', article_html)
    if m:
        location = clean_text(m.group(1))

    m = re.search(r'i_salary[^>]*></span>\s*([^<]+)', article_html)
    if m:
        salary_text = clean_text(m.group(1))

    m = re.search(r'<p class="fs13 fc_aux mt15">\s*([\s\S]*?)\s*</p>', article_html)
    if m:
        posted = clean_text(m.group(1))

    salary_value = parse_salary(salary_text)
    area = categorize_title(title)

    return {
        "title": title,
        "url": url,
        "company": company,
        "location": location,
        "salary_text": salary_text,
        "salary_value": salary_value,
        "posted": posted,
        "area": area,
        "description": "",
    }


def categorize_title(title):
    normalized = normalize_text(title)
    for area, keywords in AREA_KEYWORDS.items():
        for kw in keywords:
            if kw in normalized:
                return area
    return "Otros"


def build_search_url(base_url, query, location=None, page=1):
    q = slugify(query)
    if not q:
        raise ValueError("Query vacia")
    path = f"/trabajo-de-{q}"
    if location:
        loc = slugify(location)
        if loc:
            path = f"{path}-en-{loc}"
    url = urllib.parse.urljoin(base_url, path)
    if page > 1:
        url = f"{url}?p={page}"
    return url


def build_report(jobs, base_url, query, location, pages, min_salary):
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    total = len(jobs)
    areas = {}
    for job in jobs:
        area = job["area"]
        entry = areas.setdefault(area, {"count": 0, "salaries": []})
        entry["count"] += 1
        if job["salary_value"]:
            entry["salaries"].append(job["salary_value"])

    area_rows = []
    for area, data in areas.items():
        avg_salary = None
        if data["salaries"]:
            avg_salary = sum(data["salaries"]) / len(data["salaries"])
        area_rows.append({
            "area": area,
            "count": data["count"],
            "avg_salary": avg_salary,
        })

    area_rows.sort(key=lambda x: x["count"], reverse=True)
    max_count = area_rows[0]["count"] if area_rows else 0

    best_count_area = area_rows[0] if area_rows else None
    best_salary_area = None
    for row in sorted(area_rows, key=lambda x: (x["avg_salary"] or 0), reverse=True):
        if row["avg_salary"]:
            best_salary_area = row
            break

    jobs_sorted = sorted(
        [j for j in jobs if j["salary_value"]],
        key=lambda x: x["salary_value"],
        reverse=True,
    )
    top_jobs = jobs_sorted[:10]

    def fmt_currency(value):
        if value is None:
            return "-"
        return "$ {:,.0f}".format(value)

    title = "Reporte de puestos tecnologicos"
    if location:
        title += f" en {location}"

    html_parts = []
    html_parts.append("<!doctype html>")
    html_parts.append("<html lang=\"es\">")
    html_parts.append("<head>")
    html_parts.append("<meta charset=\"utf-8\" />")
    html_parts.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />")
    html_parts.append("<title>Reporte Computrabajo</title>")
    html_parts.append("<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\" />")
    html_parts.append("<link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin />")
    html_parts.append("<link href=\"https://fonts.googleapis.com/css2?family=Fraunces:wght@400;600;700&family=Space+Grotesk:wght@400;600&display=swap\" rel=\"stylesheet\" />")
    html_parts.append("""
<style>
:root {
  --bg: #f6f1ea;
  --ink: #1e1b16;
  --muted: #5a5248;
  --accent: #2a7b6b;
  --accent-2: #e07a3f;
  --card: #fffaf4;
  --shadow: 0 16px 40px rgba(30,27,22,0.12);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "Space Grotesk", sans-serif;
  color: var(--ink);
  background: radial-gradient(circle at 10% 10%, #f0e7d9 0%, #f6f1ea 45%, #f0f6f3 100%);
}
.header {
  padding: 48px 20px 24px;
  position: relative;
  overflow: hidden;
}
.header:before {
  content: "";
  position: absolute;
  top: -120px;
  right: -120px;
  width: 260px;
  height: 260px;
  background: linear-gradient(135deg, rgba(42,123,107,0.18), rgba(224,122,63,0.18));
  border-radius: 40% 60% 50% 50%;
  filter: blur(2px);
}
.container { max-width: 1100px; margin: 0 auto; padding: 0 20px 60px; }
.title {
  font-family: "Fraunces", serif;
  font-size: clamp(28px, 4vw, 44px);
  margin: 0 0 10px;
}
.subtitle { color: var(--muted); font-size: 15px; }
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 16px;
  margin-top: 24px;
}
.card {
  background: var(--card);
  padding: 18px;
  border-radius: 16px;
  box-shadow: var(--shadow);
  position: relative;
}
.card h3 { margin: 0 0 6px; font-size: 14px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.08em; }
.card .value { font-size: 24px; font-weight: 600; }
.section { margin-top: 36px; }
.section h2 {
  font-family: "Fraunces", serif;
  font-size: 26px;
  margin: 0 0 12px;
}
.areas {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 14px;
}
.area-row {
  padding: 16px;
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 8px 20px rgba(30,27,22,0.08);
}
.area-row .label { font-weight: 600; display: flex; justify-content: space-between; margin-bottom: 8px; }
.bar { height: 10px; border-radius: 999px; background: #ece2d5; overflow: hidden; }
.bar > span {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--accent), var(--accent-2));
  border-radius: 999px;
}
.table {
  width: 100%;
  border-collapse: collapse;
  background: #fff;
  border-radius: 14px;
  overflow: hidden;
  box-shadow: 0 8px 20px rgba(30,27,22,0.08);
}
.table th, .table td {
  padding: 12px 14px;
  border-bottom: 1px solid #eee4d9;
  text-align: left;
  font-size: 14px;
}
.table th { background: #f4ece1; font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; }
.jobs { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
.job {
  background: #fff;
  padding: 16px;
  border-radius: 14px;
  box-shadow: 0 10px 26px rgba(30,27,22,0.1);
}
.job a { color: var(--ink); text-decoration: none; font-weight: 600; }
.job .meta { color: var(--muted); font-size: 13px; margin-top: 6px; }
.badge {
  display: inline-block;
  margin-top: 8px;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(42,123,107,0.12);
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
}
.footer { margin-top: 40px; color: var(--muted); font-size: 13px; }
@media (max-width: 640px) {
  .header { padding-top: 32px; }
  .card .value { font-size: 20px; }
}
</style>
    """)
    html_parts.append("</head>")
    html_parts.append("<body>")
    html_parts.append("<header class=\"header\">")
    html_parts.append("<div class=\"container\">")
    html_parts.append(f"<h1 class=\"title\">{html.escape(title)}</h1>")
    html_parts.append(
        f"<div class=\"subtitle\">Fuente: {html.escape(base_url)} | Consulta: {html.escape(query)} | Paginas: {pages} | Minimo: ${min_salary:,.0f} | Fecha: {now}</div>"
    )
    html_parts.append("<div class=\"cards\">")
    html_parts.append(f"<div class=\"card\"><h3>Total de puestos</h3><div class=\"value\">{total}</div></div>")
    html_parts.append(f"<div class=\"card\"><h3>Areas detectadas</h3><div class=\"value\">{len(areas)}</div></div>")
    if best_count_area:
        html_parts.append(
            f"<div class=\"card\"><h3>Area con mas puestos</h3><div class=\"value\">{html.escape(best_count_area['area'])}</div></div>"
        )
    if best_salary_area:
        html_parts.append(
            f"<div class=\"card\"><h3>Mejor pago promedio</h3><div class=\"value\">{html.escape(best_salary_area['area'])}</div></div>"
        )
    html_parts.append("</div>")
    html_parts.append("</div>")
    html_parts.append("</header>")

    html_parts.append("<main class=\"container\">")
    html_parts.append("<section class=\"section\">")
    html_parts.append("<h2>Distribucion por area</h2>")
    html_parts.append("<div class=\"areas\">")
    for row in area_rows:
        width = int((row["count"] / max_count) * 100) if max_count else 0
        avg_salary = fmt_currency(row["avg_salary"]) if row["avg_salary"] else "-"
        html_parts.append(
            "<div class=\"area-row\">"
            f"<div class=\"label\"><span>{html.escape(row['area'])}</span><span>{row['count']} puestos</span></div>"
            f"<div class=\"bar\"><span style=\"width:{width}%\"></span></div>"
            f"<div class=\"meta\" style=\"margin-top:8px;color:var(--muted);font-size:12px;\">Salario promedio: {avg_salary}</div>"
            "</div>"
        )
    html_parts.append("</div>")
    html_parts.append("</section>")

    html_parts.append("<section class=\"section\">")
    html_parts.append("<h2>Resumen por area</h2>")
    html_parts.append("<table class=\"table\">")
    html_parts.append("<thead><tr><th>Area</th><th>Puestos</th><th>Salario promedio</th></tr></thead>")
    html_parts.append("<tbody>")
    for row in area_rows:
        html_parts.append(
            f"<tr><td>{html.escape(row['area'])}</td><td>{row['count']}</td><td>{fmt_currency(row['avg_salary'])}</td></tr>"
        )
    html_parts.append("</tbody></table>")
    html_parts.append("</section>")

    if top_jobs:
        html_parts.append("<section class=\"section\">")
        html_parts.append("<h2>Top 10 mejor pagados (segun salario publicado)</h2>")
        html_parts.append("<div class=\"jobs\">")
        for job in top_jobs:
            html_parts.append(
                "<div class=\"job\">"
                f"<a href=\"{html.escape(job['url'])}\" target=\"_blank\" rel=\"noopener\">{html.escape(job['title'])}</a>"
                f"<div class=\"meta\">{html.escape(job['company'])} · {html.escape(job['location'])}</div>"
                f"<div class=\"badge\">{html.escape(job['area'])}</div>"
                f"<div class=\"meta\">{html.escape(job['salary_text'])}</div>"
                "</div>"
            )
        html_parts.append("</div>")
        html_parts.append("</section>")

    html_parts.append("<div class=\"footer\">Datos obtenidos desde Computrabajo. Respeta los terminos del sitio.</div>")
    html_parts.append("</main>")
    html_parts.append("</body></html>")

    return "\n".join(html_parts)


def main():
    parser = argparse.ArgumentParser(description="Scraper simple de Computrabajo")
    parser.add_argument("--base-url", default="https://mx.computrabajo.com", help="Base URL del pais, ej: https://mx.computrabajo.com")
    parser.add_argument("--query", default="software", help="Consulta o palabra clave")
    parser.add_argument("--location", default="", help="Ubicacion (opcional)")
    parser.add_argument("--pages", type=int, default=3, help="Numero de paginas a scrapear")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay entre paginas en segundos")
    parser.add_argument("--out-dir", default="output", help="Directorio de salida")
    parser.add_argument("--no-filter", action="store_true", help="No filtrar por roles tech")
    parser.add_argument("--min-salary", type=float, default=25000, help="Salario minimo mensual para considerar")
    parser.add_argument("--no-details", action="store_true", help="No consultar detalles de la oferta")
    args = parser.parse_args()

    filter_keywords = None if args.no_filter else [normalize_text(k) for k in TECH_FILTER_KEYWORDS]
    jobs = []
    for page in range(1, args.pages + 1):
        url = build_search_url(args.base_url, args.query, args.location, page)
        print(f"Descargando: {url}")
        html_text = fetch(url)
        articles = extract_articles(html_text)
        for art in articles:
            job = parse_article(art, args.base_url)
            if job and job["title"]:
                jobs.append(job)
        time.sleep(args.delay)

    if not jobs:
        print("No se encontraron resultados. Revisa la URL base o la consulta.")
        return

    if not args.no_details:
        for job in jobs:
            if not job.get("url"):
                continue
            try:
                detail_html = fetch(job["url"])
            except Exception:
                continue

            description_text = clean_text(" ".join(re.findall(r"<p class=\"mbB\">([\\s\\S]*?)</p>", detail_html)))
            job["description"] = description_text

            tags = re.findall(r"<span class=\"tag base mb10\">([\\s\\S]*?)</span>", detail_html)
            tag_texts = [clean_text(t) for t in tags if "$" in t]
            currency_snippets = re.findall(r"\$\s*[\d.,]+(?:\s*-\s*\$?\s*[\d.,]+)?", detail_html)
            detail_salary_value, detail_salary_text = parse_salary_candidates(tag_texts + currency_snippets)

            job["salary_value"] = max(filter(None, [job["salary_value"], detail_salary_value]), default=None)
            if detail_salary_text:
                job["salary_text"] = detail_salary_text

    if filter_keywords:
        filtered = []
        for job in jobs:
            text = normalize_text(" ".join([job.get("title", ""), job.get("description", "")]))
            if any(kw in text for kw in filter_keywords):
                filtered.append(job)
        jobs = filtered

    if args.min_salary:
        jobs = [job for job in jobs if job.get("salary_value") and job["salary_value"] >= args.min_salary]

    if not jobs:
        print("No se encontraron resultados despues de filtrar por roles tech y salario minimo.")
        return

    out_dir = args.out_dir
    report_html = build_report(jobs, args.base_url, args.query, args.location, args.pages, args.min_salary)

    import os
    os.makedirs(out_dir, exist_ok=True)
    report_path = os.path.join(out_dir, "report.html")
    jobs_path = os.path.join(out_dir, "jobs.json")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_html)

    with open(jobs_path, "w", encoding="utf-8") as f:
        json.dump(jobs, f, ensure_ascii=False, indent=2)

    print(f"Reporte generado: {report_path}")
    print(f"Datos guardados: {jobs_path}")


if __name__ == "__main__":
    main()
