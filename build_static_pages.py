#!/usr/bin/env python3
"""Build static recipe pages + sitemap + robots for diabetesfriendlyeats.com.

Source of truth: recipes-data.json (extracted from the site's RECIPES array)
and the Recipe JSON-LD @graph already in deploy/index.html.
Outputs (all under deploy/):
  recipes/<id>.html  - one static page per recipe, with its own JSON-LD
  sitemap.xml        - homepage + 48 recipe pages
  robots.txt         - allow all + sitemap pointer
Also adds a "url" field to each recipe in the homepage @graph (in place).
Re-run any time the recipe data changes.
"""
import json
import os
import re
import html
from urllib.parse import quote

BASE = os.path.dirname(os.path.abspath(__file__))
DEPLOY = os.path.join(BASE, "deploy")
SITE = "https://diabetesfriendlyeats.com"
DISCLAIMER = ("General information only — not medical advice. Talk to your "
              "clinician or a registered dietitian about your own eating plan.")
CATS = {
    "cat-dinner": "Diabetic Dinner Recipes",
    "cat-breakfast": "Diabetic Breakfast Ideas",
    "cat-lowcarb": "Low Carb Meals for Diabetics",
    "cat-slowcooker": "Diabetic Slow Cooker Recipes",
    "cat-airfryer": "Diabetic Air Fryer Recipes",
    "cat-snacks": "Diabetic Snacks",
    "cat-desserts": "Diabetic Desserts",
    "cat-mealprep": "Diabetic Meal Prep",
}

with open(os.path.join(BASE, "recipes-data.json"), encoding="utf-8") as f:
    RECIPES = json.load(f)

INDEX = os.path.join(DEPLOY, "index.html")
with open(INDEX, encoding="utf-8") as f:
    index_html = f.read()

# --- homepage JSON-LD graph, keyed by recipe name ---------------------------
m = re.search(r'<script type="application/ld\+json">(.*?)</script>',
              index_html, re.S)
assert m, "JSON-LD block not found in index.html"
graph = json.loads(m.group(1))["@graph"]
ld_by_name = {r["name"]: r for r in graph}
assert len(ld_by_name) == 48, f"expected 32 recipes in graph, got {len(ld_by_name)}"

CSS = """
:root{--green:#1E4D2B;--green-2:#2A6B3C;--green-soft:#E7F0E4;--cream:#FBF3E3;
--cream-2:#FFFDF7;--paper:#FFFDF7;--gold:#C49A3F;--gold-soft:#F3E5C3;
--gold-text:#7A5B14;--ink:#22301F;--ink-soft:#55614F;--line:#E3D9C2}
@media (prefers-color-scheme:dark){:root{--green:#7FBF8E;--green-2:#9AD3A6;
--green-soft:#1E3325;--cream:#17251B;--cream-2:#1C2E21;--paper:#1C2E21;
--gold:#D9B45F;--gold-soft:#3A3320;--gold-text:#D9B45F;--ink:#EDF3E6;
--ink-soft:#B9C6B0;--line:#33473A}}
*{box-sizing:border-box}
body{margin:0;background:var(--cream);color:var(--ink);
font-family:"Source Sans 3",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
font-size:17px;line-height:1.6}
a{color:var(--green-2)}
header.site{position:sticky;top:0;z-index:50;background:var(--cream-2);
border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:12px;text-decoration:none;
color:var(--ink);max-width:760px;margin:0 auto;padding:12px 20px}
.brand img{width:46px;height:46px;border-radius:50%;object-fit:cover;
border:2px solid var(--gold)}
.brand .name{font-family:Lora,Georgia,serif;font-weight:700;font-size:1.15rem;
line-height:1.1;color:var(--green)}
.brand .tag{font-size:.78rem;color:var(--ink-soft)}
main{max-width:760px;margin:0 auto;padding:28px 20px 60px}
.crumb{font-size:.9rem;color:var(--ink-soft);margin:0 0 10px}
.crumb a{text-decoration:none;font-weight:600}
h1{font-family:Lora,Georgia,serif;color:var(--green);font-size:2.1rem;
line-height:1.2;margin:0 0 8px}
.lede{color:var(--ink-soft);font-size:1.1rem;margin:0 0 18px}
.meta{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px}
.meta span{background:var(--green-soft);border-radius:999px;
padding:6px 14px;font-weight:600;font-size:.92rem}
.meta span.carbs{background:var(--gold-soft);color:var(--gold-text)}
.hero{width:100%;border-radius:14px;margin:0 0 20px}
h2{font-family:Lora,Georgia,serif;color:var(--green);font-size:1.45rem;
margin:28px 0 10px}
ul,ol{padding-left:24px}
li{margin:6px 0}
.nut{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:12px 0}
.nut div{background:var(--green-soft);border-radius:10px;padding:10px 6px;
text-align:center}
.nut b{display:block;font-size:1.15rem}
.nut span{font-size:.82rem;color:var(--ink-soft)}
.est{font-size:.92rem;color:var(--ink-soft)}
.disc{background:var(--gold-soft);border-radius:12px;padding:14px 18px;
margin-top:24px;font-size:.95rem;color:#6B5312}
@media (prefers-color-scheme:dark){.disc{color:#EBD28A}}
.share{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:26px 0}
.share a{display:inline-block;background:var(--green);color:#fff;
text-decoration:none;font-weight:700;border-radius:999px;padding:9px 18px}
.share a.fb{background:#1877F2}
.related{border-top:1px solid var(--line);margin-top:34px;padding-top:8px}
.related ul{list-style:none;padding:0}
.related li{margin:10px 0}
.related a{font-weight:700;text-decoration:none}
footer.site{border-top:1px solid var(--line);padding:22px 20px 40px;
text-align:center;color:var(--ink-soft);font-size:.92rem}
footer.site a{font-weight:600}
"""

def page_html(r, ld, related):
    e = html.escape
    url = f"{SITE}/recipes/{r['id']}.html"
    img = f"{SITE}/{r['img']}" if r.get("img") else f"{SITE}/assets/hero.webp"
    img_tag = ""
    if r.get("img"):
        img_tag = (f'<img class="hero" src="/{e(r["img"])}" width="1920" '
                   f'height="1280" alt="{e(r.get("imgAlt") or r["title"])}" />')
    n = r["nutrition"]
    ing = "".join(f"<li>{e(x)}</li>" for x in r["ingredients"])
    steps = "".join(f"<li>{e(x)}</li>" for x in r["steps"])
    rel = "".join(
        f'<li><a href="/recipes/{o["id"]}.html">{e(o["title"])}</a> '
        f'— {e(o["carbs"])} / serving</li>' for o in related)
    share_pin = ("https://pinterest.com/pin/create/button/?url="
                 + quote(url, safe="") + "&media=" + quote(img, safe="")
                 + "&description=" + quote(r["title"] + " — Diabetes Friendly Eats", safe=""))
    share_fb = "https://www.facebook.com/sharer/sharer.php?u=" + quote(url, safe="")
    ld_page = dict(ld)
    ld_page["@id"] = url
    ld_page["url"] = url
    ld_page["author"] = {"@type": "Organization", "name": "Diabetes Friendly Eats"}
    if r.get("img"): ld_page["image"] = f"{SITE}/{r['img']}"
    ld_page["dateModified"] = "2026-12-27"
    ld_json = json.dumps({"@context": "https://schema.org", "@graph": [ld_page]},
                         indent=2, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{e(r["title"])} (Low-Carb, Blood-Sugar Friendly) | Diabetes Friendly Eats</title>
<meta name="description" content="{e(r["desc"])}" />
<link rel="canonical" href="{url}" />
<meta property="og:type" content="article" />
<meta property="og:title" content="{e(r["title"])} | Diabetes Friendly Eats" />
<meta property="og:description" content="{e(r["desc"])}" />
<meta property="og:url" content="{url}" />
<meta property="og:image" content="{img}" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="{e(r["title"])} | Diabetes Friendly Eats" />
<meta name="twitter:description" content="{e(r["desc"])}" />
<meta name="twitter:image" content="{img}" />
<script type="application/ld+json">
{ld_json}
</script>
<style>{CSS}</style>
</head>
<body>
<header class="site"><a class="brand" href="/"><img src="/assets/logo.webp" width="46" height="46" alt="Diabetes Friendly Eats logo" /><span><span class="name">Diabetes Friendly Eats</span><br /><span class="tag">Blood-sugar-friendly recipes you'll actually love</span></span></a><nav class="main" aria-label="Main" style="margin-left:auto;display:flex;gap:14px;flex-wrap:wrap"><a href="/">Home</a><a href="/#recipes">Recipes</a><a href="/#mealplan">Meal Plan</a><a href="/#shop">Shop</a><a href="/about.html">About</a><a href="/contact.html">Contact</a></nav></header>
<main>
<p class="crumb"><a href="/">All recipes</a> › <a href="/#{r["cat"]}">{e(CATS[r["cat"]])}</a></p>
<h1>{e(r["title"])}</h1>
<p class="lede">{e(r["desc"])}</p>
<p class="est">Diabetes Friendly Eats · Updated December 27, 2026</p>
<div class="meta"><span>Prep {e(r["prep"])}</span><span>Cook {e(r["cook"])}</span><span>{e(r["serves"])}</span><span class="carbs">{e(r["carbs"])} / serving</span></div>
{img_tag}
<h2>Ingredients</h2>
<ul>{ing}</ul>
<h2>Steps</h2>
<ol>{steps}</ol>
<h2>Nutrition</h2>
<div class="nut"><div><b>{e(n["cal"])}</b><span>Calories</span></div><div><b>{e(n["carbs"])}</b><span>Carbs</span></div><div><b>{e(n["fiber"])}</b><span>Fiber</span></div><div><b>{e(n["protein"])}</b><span>Protein</span></div><div><b>{e(n["fat"])}</b><span>Fat</span></div></div>
<p class="est">{e(r["nutNote"])}.</p>
<div class="disc">{e(DISCLAIMER)}</div>
<div class="share"><span>Share this recipe:</span><a href="{share_pin}" target="_blank" rel="noopener">Pinterest</a><a class="fb" href="{share_fb}" target="_blank" rel="noopener">Facebook</a></div>
<div class="related"><h2>More {e(CATS[r["cat"]])}</h2><ul>{rel}</ul><p><a href="/">← Browse all recipes</a></p></div>
</main>
<footer class="site"><p>{e(DISCLAIMER)}</p><p><a href="/">Diabetes Friendly Eats</a> · <a href="https://app.diabetesfriendlyeats.com/">Meal Plan App</a> · <a href="mailto:hello@diabetesfriendlyeats.com">hello@diabetesfriendlyeats.com</a> · <a href="/#recipes">Recipes</a> · <a href="/about.html">About</a> · <a href="/contact.html">Contact</a> · <a href="/privacy.html">Privacy Policy</a></p></footer>
</body>
</html>
"""

# --- generate recipe pages --------------------------------------------------
out_dir = os.path.join(DEPLOY, "recipes")
os.makedirs(out_dir, exist_ok=True)
by_cat = {}
for r in RECIPES:
    by_cat.setdefault(r["cat"], []).append(r)

written = []
for r in RECIPES:
    ld = ld_by_name.get(r["title"])
    assert ld, f"no JSON-LD for {r['title']}"
    related = [o for o in by_cat[r["cat"]] if o["id"] != r["id"]][:3]
    path = os.path.join(out_dir, r["id"] + ".html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page_html(r, ld, related))
    written.append(r["id"])
print(f"wrote {len(written)} recipe pages")

# --- sitemap + robots -------------------------------------------------------
urls = [f"{SITE}/", f"{SITE}/about.html", f"{SITE}/contact.html", f"{SITE}/privacy.html"] + [f"{SITE}/recipes/{i}.html" for i in written]
sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
for u in urls:
    sitemap += (f"  <url><loc>{u}</loc><lastmod>2026-12-27</lastmod>"
                f"<changefreq>monthly</changefreq></url>\n")
sitemap += "</urlset>\n"
with open(os.path.join(DEPLOY, "sitemap.xml"), "w", encoding="utf-8") as f:
    f.write(sitemap)
with open(os.path.join(DEPLOY, "robots.txt"), "w", encoding="utf-8") as f:
    f.write("User-agent: *\nAllow: /\n\n"
            f"Sitemap: {SITE}/sitemap.xml\n")
print("wrote sitemap.xml + robots.txt")

# --- add "url" to each recipe in the homepage @graph ------------------------
block = m.group(1)
new_block = block
count = 0
for r in RECIPES:
    name_json = json.dumps(r["title"], ensure_ascii=False)
    needle = f'"name": {name_json},'
    url_line = (f'"name": {name_json},\n      "url": '
                f'"{SITE}/recipes/{r["id"]}.html",')
    if url_line in new_block:
        count += 1
        continue  # already added on an earlier run
    assert needle in new_block, f"name not found in JSON-LD block: {r['title']}"
    new_block = new_block.replace(needle, url_line, 1)
    count += 1
assert count == 48
new_index = index_html.replace(block, new_block, 1)
with open(INDEX, "w", encoding="utf-8") as f:
    f.write(new_index)
print(f"added url to {count} recipes in homepage JSON-LD")
