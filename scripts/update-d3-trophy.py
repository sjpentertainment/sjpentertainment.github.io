#!/usr/bin/env python3
"""Refresh the SJP D3 Trophy match list from KhelNow's public tournament page.
Keeps the last good JSON untouched if the source cannot be parsed.
"""
import json, re, time, html as html_lib
from html.parser import HTMLParser
from urllib.request import Request, urlopen

SOURCE = "https://khelnow.com/cricket/competition/d3-t20-trophy-1592"
OUT = "data/d3-trophy-live.json"

class Node:
    def __init__(self, tag="", attrs=None, parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs or []), parent
        self.children = []
    def text(self):
        return " ".join((c.text() if isinstance(c, Node) else c) for c in self.children)
class Tree(HTMLParser):
    VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root=Node("root"); self.stack=[self.root]
    def handle_starttag(self, tag, attrs):
        n=Node(tag,attrs,self.stack[-1]); self.stack[-1].children.append(n)
        if tag not in self.VOID:self.stack.append(n)
    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag,attrs,self.stack[-1]))
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:
                del self.stack[i:]; break
    def handle_data(self,data):
        if any(n.tag in {"style","script"} for n in self.stack):return
        if data.strip():self.stack[-1].children.append(data.strip())

def get(url):
    req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; SJPEntertainmentMatchCentre/1.0)","Accept":"text/html,application/xhtml+xml"})
    with urlopen(req,timeout=25) as r:
        if r.status != 200: raise RuntimeError("source HTTP "+str(r.status))
        return r.read().decode("utf-8","replace")

def walk(node):
    yield node
    for c in node.children:
        if isinstance(c,Node): yield from walk(c)

html=get(SOURCE)
tree=Tree();tree.feed(html)
matches=[];seen=set()
for node in walk(tree.root):
    if node.tag!="a":continue
    href=node.attrs.get("href","")
    if "/live-cricket-score/" not in href:continue
    if href.startswith("/"):href="https://khelnow.com"+href
    if href in seen:continue
    seen.add(href)
    own=re.sub(r"\s+"," ",node.text()).strip()
    parent=node.parent
    context=re.sub(r"\s+"," ",parent.text()).strip() if parent else own
    # The anchor itself is the match card; parent containers may include adjacent fixtures and CSS.
    summary=own if len(own)>=12 else context
    if len(summary)<8:continue
    status="UPCOMING"
    if re.search(r"\bLIVE\b",summary,re.I):status="LIVE"
    elif re.search(r"\b(COMPLETED|RESULT)\b",summary,re.I):status="COMPLETED"
    elif re.search(r"\b(POSTPONED|ABANDONED|CANCELLED|CANCELED)\b",summary,re.I):status="INTERRUPTED"
    num=re.search(r"(\d+)(?:st|nd|rd|th)\s+(?:T20|Match)",summary,re.I)
    slug=href.rstrip("/").split("/")[-1].split("-d3-t20-trophy-")[0]
    matchup=" vs ".join(part.replace("-"," ").title() for part in slug.split("-vs-")) if "-vs-" in slug else ""
    matches.append({"number":int(num.group(1)) if num else len(matches)+1,
                    "status":status,"matchup":matchup,"summary":summary,"url":href})
matches.sort(key=lambda x:x["number"])
# Refresh detailed match titles for live and completed games. The source's
# individual score pages carry the authoritative current score/result.
for item in matches:
    if item["status"] not in {"LIVE","COMPLETED"}:
        continue
    try:
        detail=get(item["url"])
        detail_tree=Tree();detail_tree.feed(detail)
        detail_text=re.sub(r"\s+"," ",detail_tree.root.text()).strip()
        pair_score=re.search(r"\bLIVE\s+([A-Z]{2,4})\s+(\d{1,3}/\d{1,2}\*?)\s+([A-Z]{2,4})\s+(\d{1,3}/\d{1,2}\*?)\s*\(\s*(\d{1,2}(?:\.\d)?)\s*\)",detail_text,re.I)
        one_score=re.search(r"\bLIVE\s+([A-Z]{2,4})\s+(\d{1,3}/\d{1,2}\*?)\s*\(\s*(\d{1,2}(?:\.\d)?)\s*\)",detail_text,re.I)
        target=re.search(r"([A-Z]{2,4})\s+need\s+(\d+)\s+runs\s+in\s+(\d+)\s+balls",detail_text,re.I)
        if pair_score:
            item["live_score"]=pair_score.group(1).upper()+" "+pair_score.group(2)+" · "+pair_score.group(3).upper()+" "+pair_score.group(4)+" ("+pair_score.group(5)+" ov)"
        elif one_score:
            item["live_score"]=one_score.group(1).upper()+" "+one_score.group(2)+" ("+one_score.group(3)+" ov)"
        if "innings break" in detail_text.lower():
            item["match_state"]="INNINGS BREAK"
        if target:
            item["target_text"]=target.group(1).upper()+" need "+target.group(2)+" runs in "+target.group(3)+" balls"
        title_match=re.search(r"<title[^>]*>(.*?)</title>",detail,re.I|re.S)
        if title_match:
            title=html_lib.unescape(re.sub(r"<[^>]+>"," ",title_match.group(1)))
            title=re.sub(r"\s+"," ",title).strip()
            if title and len(title)>12 and item["status"]=="COMPLETED":
                item["summary"]=title
        if item["status"]=="LIVE" and not item.get("live_score"):
            print("Live score not present in parsed detail text for match",item["number"],detail_text[:700])
    except Exception as exc:
        print("Detail refresh failed for match",item["number"],str(exc))
if len(matches)<3:
    raise RuntimeError("Only "+str(len(matches))+" match links parsed; refusing to overwrite last good data")
payload={"competition":"D3 T20 Trophy 2026-27","source":"KhelNow","source_url":SOURCE,
         "updated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
         "matches":matches}
import os
os.makedirs("data",exist_ok=True)
with open(OUT,"w",encoding="utf-8") as f:json.dump(payload,f,ensure_ascii=False,indent=2)
print("Updated",len(matches),"D3 match records at",payload["updated_at"])
for m in matches:print(m["number"],m["status"],m["summary"][:180])
