"""The page a person sees when they open the service's address in a browser."""

from __future__ import annotations

from html import escape

REPO_URL = "https://github.com/mal161/soma-OCR"

# Tokens from DESIGN.md. System fonts on purpose: a self-hosted service should not call out to a font CDN.
_STYLE = """
:root{--ink:#1C2420;--paper:#F6F7F4;--surface:#FFFFFF;--muted:#55605A;--rule:#DDE2DC;--mark:#F2C230;
--code-bg:#1C2420;--code-ink:#ECEFEA;color-scheme:light dark}
@media (prefers-color-scheme:dark){:root{--ink:#ECEFEA;--paper:#141A17;--surface:#1C2420;--muted:#A9B3AD;--rule:#2E3833;--code-bg:#0E1210}}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 ui-sans-serif,system-ui,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:720px;margin:0 auto;padding:48px 16px 64px}
header{padding-bottom:32px;border-bottom:1px solid var(--rule)}
header img{display:block;height:40px;width:auto}
h1{font-size:30px;line-height:1.2;margin:32px 0 12px;font-weight:700}
h1 mark{background:var(--mark);color:#1C2420;padding:0 6px;border-radius:2px;-webkit-box-decoration-break:clone;box-decoration-break:clone}
h2{font-size:18px;margin:32px 0 8px}
p{margin:0 0 16px;max-width:65ch}
.lede{color:var(--muted);font-size:18px}
pre{background:var(--code-bg);color:var(--code-ink);padding:16px;border-radius:8px;overflow-x:auto;font:14px/1.6 ui-monospace,"Cascadia Mono",Menlo,Consolas,monospace;margin:0 0 16px}
code{font-family:ui-monospace,"Cascadia Mono",Menlo,Consolas,monospace;font-size:14px}
dl{display:grid;grid-template-columns:max-content 1fr;gap:8px 24px;margin:0}
dt{color:var(--muted)}dd{margin:0}
nav{display:flex;flex-wrap:wrap;gap:12px 24px;margin-top:24px}
a{color:var(--ink);text-underline-offset:3px;text-decoration-thickness:1px}
a:hover{text-decoration-thickness:2px}
a:focus-visible{outline:2px solid var(--mark);outline-offset:3px;border-radius:2px}
.primary{display:inline-block;background:var(--ink);color:var(--paper);padding:10px 16px;border-radius:6px;text-decoration:none;font-weight:600}
.primary:hover{opacity:.9}
footer{margin-top:48px;padding-top:16px;border-top:1px solid var(--rule);color:var(--muted);font-size:14px}
"""


def home_page(version: str, engine: str, languages: list[str], default_languages: str) -> str:
    langs = ", ".join(escape(l) for l in languages)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>soma-OCR</title>
<meta name="description" content="An open-source OCR API: send a scanned PDF or photo, get its text back.">
<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
<style>{_STYLE}</style>
</head>
<body>
<main>
<header>
<picture>
<source srcset="/static/logo-dark.svg" media="(prefers-color-scheme: dark)">
<img src="/static/logo.svg" alt="soma-OCR" width="262" height="48">
</picture>
</header>
<h1>Read the text in <mark>scanned documents</mark>.</h1>
<p class="lede">Send a scanned PDF or a photo of a page and get its text back, page by page, with a confidence score. Nothing is stored. <em>Soma</em> is Swahili for “read”.</p>
<nav><a class="primary" href="/docs">Open the API docs</a><a href="{REPO_URL}">Source code and self-hosting guide</a></nav>

<h2>Try it</h2>
<pre>curl -H "Authorization: Bearer YOUR_KEY" \\
     -F "file=@scan.pdf" \\
     -F "languages={escape(default_languages)}" \\
     <span id="origin">https://this-server</span>/v1/ocr</pre>
<p>Keys are issued by whoever runs this instance.</p>

<h2>This instance</h2>
<dl>
<dt>Engine</dt><dd>{escape(engine)}</dd>
<dt>Languages</dt><dd><code>{langs}</code></dd>
<dt>Accepts</dt><dd>PDF, JPEG and PNG</dd>
</dl>

<footer>soma-OCR {escape(version)} · open source under Apache-2.0 · <a href="/health">Health</a></footer>
</main>
<script>document.getElementById("origin").textContent=location.origin</script>
</body>
</html>"""
