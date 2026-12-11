"""Press & Sport website editorial CMS — staging only, standard library."""
import argparse
import datetime as dt
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://pressandsport.it"
CATALOG = "editorial/catalog.json"
TEMPLATE = "articoli/una-foto-sportiva-utile-non-e-necessariamente-la-piu-spettacolare.html"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")

def esc(s):
    return html.escape(str(s), quote=True)

def validate(raw, today=None, for_release=False):
    limits = {"slug":120,"title":180,"description":320,"category":60,"author":100,
              "date":10,"body":60000,"cover":250,"cover_alt":250,"credit":250,"tags":250}
    a = {}
    for key, size in limits.items():
        value = raw.get(key, "")
        if not isinstance(value, str) or len(value) > size:
            raise ValueError("Campo non valido: " + key)
        a[key] = value.strip()
    for key in ("slug","title","description","category","author","date","body"):
        if not a[key]:
            raise ValueError("Campo obbligatorio: " + key)
    if not SLUG.fullmatch(a["slug"]):
        raise ValueError("Slug non valido: usa lettere minuscole, numeri e trattini.")
    date = dt.date.fromisoformat(a["date"])
    if date.isoformat() != a["date"]:
        raise ValueError("Data non ISO.")
    if for_release and date > (today or dt.date.today()):
        raise ValueError("Data futura: salva come bozza. Scheduler non attivo.")
    if a["cover"]:
        if not re.fullmatch(r"assets/[A-Za-z0-9_/-]+\.(?:jpg|jpeg|png|webp)", a["cover"], re.I) or ".." in a["cover"]:
            raise ValueError("La copertina deve essere un asset locale JPG/PNG/WebP.")
        if not a["cover_alt"] or not a["credit"]:
            raise ValueError("Copertina: alt text e credito obbligatori.")
    return a

def safe_url(url):
    try:
        p = urlsplit(url)
        return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password
    except ValueError:
        return False

def inline(s):
    # No raw HTML; only simple bold and explicit HTTPS source links.
    pattern = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)|\*\*([^*\n]+)\*\*")
    out, end = [], 0
    for m in pattern.finditer(s):
        out.append(esc(s[end:m.start()]))
        if m.group(3):
            out.append("<strong>"+esc(m.group(3))+"</strong>")
        elif safe_url(m.group(2)):
            out.append('<a href="'+esc(m.group(2))+'" rel="noopener noreferrer">'+esc(m.group(1))+"</a>")
        else:
            out.append(esc(m.group(0)))
        end = m.end()
    out.append(esc(s[end:]))
    return "".join(out)

def body_html(text):
    blocks = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.splitlines()
        if all(line.startswith("- ") for line in lines):
            blocks.append("<ul>"+"".join("<li>"+inline(line[2:])+"</li>" for line in lines)+"</ul>")
        else:
            for line in lines:
                if line.startswith("## "):
                    blocks.append("<h2>"+inline(line[3:])+"</h2>")
                elif line.startswith("### "):
                    blocks.append("<h3>"+inline(line[4:])+"</h3>")
                elif line.strip():
                    blocks.append("<p>"+inline(line)+"</p>")
    return "\n".join(blocks)

def replace_once(text, pattern, replacement):
    new, n = re.subn(pattern, lambda _:replacement, text, count=1, flags=re.S)
    if n != 1:
        raise ValueError("Template cambiato; nessun rilascio: " + pattern)
    return new

def page(a, template, number):
    url = BASE+"/articoli/"+a["slug"]+".html"
    image = BASE+"/"+(a["cover"] or "assets/press-sport-share.svg")
    title = esc(a["title"]+" — Press & Sport")
    d = esc(a["description"])
    schema = {"@context":"https://schema.org","@type":"Article",
              "headline":a["title"],"description":a["description"],
              "datePublished":a["date"],"dateModified":a["date"],"image":image,
              "mainEntityOfPage":url,"author":{"@type":"Person","name":a["author"]},
              "publisher":{"@type":"Organization","name":"Press & Sport","url":BASE}}
    ld = json.dumps(schema, ensure_ascii=False).replace("<",r"\u003c").replace("> ",r"\u003e ").replace("&",r"\u0026")
    head = f"""<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{d}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{esc(url)}"><link rel="icon" href="/assets/press-sport-logo.svg" type="image/svg+xml">
<meta property="og:type" content="article"><meta property="og:site_name" content="Press &amp; Sport">
<meta property="og:title" content="{title}"><meta property="og:description" content="{d}">
<meta property="og:url" content="{esc(url)}"><meta property="og:image" content="{esc(image)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{esc(image)}">
<meta property="article:published_time" content="{a['date']}"><meta property="article:section" content="{esc(a['category'])}">
<script type="application/ld+json">{ld}</script>
<link rel="stylesheet" href="../styles.css"></head>"""
    cover = ""
    if a["cover"]:
        cover = f'<figure><img style="max-width:100%;height:auto" src="../{esc(a["cover"])}" alt="{esc(a["cover_alt"])}"><figcaption>{esc(a["credit"])}</figcaption></figure>'
    article = f"""<article class="article-shell">
<a class="article-back" href="../index.html#articoli">← Torna agli articoli</a>
<p class="article-kicker">{esc(a['category'].upper())} · APPROFONDIMENTO #{number:02d}</p>
<h1>{esc(a['title'])}</h1><p class="article-deck">{d}</p>
<div class="article-meta">Press &amp; Sport · {a['date']} · A cura di {esc(a['author'])}</div>
{cover}<div class="article-body">{body_html(a['body'])}</div>
"""
    result = replace_once(template, r"<head>.*?</head>",head)
    return replace_once(result,r'<article class="article-shell">.*?(?=<div class="article-next">)',article)

def home(index, entries):
    ordered = sorted(entries,key=lambda a:(a["date"],a["number"]),reverse=True)
    latest = ordered[0]
    href = lambda a:"articoli/"+a["slug"]+".html"
    featured = f"""<section class="featured-article" id="articoli">
<p class="section-label">ULTIMO APPROFONDIMENTO · #{latest['number']:02d}</p>
<div class="featured-article-grid"><div><h2>{esc(latest['title'])}</h2><p>{esc(latest['description'])}</p></div>
<div class="featured-article-action"><span>{esc(latest['category'].upper())}</span>
<a class="button primary" href="{esc(href(latest))}">Leggi l'articolo</a></div></div></section>"""
    cards = []
    for a in ordered[1:]:
        cards.append(f"""<article><span class="article-number">#{a['number']:02d} · {esc(a['category'].upper())}</span>
<div><h3>{esc(a['title'])}</h3><p>{esc(a['description'])}</p></div>
<a class="button secondary" href="{esc(href(a))}">Leggi</a></article>""")
    archive = '<section class="article-archive" aria-label="Archivio articoli"><p class="section-label">ARCHIVIO</p><div class="article-list">'+"\n".join(cards)+"</div></section>"
    result = replace_once(index,r'<section class="featured-article" id="articoli">.*?</section>',featured)
    return replace_once(result,r'<section class="article-archive" aria-label="Archivio articoli">.*?</section>',archive)

def sitemap(xml, a):
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("",ns)
    root = ET.fromstring(xml)
    loc = BASE+"/articoli/"+a["slug"]+".html"
    if any(n.text == loc for n in root.findall(f".//{{{ns}}}loc")):
        raise ValueError("URL già presente nella sitemap.")
    node = ET.SubElement(root,f"{{{ns}}}url")
    for tag,val in (("loc",loc),("lastmod",a["date"]),("changefreq","monthly"),("priority","0.9")):
        ET.SubElement(node,f"{{{ns}}}{tag}").text = val
    for item in root.findall(f"{{{ns}}}url"):
        if item.findtext(f"{{{ns}}}loc")==BASE+"/":
            mod=item.find(f"{{{ns}}}lastmod")
            if mod is not None:
                mod.text=max(mod.text or "",a["date"])
    ET.indent(root,space="  ")
    return ET.tostring(root,encoding="unicode",xml_declaration=True)+"\n"

def plan(raw, root=ROOT, today=None):
    a=validate(raw,today,True)
    entries=json.loads((root/CATALOG).read_text(encoding="utf-8"))
    path="articoli/"+a["slug"]+".html"
    if (root/path).exists() or any(x["slug"]==a["slug"] for x in entries):
        raise ValueError("Slug già esistente; modifica articoli pubblicati non abilitata.")
    if a["cover"] and not (root/a["cover"]).is_file():
        raise ValueError("Asset copertina non trovato.")
    number=max(x["number"] for x in entries)+1
    entry={k:a[k] for k in ("slug","title","description","category","date","tags")}
    entry["number"]=number
    return {path:page(a,(root/TEMPLATE).read_text(encoding="utf-8"),number),
            "index.html":home((root/"index.html").read_text(encoding="utf-8"),entries+[entry]),
            "sitemap.xml":sitemap((root/"sitemap.xml").read_text(encoding="utf-8"),a),
            CATALOG:json.dumps(entries+[entry],ensure_ascii=False,indent=2)+"\n"}

def main():
    parser=argparse.ArgumentParser(description="Press & Sport Editorial CMS V1 — solo staging locale")
    parser.add_argument("draft",type=Path)
    parser.add_argument("--stage",action="store_true",help="Scrive i quattro file nel checkout locale, senza commit o push")
    parser.add_argument("--approve",action="store_true",help="Conferma esplicita per la scrittura locale")
    args=parser.parse_args()
    try:
        raw=json.loads(args.draft.read_text(encoding="utf-8-sig"))
        files=plan(raw)
        if args.stage and not args.approve:
            raise ValueError("Richiesta conferma --approve.")
        if args.stage:
            for name,content in files.items():
                target=ROOT/name
                tmp=target.with_name(target.name+".cms.tmp")
                tmp.write_text(content,encoding="utf-8")
                tmp.replace(target)
        print("PASS: "+("STAGING LOCALE" if args.stage else "VALIDAZIONE DRY RUN"))
        for name in files: print("PASS:",name)
        print("NO GIT PUSH / NO PUBBLICAZIONE / NO NEWSLETTER")
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print("FAIL:",exc)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
