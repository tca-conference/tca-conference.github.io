#!/usr/bin/env python3
"""Static site generator for the TCA series website.

Reads data/series.yml and data/editions/*.yml and writes the site to ./public.
No third-party requests, no inline scripts, no inline styles (CSP: self only).
Run:  python3 -I build.py
"""
import datetime
import hashlib
import html
import re
import shutil
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "public"
SERIES = yaml.safe_load((ROOT / "data" / "series.yml").read_text(encoding="utf-8"))
EDITIONS = sorted(
    (yaml.safe_load(p.read_text(encoding="utf-8")) for p in (ROOT / "data" / "editions").glob("*.yml")),
    key=lambda e: e["year"],
)
BY_YEAR = {e["year"]: e for e in EDITIONS}
BASE = SERIES["base_url"]
# Changes whenever the stylesheet changes, so that browsers do not reuse an old copy.
CSS_VERSION = hashlib.sha256((ROOT / "assets" / "style.css").read_bytes()).hexdigest()[:10]
NEXT = next(e for e in EDITIONS if e.get("upcoming")); TT = lambda ed: f"TCA {ed['year']}" + (f" & {ed['colocated']}" if ed.get("colocated") else "")

CSP = ("default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

esc = html.escape
pages = []  # list of URL paths, for the sitemap


def e(s):
    return esc(str(s), quote=True)


def email(user, domain, label=None):
    """Address assembled by assets/site.js; never written in plain text in the HTML."""
    shown = label or f"{user} [at] {domain.replace('.', ' [dot] ')}"
    return (f'<a class="email" href="/contact/" data-u="{e(user)}" data-d="{e(domain)}">{e(shown)}</a>')


def has_speakers(ed):
    return bool(ed.get("speakers") or ed.get("sessions"))


def invited_list(ed):
    """All invited speakers: the edition's own list, or its plenary speakers plus
    the thematic-session speakers announced so far (session_speakers)."""
    if ed.get("invited"):
        return ed["invited"]
    if not ed.get("invited_title"):
        return []
    seen, rows = set(), []
    for name, aff in ed.get("speakers", []) + (ed.get("session_speakers") or []):
        if name not in seen:
            seen.add(name)
            rows.append([name, aff])
    return sorted(rows, key=lambda r: r[0].replace("(TBC)", "").split()[-1].casefold())


def edition_menu(ed):
    y = ed["year"]
    items = [(f"/{y}/", "Overview", "overview")]
    if has_speakers(ed):
        items.append((f"/{y}/speakers/", "Speakers &amp; sessions", "speakers"))
    if invited_list(ed):
        items.append((f"/{y}/invited-speakers/", "Invited speakers", "invited"))
    if ed.get("contributed"):
        items.append((f"/{y}/contributed-talks/", "Contributed talks", "contributed"))
    if ed.get("registration"):
        items.append((f"/{y}/registration/", "Registration", "registration"))
    if ed.get("venue_page"):
        items.append((f"/{y}/venue/", "Venue", "venue"))
    if ed.get("committees"):
        items.append((f"/{y}/committees/", "Committees", "committees"))
    if ed.get("special_issue"):
        items.append((f"/{y}/special-issue/", "Special issue", "special"))
    return items


def layout(path, title, description, body, nav_current="", sub_nav="", lang="en"):
    pages.append(path)
    nav = [("/" + NEXT["year"].__str__() + "/", e(TT(NEXT)), "next"),
           ("/editions/", "Editions", "editions"),
           ("/about/", "About", "about"),
           ("/special-issues/", "Special issues", "special"),
           ("/contact/", "Contact", "contact")]
    nav_html = "".join(
        f'<li><a href="{h}"{" aria-current=\"page\"" if k == nav_current else ""}>{l}</a></li>' for h, l, k in nav)
    full_title = title if title == SERIES["name"] else f"{title} · {SERIES['name']}"
    year = datetime.date.today().year
    updated = datetime.date.today().isoformat()
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{e(CSP)}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{e(full_title)}</title>
<meta name="description" content="{e(description)}">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{BASE}{path}">
<link rel="canonical" href="{BASE}{path}">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/style.css?v={CSS_VERSION}">
<script src="/assets/site.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
<div class="wrap bar">
<a class="brand" href="/"><span class="brand-mark">TCA</span><span class="brand-text">Conference on Theoretical and Computational Algebra</span></a>
<nav aria-label="Main"><ul class="nav">{nav_html}</ul></nav>
</div>
</header>
<main id="main" class="wrap">
{sub_nav}{body}
</main>
<footer class="site-footer">
<div class="wrap">
<p class="notice"><strong>Beware of scams.</strong> {e(SERIES['scam_notice'])} <a href="/official-communications/">What the organisers send</a></p>
<p class="small">© 2023–{year} TCA organisers · Last updated {updated} · <a href="/official-communications/">Official communications</a> · <a href="/contact/">Contact</a></p>
</div>
</footer>
</body>
</html>
"""


def edition_layout(ed, key, slug, title, description, inner):
    y = ed["year"]
    sub = "".join(
        f'<li><a href="{h}"{" aria-current=\"page\"" if k == key else ""}>{l}</a></li>'
        for h, l, k in edition_menu(ed))
    head = (f'<div class="ed-head"><p class="eyebrow"><a href="/editions/">Editions</a> / {y}</p>'
            f'<h1>{e(TT(ed))} · {e(ed["city"])}</h1></div>'
            f'<nav aria-label="Edition {y}" class="subnav"><ul>{sub}</ul></nav>')
    path = f"/{y}/" + (f"{slug}/" if slug else "")
    return layout(path, f"{TT(ed)} {title}".strip(), description, f"{head}{inner}", nav_current="next" if ed.get("upcoming") else "editions")


def write(path, content):
    target = OUT / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def people_list(rows):
    items = []
    for name, aff in rows:
        aff_html = f'<span class="aff">{e(aff)}</span>' if aff else ""
        items.append(f"<li><span class=\"nm\">{e(name)}</span> {aff_html}</li>")
    return '<ul class="people">' + "".join(items) + "</ul>"


def portrait_list(year, rows):
    """Speakers with a round portrait: assets/speakers/YEAR/first-last.jpg if the
    file exists (sent or approved by the speaker), otherwise the initials."""
    items = []
    for name, aff in rows:
        words = name.replace("(TBC)", "").split()
        ascii_name = unicodedata.normalize("NFKD", " ".join(words)).encode("ascii", "ignore").decode()
        file = f"speakers/{year}/{'-'.join(ascii_name.lower().split())}.jpg"
        if (ROOT / "assets" / file).is_file():
            v = hashlib.sha256((ROOT / "assets" / file).read_bytes()).hexdigest()[:10]
            pic = f'<img class="av" src="/assets/{e(file)}?v={v}" alt="" width="96" height="96" loading="lazy">'
        else:
            pic = f'<span class="av" aria-hidden="true">{e(words[0][0] + words[-1][0])}</span>'
        items.append(f'<li>{pic}<span class="nm">{e(name)}</span> <span class="aff">{e(aff)}</span></li>')
    return '<ul class="portraits">' + "".join(items) + "</ul>"


# ---------------------------------------------------------------- edition pages
def overview(ed):
    y = ed["year"]
    rows = []
    rows.append(("Dates", e(ed["dates"]) if ed.get("dates") else "To be announced"))
    rows.append(("Venue", e(ed["venue"])))
    if ed.get("host"):
        rows.append(("Host", e(ed["host"])))

    rows.append(("In tribute to", e(ed["tribute"])))
    if ed.get("theme"):
        rows.append(("Theme", e(ed["theme"])))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    body = f'<dl class="facts">{dl}</dl>'
    if ed.get("upcoming") and ed.get("intro"):
        body += f"<p>{e(ed['intro'])}</p>"
        if ed.get("important_dates"):
            lis = "".join(f"<li><b>{e(d)}</b>{e(t)}</li>" for d, t in ed["important_dates"])
            body += f'<h2>Important dates</h2><ul class="dates">{lis}</ul>'
        links = []
        if ed.get("registration"):
            links.append(f'<a class="button" href="/{y}/registration/">Registration</a>')
        if ed.get("contributed"):
            links.append(f'<a class="button" href="/{y}/contributed-talks/">Contributed talks</a>')
        if links:
            body += f'<p class="actions">{" ".join(links)}</p>'
        body += f'<p class="small">Questions about the conference: {email("info", "tca-conference.org")}.</p>'
    elif ed.get("upcoming"):
        body += ('<div class="callout"><p>The programme, plenary speakers, thematic sessions and registration '
                 'will be announced on this page. Please check back here for updates.</p></div>')
        body += f'<p class="small">Questions about the conference: {email("info", "tca-conference.org")}.</p>'
    else:
        items = "".join(f"<li>{e(f)}</li>" for f in ed.get("facts", []))
        if items:
            body += f"<h2>Highlights of TCA {y}</h2><ul class=\"plain\">{items}</ul>"
        body += (f'<p class="archive">The programme, abstracts and participant list of this edition are kept on its '
                 f'<a href="{e(ed["archive_url"])}" rel="noopener">original site</a>.</p>' f'<p>Join us at <a href="/{NEXT["year"]}/">{e(TT(NEXT))}</a> in {e(NEXT["city"])}, {e(NEXT["dates"])}.</p>')
    desc = f"{TT(ed)}, {ed['city']}: " + (ed["dates"] if ed.get("dates") else "dates to be announced") + "."
    return edition_layout(ed, "overview", "", "", desc, body)


def speakers_page(ed):
    y = ed["year"]
    body = ""
    if ed.get("speakers"):
        listing = portrait_list(y, ed["speakers"]) if ed.get("portraits") else people_list(ed["speakers"])
        body += f"<h2>{e(ed['speakers_title'])}</h2>" + listing
        if ed.get("speakers_note"):
            body += f'<p class="small">{e(ed["speakers_note"])}</p>'
    if ed.get("sessions"):
        rows = "".join(f"<tr><td>{e(t)}</td><td>{e(c)}</td></tr>" for t, c in ed["sessions"])
        body += (f"<h2>{e(ed['sessions_title'])}</h2><div class=\"scroll\"><table><thead><tr><th scope=\"col\">Session</th>"
                 f"<th scope=\"col\">Chair(s)</th></tr></thead><tbody>{rows}</tbody></table></div>")
        if ed.get("sessions_note"):
            body += f'<p class="small">{e(ed["sessions_note"])}</p>'
    return edition_layout(ed, "speakers", "speakers", "speakers and sessions",
                          f"Speakers and sessions of TCA {y}.", body)


def invited_page(ed):
    verb = "give" if ed.get("upcoming") else "gave"
    body = (f"<h2>{e(ed['invited_title'])}</h2>"
            f"<p>All those who {verb} an invited talk, in the plenary sessions or in the thematic sessions.</p>"
            + people_list(invited_list(ed)))
    if ed.get("invited_note"):
        body += f'<p class="small">{e(ed["invited_note"])}</p>'
    return edition_layout(ed, "invited", "invited-speakers", "invited speakers",
                          f"All invited speakers of {TT(ed)}.", body)


def contributed_page(ed):
    y = ed["year"]
    c = ed["contributed"]
    body = "<h2>Contributed talks</h2>" + "".join(f"<p>{e(t)}</p>" for t in c["text"])
    body += f'<p><a class="button" href="/{y}/registration/">Registration</a></p>'
    body += f'<p><strong>Submission deadline: {e(c["deadline"])}.</strong></p>'
    body += f'<p>{e(c["fallback"])} {email("info", "tca-conference.org")}.</p>'
    return edition_layout(ed, "contributed", "contributed-talks", "contributed talks",
                          f"Contributed talks at {TT(ed)}: abstract submission.", body)


def registration_page(ed):
    y = ed["year"]
    r = ed["registration"]
    head = "".join(f'<th scope="col">{e(h)}</th>' for h in r["fee_columns"])
    rows = "".join("<tr>" + "".join(f"<td>{e(v)}</td>" for v in row) + "</tr>" for row in r["fees"])
    body = (f'<h2>Registration</h2><div class="scroll"><table><thead><tr>{head}</tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
    body += "".join(f"<p>{e(t)}</p>" for t in r["text"])
    body += f'<p><a class="button" href="{e(r["form"])}" rel="noopener">{e(r["form_label"])}</a></p>'
    body += f'<p>{e(r["fallback"])} {email("info", "tca-conference.org")}.</p>'
    return edition_layout(ed, "registration", "registration", "registration",
                          f"Registration fees and form for {TT(ed)}.", body)


def venue_page(ed):
    v = ed["venue_page"]
    def link(pair):
        l, u = pair
        return f'<a href="{e(u)}" rel="noopener">{e(l)}</a>'

    body = f'<h2>Venue</h2><p>{e(v["place"])}<br>{e(v["address"])}</p>'
    if v.get("map_link"):
        body += f'<p>{link(v["map_link"])}</p>'
    if v.get("local_bus"):
        body += f'<p>{e(v["local_bus"]["text"])}<br>{link(v["local_bus"]["link"])}</p>'
    body += "<h2>How to reach Viana do Castelo</h2>"
    for t in v["travel"]:
        lis = "".join(f"<li>{e(i)}</li>" for i in t["items"])
        body += f'<h3>{e(t["title"])}</h3><ul class="plain">{lis}</ul>'
    if v.get("train_link"):
        body += f'<p>{link(v["train_link"])}</p>'
    if v.get("bus_links"):
        body += "<p>Bus tickets: " + ", ".join(link(b) for b in v["bus_links"]) + "</p>"
    body += f'<h2>{e(v["city_title"])}</h2>' + "".join(f"<p>{e(p)}</p>" for p in v["city"])
    return edition_layout(ed, "venue", "venue", "venue",
                          f"Venue of {TT(ed)} and how to get there.", body)


def committees_page(ed):
    y = ed["year"]
    body = ""
    for c in ed["committees"]:
        lis = "".join(f"<li>{e(p)}</li>" for p in c["people"])
        body += f"<h2>{e(c['title'])}</h2><ul class=\"cols\">{lis}</ul>"
    return edition_layout(ed, "committees", "committees", "committees",
                          f"Committees of TCA {y}.", body)


def links_list(si):
    """External links to the published issue (label, url)."""
    if not si.get("links"):
        return ""
    items = "".join(f'<li><a href="{e(u)}" rel="noopener">{e(l)}</a></li>' for l, u in si["links"])
    return f'<ul class="plain">{items}</ul>'


def special_page(ed):
    y = ed["year"]
    si = ed["special_issue"]
    body = f"<p>A special issue of <strong>{e(si['journal'])}</strong> is associated with TCA {y}.</p>"
    if si.get("title"):
        body += f"<p>{e(si['title'])}.</p>"
    if si.get("editors"):
        body += f"<p>Editors: {e(', '.join(si['editors']))}.</p>"
    if si.get("notes"):
        body += "<ul class=\"plain\">" + "".join(f"<li>{e(n)}</li>" for n in si["notes"]) + "</ul>"
    body += links_list(si)
    return edition_layout(ed, "special", "special-issue", "special issue",
                          f"Special issue associated with TCA {y}.", body)


# ---------------------------------------------------------------- series pages
def home():
    n = NEXT
    dates = e(n["dates"]) if n.get("dates") else "Dates to be announced"
    hero = f"""<section class="hero">
<p class="eyebrow">Next edition</p>
<h1>{e(TT(n))} · {e(n['city'])}</h1>
<p class="lead">{dates}<br>{e(n['venue'])}</p>
<p>In tribute to {e(n['tribute'])}.</p>
<p><a class="button" href="/{n['year']}/">{e(TT(n))} details</a></p>
</section>"""
    cards = ""
    for ed in reversed(EDITIONS):
        cards += (f'<li><a class="card" href="/{ed["year"]}/"><span class="yr">{ed["year"]}</span>'
                  f'<span class="city">{e(ed["city"])}</span>'
                  f'<span class="trib">In tribute to {e(ed["tribute"])}</span></a></li>')
    si = "".join(f'<li><a href="/{ed["year"]}/special-issue/">TCA {ed["year"]}: {e(ed["special_issue"]["journal"])}</a></li>'
                 for ed in EDITIONS if ed.get("special_issue"))
    body = f"""{hero}
<section><h2>Editions</h2><ul class="cards">{cards}</ul></section>
<section class="two">
<div><h2>About TCA</h2><p>{e(SERIES['about'][0])}</p><p><a href="/about/">More about the series</a></p></div>
<div><h2>Special issues</h2><ul class="plain">{si}</ul><p><a href="/special-issues/">All special issues</a></p></div>
</section>
"""
    return layout("/", SERIES["name"], f"{SERIES['long_name']}. {SERIES['tagline']}", body, nav_current="")


def editions_index():
    rows = ""
    for ed in reversed(EDITIONS):
        d = e(ed["dates"]) if ed.get("dates") else "Dates to be announced"
        rows += (f'<tr><th scope="row"><a href="/{ed["year"]}/">{ed["year"]}</a></th><td>{e(ed["city"])}</td>'
                 f'<td>{d}</td><td>{e(ed["tribute"])}</td></tr>')
    body = (f'<h1>Editions</h1><div class="scroll"><table><thead><tr><th scope="col">Year</th><th scope="col">Place</th>'
            f'<th scope="col">Dates</th><th scope="col">In tribute to</th></tr></thead><tbody>{rows}</tbody></table></div>')
    return layout("/editions/", "Editions", "All editions of the TCA conference series, 2023 to 2027.", body, nav_current="editions")


def about():
    paras = "".join(f"<p>{e(p)}</p>" for p in SERIES["about"])
    body = f"<h1>About TCA</h1>{paras}"
    return layout("/about/", "About", "About the TCA conference series.", body, nav_current="about")


def special_issues():
    out = ""
    for ed in reversed(EDITIONS):
        si = ed.get("special_issue")
        if not si:
            continue
        ed_txt = f"<p>Editors: {e(', '.join(si['editors']))}.</p>" if si.get("editors") else ""
        notes = "".join(f"<li>{e(n)}</li>" for n in si.get("notes", []))
        out += (f'<section><h2><a href="/{ed["year"]}/special-issue/">TCA {ed["year"]}: {e(si["journal"])}</a></h2>'
                f'{ed_txt}{"<ul class=plain>" + notes + "</ul>" if notes else ""}{links_list(si)}</section>')
    body = f"<h1>Special issues</h1><p>{e(SERIES['special_issues_intro'])}</p>{out}"
    return layout("/special-issues/", "Special issues", "Special journal issues associated with TCA editions.", body, nav_current="special")


def contact():
    body = f"""<h1>Contact</h1>
<p>General and scientific enquiries: {email("info", "tca-conference.org")}.</p>
<noscript><p class="small">The address is shown with brackets to deter automated harvesting: replace [at] with @ and [dot] with a full stop.</p></noscript>
<p>Please check <a href="/official-communications/">what the organisers send and from where</a> before acting on any message that mentions the conference.</p>"""
    return layout("/contact/", "Contact", "How to contact the TCA organisers.", body, nav_current="contact")


def official():
    p = NEXT.get("payments")
    pay = (f'<li>Messages about payments and invoices for {e(TT(NEXT))} come from {email(p["user"], p["domain"])}, '
           f'the address of {e(p["entity"])}, which receives the registration fees.</li>\n') if p else ""
    body = f"""<h1>Official communications</h1>
<p>{e(SERIES['scam_notice'])}</p>
<h2>What to expect from the organisers</h2>
<ul class="plain">
<li>Replies to your enquiries come from {email("info", "tca-conference.org")}, an address on this site's own domain.</li>
{pay}<li>When you submit a form, Google Forms sends you a copy of your answers.</li>
<li>Registration instructions, fees and deadlines are published on the page of the edition on this site. Fees are paid by bank transfer only, and the organisers never ask for card details.</li>
<li>Bank details are given only in the registration form linked from this site. If a message gives different bank details, or says that they have changed, do not pay.</li>
<li>Accommodation is never booked through the organisers' emails or through an external service.</li>
</ul>
<h2>If you receive something suspicious</h2>
<p>Do not reply, pay or follow links. Write to {email("info", "tca-conference.org")} and we will tell you whether the message is genuine.</p>"""
    return layout("/official-communications/", "Official communications",
                  "What the TCA organisers send, and how to recognise scams.", body)


def not_found():
    body = '<h1>Page not found</h1><p>This page does not exist. Go to the <a href="/">home page</a> or the list of <a href="/editions/">editions</a>.</p>'
    html_ = layout("/404.html", "Page not found", "Page not found.", body)
    pages.remove("/404.html")
    return html_


# ---------------------------------------------------------------- checks
def check_output():
    """Stops the build, and so the publication, if a page breaks the site's security rules."""
    problems = []
    for f in sorted(OUT.rglob("*.html")):
        text = f.read_text(encoding="utf-8")
        name = f.relative_to(OUT)
        if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
            problems.append(f"{name}: e-mail address in plain text")
        if re.search(r"\b[A-Z]{2}\d{2}(?:[ .-]?\d{4}){4,}", text):
            problems.append(f"{name}: looks like an IBAN; bank details stay in the registration form")
        for url in re.findall(r'<a [^>]*?href="([^"]*)"', text):
            if not (url.startswith(("https://", "#")) or re.match(r"/(?!/)", url)):
                problems.append(f"{name}: link that is not https: {url}")
        for url in re.findall(r'<(?:script|img|iframe|link rel="(?:icon|stylesheet)")[^>]*?(?:src|href)="([^"]*)"', text):
            if not re.match(r"/(?!/)", url):
                problems.append(f"{name}: resource from another site: {url}")
        if re.search(r"<script(?![^>]*\ssrc=)|<[^>]+\son\w+=|<[^>]+\sstyle=", text):
            problems.append(f"{name}: inline script or style")
    for ed in EDITIONS:
        form = (ed.get("registration") or {}).get("form")
        if form and not form.startswith("https://docs.google.com/forms/d/e/"):
            problems.append(f"{ed['year']}: the registration link is not a Google Form: {form}")
    if problems:
        raise SystemExit("Not published:\n" + "\n".join(problems))


# ---------------------------------------------------------------- build
def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    write("/", home())
    write("/editions/", editions_index())
    write("/about/", about())
    write("/special-issues/", special_issues())
    write("/contact/", contact())
    write("/official-communications/", official())
    (OUT / "404.html").write_text(not_found(), encoding="utf-8")
    for ed in EDITIONS:
        write(f"/{ed['year']}/", overview(ed))
        if has_speakers(ed):
            write(f"/{ed['year']}/speakers/", speakers_page(ed))
        if invited_list(ed):
            write(f"/{ed['year']}/invited-speakers/", invited_page(ed))
        if ed.get("contributed"):
            write(f"/{ed['year']}/contributed-talks/", contributed_page(ed))
        if ed.get("registration"):
            write(f"/{ed['year']}/registration/", registration_page(ed))
        if ed.get("venue_page"):
            write(f"/{ed['year']}/venue/", venue_page(ed))
        if ed.get("committees"):
            write(f"/{ed['year']}/committees/", committees_page(ed))
        if ed.get("special_issue"):
            write(f"/{ed['year']}/special-issue/", special_page(ed))
    urls = "".join(f"<url><loc>{BASE}{p}</loc></url>" for p in sorted(set(pages)))
    (OUT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
        encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    (OUT / "CNAME").write_text("tca-conference.org\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    check_output()
    print(f"built {len(set(pages))} pages in {OUT}")


if __name__ == "__main__":
    main()
