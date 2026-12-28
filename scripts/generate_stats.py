#!/usr/bin/env python3
"""Build profile graphics with public GitHub data only; no external image service."""
import json
import os
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

ASSETS = Path(__file__).resolve().parents[1] / "assets"
THEMES = {
    "dark": dict(bg="#161b22", border="#30363d", title="#d7b16d", text="#e6edf3",
                 muted="#9ba5b1", track="#30363d", colors=["#d7b16d","#a8b176","#ae8f61","#9a8eac","#919aa9"]),
    "light": dict(bg="#fcfaf5", border="#ded7c7", title="#75501f", text="#222a32",
                  muted="#59616b", track="#e8e2d4", colors=["#976a30","#6c7d39","#b99058","#7d6a86","#89919b"]),
}

def api(path):
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GH_TOKEN is required")
    request = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "Eppbb-profile-action"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

def gather(owner):
    user = api("/users/" + urllib.parse.quote(owner, safe=""))
    repos = []
    page = 1
    while True:
        batch = api(f"/users/{urllib.parse.quote(owner, safe='')}/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in batch if not r.get("private") and r.get("visibility", "public") == "public"
                     and r.get("owner",{}).get("login","").lower() == owner.lower())
        if len(batch) < 100:
            break
        page += 1
    languages = Counter()
    for repo in repos:
        if repo.get("fork"):
            continue
        full_name = "/".join(urllib.parse.quote(s, safe="") for s in repo["full_name"].split("/"))
        for language, size in api(f"/repos/{full_name}/languages").items():
            if isinstance(size, int) and size > 0:
                languages[language] += size
    return {"repos":len(repos), "stars":sum(r.get("stargazers_count",0) for r in repos),
            "followers":user.get("followers",0), "languages":dict(languages)}

def svg(stats, theme):
    c = THEMES[theme]
    def t(x,y,value,size=14,color="text",weight="400",anchor="start"):
        return (f'<text x="{x}" y="{y}" fill="{c[color]}" font-size="{size}" '
                f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')
    def n(v):
        return "—" if v is None else f"{v:,}"
    content = ['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="170" viewBox="0 0 720 170" role="img">',
               '<title>Public GitHub statistics and languages</title>',
               '<g font-family="system-ui, -apple-system, Segoe UI, sans-serif">']
    for x,w in [(1,351),(365,354)]:
        content.append(f'<rect x="{x}" y="1" width="{w}" height="168" rx="8" fill="{c["bg"]}" stroke="{c["border"]}"/>')
    content.append(t(18,30,"GitHub stats",17,"title","650"))
    for y,label,key in [(59,"Public repositories","repos"),(85,"Public stars","stars"),(111,"Followers","followers")]:
        content.extend([t(18,y,label),t(335,y,n(stats.get(key)),14,"text","650","end")])
    content.append(t(18,149,"Public activity only",11,"muted"))
    content.append(t(383,30,"Top languages",17,"title","650"))
    languages = sorted(stats.get("languages",{}).items(), key=lambda p: (-p[1],p[0]))
    total = sum(v for _,v in languages)
    if total:
        top = languages[:4]
        if len(languages) > 4:
            top.append(("Other",sum(v for _,v in languages[4:])))
        content.append(f'<rect x="383" y="46" width="317" height="8" rx="4" fill="{c["track"]}"/>')
        pos=383
        for i,(name,count) in enumerate(top):
            width=count/total*317
            content.append(f'<rect x="{pos:.2f}" y="46" width="{width:.2f}" height="8" fill="{c["colors"][i]}"/>')
            x=383+(i%2)*159; y=78+(i//2)*23
            content.append(f'<circle cx="{x+5}" cy="{y-4}" r="4" fill="{c["colors"][i]}"/>')
            short_name=name if len(name)<=15 else name[:13]+"…"
            content.append(t(x+14,y,short_name,11))
            content.append(t(x+145,y,f"{count/total:.0%}",11,"muted","400","end"))
            pos += width
        content.append(t(383,149,"Public non-fork repositories, by code bytes",10,"muted"))
    else:
        content.append(t(383,66,"Awaiting language breakdown" if stats.get("stars") is None else "No language data available",13,"muted"))
        if stats.get("stars") is None:
            content.append(t(383,91,"C# · PlDownloader",14,"text","600"))
        content.append(t(383,149,"Generated from public repositories",10,"muted"))
    content.extend(["</g>","</svg>"])
    return "\n".join(content)+"\n"

def main():
    owner=os.environ.get("PROFILE_OWNER","Eppbb")
    stats=gather(owner)
    for theme in THEMES:
        (ASSETS/f"stats-{theme}.svg").write_text(svg(stats,theme),encoding="utf-8")

if __name__=="__main__":
    main()
