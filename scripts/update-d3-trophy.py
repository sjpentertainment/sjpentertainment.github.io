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


def score_tokens(node, out):
    if not isinstance(node, Node): return
    if node.tag == "a":
        label=re.sub(r"\s+"," ",node.text()).strip()
        href=node.attrs.get("href","")
        meta={k:node.attrs.get(k,"") for k in ("title","aria-label","alt","data-player-name")}
        if label or href or any(meta.values()): out.append({"a":label,"href":href,**meta})
        return
    for child in node.children:
        if isinstance(child,Node): score_tokens(child,out)
        elif str(child).strip(): out.extend(str(child).split())

def find_phrase(tokens, phrase, start=0):
    words=phrase.lower().split()
    for i in range(start,len(tokens)-len(words)+1):
        if all(isinstance(tokens[i+j],str) and tokens[i+j].lower()==word for j,word in enumerate(words)):
            return i
    return -1

def resolve_player_name(anchor):
    # Prefer the source's own player-profile link and Full Name field.
    for key in ("data-player-name","aria-label","title","alt"):
        value=re.sub(r"\s+"," ",str(anchor.get(key,""))).strip()
        if value and not re.fullmatch(r"[*\-—.\s]+",value):return value
    href=anchor.get("href","")
    if not href:return ""
    if href.startswith("/"):href="https://khelnow.com"+href
    if "/cricket/player/" not in href:return ""
    try:
        profile=get(href)
        pt=Tree();pt.feed(profile)
        words=[];score_tokens(pt.root,words)
        at=find_phrase(words,"Full Name")
        if at>=0:
            for token in words[at+1:at+5]:
                if isinstance(token,str) and re.search(r"[A-Za-z]",token):
                    # Full names may be split into adjacent text tokens.
                    break
            plain=re.sub(r"\s+"," ",pt.root.text())
            match=re.search(r"Full Name\s+(.+?)\s+Date of Birth",plain,re.I)
            if match:return html_lib.unescape(match.group(1)).strip()
    except Exception as exc:
        print("Player profile lookup failed",href,str(exc))
    return ""

def extract_section_rows(tokens, start_label, end_label, numeric_count):
    start=find_phrase(tokens,start_label)
    if start<0:return []
    ends=end_label if isinstance(end_label,(list,tuple)) else ([end_label] if end_label else [])
    positions=[p for label in ends if (p:=find_phrase(tokens,label,start+1))>=0]
    end=min(positions) if positions else len(tokens)
    section=tokens[start+len(start_label.split()):end]
    anchors=[i for i,t in enumerate(section) if isinstance(t,dict) and "a" in t]
    rows=[]
    for n,pos in enumerate(anchors):
        stop=anchors[n+1] if n+1<len(anchors) else len(section)
        part=section[pos+1:stop]
        nums=[str(t) for t in part if isinstance(t,str) and re.fullmatch(r"\d+(?:\.\d+)?",t)]
        if len(nums)<numeric_count:continue
        vals=nums[-numeric_count:]
        player_label=re.sub(r"\s*\*+$","",section[pos].get("a","")).strip()
        if not player_label or re.fullmatch(r"[*\-—.\s]+",player_label):
            player_label=resolve_player_name(section[pos])
        if not player_label or re.fullmatch(r"[*\-—.\s]+",player_label):
            print("Player name unresolved; retaining stats row",section[pos].get("href",""),vals)
            player_label="নাম সংগ্রহ করা যায়নি"
        dismissal=" ".join(str(t) for t in part if isinstance(t,str))
        tail=" ".join(vals)
        if tail and dismissal.endswith(tail):dismissal=dismissal[:-len(tail)].strip()
        rows.append({"name":player_label,"profile_url":section[pos].get("href",""),"dismissal":dismissal or "—","values":vals,"not_out":"*" in section[pos].get("a","") or "not out" in dismissal.lower()})
    return rows

def extract_scorecard(tree, detail_text, is_live=False):
    tokens=[];score_tokens(tree.root,tokens)
    batting=extract_section_rows(tokens,"Batters",["Extras","Bowlers","Latest News"],5)
    bowling=extract_section_rows(tokens,"Bowlers",["Blue Star Inning","Walton Inning","Recent","Latest News"],6)
    def label_range(a,b):
        i=find_phrase(tokens,a)
        if i<0:return []
        j=find_phrase(tokens,b,i+1)
        if j<0:j=len(tokens)
        return tokens[i+len(a.split()):j]
    ex=label_range("Extras","Total")
    total=label_range("Total","DID NOT BAT")
    dnb=label_range("DID NOT BAT","FALL OF WICKETS")
    fow=label_range("FALL OF WICKETS","Bowlers")
    extras_num=next((t for t in ex if isinstance(t,str) and re.fullmatch(r"\d+",t)),None)
    total_text=" ".join(str(t) for t in total if isinstance(t,str) or isinstance(t,dict))
    fow_text=" ".join(t["a"] if isinstance(t,dict) else str(t) for t in fow)
    dnb_names=[t["a"] for t in dnb if isinstance(t,dict)]
    partnership=re.search(r"Partnership:\s*(\d+)\s*\((\d+)\)",detail_text,re.I)
    # A LIVE tab is not evidence that every batter is not out. Trust the
    # published dismissal marker, and never show NOT OUT when ten wickets fell.
    wicket_match=re.search(r"/\s*(\d{1,2})",total_text)
    all_out=bool(wicket_match and int(wicket_match.group(1))>=10)
    # Values are kept as published; no synthetic or estimated figures are added.
    innings={"batting":[{"name":r["name"].rstrip(" *"),"dismissal":r["dismissal"],"runs":r["values"][0],"balls":r["values"][1],"fours":r["values"][2],"sixes":r["values"][3],"strike_rate":r["values"][4],"not_out":(not all_out) and (r["not_out"] or "*" in r["name"] or "not out" in r["dismissal"].lower())} for r in batting],
             "bowling":[{"name":r["name"],"profile_url":r.get("profile_url",""),"overs":r["values"][0],"maidens":r["values"][1],"runs":r["values"][2],"wickets":r["values"][3],"extras":r["values"][4],"economy":r["values"][5]} for r in bowling],
             "extras":extras_num,"total":total_text,"did_not_bat":dnb_names,"fall_of_wickets":fow_text,
             "partnership":({"runs":partnership.group(1),"balls":partnership.group(2)} if partnership else None)}
    return innings if innings["batting"] or innings["bowling"] else None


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
        venue_match=re.search(r"D3 T20 Trophy\s*•\s*(.*?)\s*•\s*(?:December|January)",detail_text,re.I)
        if venue_match:item["venue"]=venue_match.group(1).strip(" •,")
        scorecard=extract_scorecard(detail_tree,detail_text,is_live=item["status"]=="LIVE")
        if scorecard:item["scorecard"]=scorecard
        else:
            print("No detailed scorecard parsed for match",item["number"],"visible_text_has_batters",("Batters" in detail_text),"raw_marker",detail.find("Batters"))
            for marker in ["Batters","batting","scorecard","Anisul Islam"]:
                pos=detail.lower().find(marker.lower())
                if pos>=0:print("RAW",marker,detail[max(0,pos-250):pos+900][:1150])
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
            # The detail page exposes both innings scores in its title, while
            # the default scorecard tab exposes only the second innings.
            teams=[x.strip() for x in item.get("matchup","").split(" vs ") if x.strip()]
            if len(teams)==2:
                pattern=(re.escape(teams[0])+r"\s+(\d{1,3}/\d{1,2})\s*\((\d{1,2}(?:\.\d)?)\s*ov\)\s+vs\s+"+
                         re.escape(teams[1])+r"\s+(\d{1,3}/\d{1,2})\s*\((\d{1,2}(?:\.\d)?)\s*ov\)")
                scores=re.search(pattern,title,re.I)
                first_hits=[]
                for team in teams:
                    hit=re.search(r"\b"+re.escape(team)+r"\s+Inning\b",detail_text,re.I)
                    if hit:first_hits.append((hit.start(),team))
                if scores and first_hits:
                    first_team=min(first_hits,key=lambda x:x[0])[1]
                    idx=1 if first_team.casefold()==teams[0].casefold() else 3
                    item["first_innings"]={"team":first_team,"score":scores.group(idx),"overs":scores.group(idx+1)}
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
