#!/usr/bin/env python3
"""Refresh artwork from GitHub public API. Only writes local statistics files."""
import argparse
import datetime as dt
import html
import json
import os
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parent
API = "https://api.github.com"
USER = "Akira9021"
REPO = "Arusaky/Dynamic-Island-"

def request(url, data=None):
    headers = {"Accept":"application/vnd.github+json","User-Agent":"Akira9021-profile-stats","X-GitHub-Api-Version":"2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    if data is not None:
        headers["Content-Type"]="application/json"
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=headers)
    with urllib.request.urlopen(req,timeout=30) as resp:
        return json.load(resp)

def get_stats():
    user=request(f"{API}/users/{USER}")
    repo=request(f"{API}/repos/{REPO}")
    releases=[]
    for page in range(1,11):
        batch=request(f"{API}/repos/{REPO}/releases?per_page=100&page={page}")
        if not isinstance(batch,list): raise ValueError("Invalid release list")
        for release in batch:
            if release["draft"] or release["prerelease"]: continue
            apk=[asset for asset in release["assets"] if asset["name"].lower().endswith(".apk")]
            if apk:
                releases.append({"tag":release["tag_name"],"downloads":sum(asset["download_count"] for asset in apk)})
        if len(batch)<100: break
    if not releases: raise ValueError("No stable APK releases returned; retain prior snapshot")
    contributions=None
    if os.environ.get("GITHUB_TOKEN"):
        try:
            q={"query":"query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{totalContributions}}}}","variables":{"login":USER}}
            result=request(f"{API}/graphql",q)
            contributions=result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
        except (OSError,ValueError,TypeError,KeyError):
            pass
    return {"date":dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y").upper(),"followers":user["followers"],"contributions":contributions,"stars":repo["stargazers_count"],"forks":repo["forks_count"],"releases":releases}

def make_svg(s,mode):
    colors={"dark":("#0d1117","#f0f3f6","#8b949e","#30363d","#bfc5cd","#21262d"),"light":("#ffffff","#24292f","#656d76","#d0d7de","#6e7781","#eff2f5")}
    bg,fg,mut,line,bar,track=colors[mode]
    releases=s["releases"]
    total=sum(x["downloads"] for x in releases)
    shown=releases[:8]
    rows=(len(shown)+1)//2
    height=174+rows*32+22
    esc=lambda t:html.escape(str(t),quote=True)
    elements=[f'<svg xmlns="http://www.w3.org/2000/svg" width="925" height="{height}" viewBox="0 0 925 {height}" role="img"><title>GitHub snapshot and Dynamic Island APK downloads by stable release</title><rect width="925" height="{height}" fill="{bg}"/>']
    def txt(x,y,t,size=13,color=fg,bold=False,mono=False):
        elements.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="{"monospace" if mono else "Arial, Helvetica, sans-serif"}" font-size="{size}" font-weight="{"700" if bold else "400"}">{esc(t)}</text>')
    def rect(x,y,w,h,fill,rx=0):elements.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>')
    def rule(x1,y1,x2,y2):elements.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{line}"/>')
    txt(925-135,13,s["date"],11,mut,mono=True)
    measures=[(str(s["followers"]),"Followers"),(str(s["contributions"]) if isinstance(s.get("contributions"),int) else "See profile","Contributions (year)"),(str(s["stars"]),"Project stars"),(str(s["forks"]),"Project forks"),(f"{total:,}","APK downloads")]
    pos=[0,148,324,492,658]
    for j,(value,label) in enumerate(measures):
        x=pos[j]+(12 if j else 0)
        if j:rule(pos[j],23,pos[j],95)
        txt(x,53,value,30 if len(value)<10 else 20,fg,True)
        txt(x,80,label,12,mut)
    rule(0,104,925,104)
    txt(0,127,"Dynamic Island / downloads by release",17,fg,True)
    txt(775,127,"STABLE APK ASSETS",10,mut,mono=True)
    maximum=max(1,max(r["downloads"] for r in shown))
    for j,r in enumerate(shown):
        col=j//rows; row=j%rows; x=col*470; y=147+row*32
        txt(x,y+15,r["tag"],13,mut,mono=True)
        rect(x+78,y+3,263,13,track,4)
        rect(x+78,y+3,max(1,round(263*r["downloads"]/maximum)),13,fg if j==0 else bar,4)
        txt(x+353,y+15,f'{r["downloads"]:,}',13,fg,True)
    elements.append("</svg>")
    return "".join(elements)+"\n"

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--snapshot", type=Path, help="Render a verified offline snapshot")
    args=p.parse_args()
    state=json.loads(args.snapshot.read_text()) if args.snapshot else get_stats()
    for mode in ("dark","light"):
        result=make_svg(state,mode)
        (ROOT/f"stats-{mode}.svg").write_text(result,encoding="utf-8")
