"""반도체 카드뉴스 '모션' 시안: HTML·CSS·JS 만으로 움직이는 카드 (외부 스크립트 없음, 글씨체만 CDN).

  docs/weekly/semi/motion/<주차>.html, motion/index.html (최신 주)
기존 카드(docs/weekly/semi/cards/)는 그대로 두고 따로 만듭니다. 내용은 기존 카드와 같은 데이터
(수집 + PC의 Codex 편집: 제목·본문·핵심·왜 볼까·우리에게·도식, 계측·검사 픽)를 그대로 씁니다.

움직임
  - 장이 바뀌면 제목이 단어 단위로 올라오고, 본문·핵심·우리에게가 차례로 나타남
  - 숫자는 0부터 세어 올라가고, 비교는 막대가 자라고, 단계는 점이 이어지며 그려짐
  - 그림 칸: 웨이퍼 다이 격자 위를 검사 빔이 훑고 지나가는 배경, 기사 이미지는 천천히 확대
  - 위쪽 진행 막대(스토리처럼), 자동 넘김 재생·일시정지(스페이스), ← → 키, 밀어서 넘기기
  - 필터: 전체 · 계측·검사 · 뉴스 · 논문
  - 움직임 줄이기 설정(prefers-reduced-motion)이면 애니메이션·자동 넘김을 끔
"""
from __future__ import annotations

import re
from datetime import date

from .render import e, fmt_date, safe_url

FONT = "https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"
SECONDS = 9  # 자동 넘김 한 장당 초

CSS = r"""
:root{color-scheme:light dark;--bg:light-dark(#eef2f7,#070b12);--card:light-dark(#ffffff,#0e1522);--ink:light-dark(#0b1220,#eef3fb);
 --mute:light-dark(#5a6678,#93a1b5);--line:light-dark(#dde4ee,#1d2738);--acc:#2563eb;--acc2:#22d3ee;--mi:#0f9f8f;--warm:#ff7a1a}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html,body{margin:0;height:100%;background:var(--bg);color:var(--ink);
 font:16px/1.6 "Pretendard Variable",Pretendard,-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;
 -webkit-font-smoothing:antialiased;overflow:hidden;font-feature-settings:"tnum" 1}
a{color:inherit}
.bar{position:fixed;inset:0 0 auto 0;z-index:5;padding:10px 16px 8px;background:linear-gradient(var(--bg) 70%,transparent)}
.prog{display:flex;gap:4px;height:3px}
.prog i{flex:1;background:var(--line);border-radius:2px;overflow:hidden;position:relative}
.prog i b{position:absolute;inset:0;width:0;background:var(--ink);border-radius:2px}
.prog i.done b{width:100%}
.row{display:flex;align-items:center;gap:8px;margin-top:9px;flex-wrap:wrap}
.brand{font-weight:800;font-size:15px;letter-spacing:-.01em;margin-right:auto}.brand span{color:var(--mute);font-weight:500;margin-left:6px;font-size:13px}
.f{font:inherit;font-size:13px;font-weight:600;border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:5px 12px;cursor:pointer;min-height:32px}
.f.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.f:focus-visible,.ic:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.ic{font:inherit;width:36px;height:36px;border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer;font-size:14px}
.deck{display:flex;height:100%;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;padding-top:86px}
.deck::-webkit-scrollbar{display:none}
.s{flex:0 0 100%;scroll-snap-align:center;display:flex;align-items:center;justify-content:center;padding:8px 16px 40px}
.s.hid{display:none}
.c{position:relative;width:min(100%,1180px);height:min(100%,660px);border-radius:28px;background:var(--card);overflow:hidden;
 display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.05fr);box-shadow:0 30px 80px -30px rgba(10,20,40,.45)}
.v{position:relative;overflow:hidden;background:radial-gradient(120% 90% at 20% 10%,#1e3a8a,#050a14 70%);color:#fff}
.v.mi{background:radial-gradient(120% 90% at 20% 10%,#0f766e,#03110f 70%)}
.v .wafer{position:absolute;inset:-10%;width:120%;height:120%;opacity:.5}
.on .v .wafer{animation:spin 60s linear infinite}
.v .beam{position:absolute;top:0;bottom:0;width:22%;left:-30%;background:linear-gradient(90deg,transparent,rgba(34,211,238,.35),transparent);mix-blend-mode:screen}
.on .v .beam{animation:scan 4.5s cubic-bezier(.6,0,.3,1) .4s infinite}
.v img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.92}
.on .v img{animation:kb 12s ease-out both}
.v .shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 35%,rgba(0,0,0,.72))}
.v .no{position:absolute;left:28px;top:22px;font-size:15px;font-weight:700;opacity:.85}
.v .credit{position:absolute;right:12px;top:14px;font-size:11px;background:rgba(0,0,0,.5);padding:2px 8px;border-radius:6px}
.fig{position:absolute;left:28px;right:28px;bottom:30px}
.num{font-size:clamp(44px,7vw,88px);font-weight:900;line-height:1;letter-spacing:-.03em}
.lab{font-size:15px;opacity:.85;margin-top:8px}
.cmp{display:grid;gap:10px}.cmp .r{display:grid;grid-template-columns:7em minmax(0,1fr) auto;align-items:center;gap:10px;font-size:14px}
.cmp .tr{height:14px;border-radius:7px;background:rgba(255,255,255,.14);overflow:hidden}
.cmp .tr b{display:block;height:100%;width:0;border-radius:7px;background:linear-gradient(90deg,var(--acc2),#fff);transition:width 1.2s cubic-bezier(.2,.8,.2,1)}
.cmp .val{font-weight:800;font-size:18px}
.stp{display:flex;align-items:flex-start;gap:0}
.stp .n{flex:1;position:relative;text-align:center;font-size:13.5px;font-weight:700;padding-top:34px;opacity:0;transform:translateY(8px);transition:all .5s}
.stp .n::before{content:"";position:absolute;top:8px;left:50%;width:18px;height:18px;margin-left:-9px;border-radius:50%;background:var(--acc2);box-shadow:0 0 0 6px rgba(34,211,238,.18)}
.stp .n::after{content:"";position:absolute;top:16px;left:calc(50% + 14px);right:calc(-50% + 14px);height:2px;background:rgba(255,255,255,.55);transform-origin:left;transform:scaleX(0);transition:transform .5s}
.stp .n:last-child::after{display:none}
.on .stp .n{opacity:1;transform:none}.on .stp .n::after{transform:scaleX(1)}
.t{padding:34px 36px 28px;display:flex;flex-direction:column;overflow-y:auto}
.k{display:flex;gap:6px;flex-wrap:wrap;align-items:center;font-size:12.5px;color:var(--mute)}
.pill{background:var(--acc);color:#fff;border-radius:999px;padding:2px 10px;font-weight:700}.pill.mi{background:var(--mi)}
h2{font-size:clamp(26px,3.3vw,40px);line-height:1.12;letter-spacing:-.025em;font-weight:850;margin:14px 0 6px;word-break:keep-all}
h2 .w{display:inline-block;opacity:0;transform:translateY(.5em);transition:opacity .5s,transform .6s cubic-bezier(.2,.8,.2,1)}
.on h2 .w{opacity:1;transform:none}
.orig{font-size:12.5px;color:var(--mute);margin-bottom:12px}
.why{font-size:17px;font-weight:650;line-height:1.5;color:var(--ink);border-left:4px solid var(--warm);padding-left:12px;margin:4px 0 12px}
.body{font-size:16px;line-height:1.75;color:var(--ink);opacity:.92}
.pts{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 0;padding:0;list-style:none}
.pts li{font-size:13.5px;font-weight:700;padding:5px 11px;border-radius:10px;background:light-dark(#eef3ff,#13203a);color:light-dark(#1d3fb0,#9fc0ff)}
.us{margin-top:14px;padding:12px 14px;border-radius:14px;background:light-dark(#e9faf6,#0b221f);font-size:14.5px;line-height:1.6}
.us b{display:block;font-size:12px;color:var(--mi);margin-bottom:2px}
.ft{margin-top:auto;padding-top:14px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.go{flex:1;text-align:center;text-decoration:none;font-weight:700;font-size:14px;padding:11px;border-radius:12px;background:var(--ink);color:var(--bg);min-height:44px}
.src{font-size:12px;color:var(--mute)}
.rv>*{opacity:0;transform:translateY(14px);transition:opacity .55s,transform .65s cubic-bezier(.2,.8,.2,1)}
.on .rv>*{opacity:1;transform:none}
.cover .t{justify-content:center}.cover h1{font-size:clamp(40px,6vw,76px);line-height:1.02;letter-spacing:-.035em;font-weight:900;margin:10px 0 14px}
.cover .sub{font-size:17px;color:var(--mute)}
.cover .tags{display:flex;gap:6px;flex-wrap:wrap;margin-top:18px}.cover .tags span{border:1px solid var(--line);border-radius:999px;padding:3px 10px;font-size:13px}
.flow li{list-style:none;font-size:clamp(19px,2.3vw,26px);font-weight:750;line-height:1.35;padding:12px 0 12px 22px;border-left:3px solid var(--line);position:relative}
.flow li::before{content:"";position:absolute;left:-8px;top:20px;width:13px;height:13px;border-radius:50%;background:var(--acc)}
.full{grid-template-columns:minmax(0,1fr)}
.mil{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:22px}
.mil h3{font-size:14px;color:var(--mi);margin:0 0 6px}
.mil details{border-bottom:1px solid var(--line);padding:10px 2px}
.mil summary{cursor:pointer;font-weight:700;font-size:15px;line-height:1.45;list-style:none}
.mil summary::-webkit-details-marker{display:none}
.mil summary small{display:block;font-weight:500;color:var(--mute);font-size:12px;margin-top:2px}
.mil details p{margin:8px 0 4px;font-size:14px;line-height:1.6}
.mil .pt{font-size:13.5px;background:light-dark(#e9faf6,#0b221f);border-radius:10px;padding:7px 10px;margin:6px 0}
.hint{position:fixed;bottom:10px;left:0;right:0;text-align:center;font-size:12px;color:var(--mute)}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes scan{0%{left:-30%}60%,100%{left:110%}}
@keyframes kb{from{transform:scale(1.12)}to{transform:scale(1)}}
@media(max-width:760px){.c{grid-template-columns:minmax(0,1fr);grid-template-rows:36% minmax(0,1fr);height:100%;border-radius:22px}
 .full{grid-template-rows:minmax(0,1fr)}.t{padding:20px 20px 18px}h2{margin-top:10px}.num{font-size:52px}.fig{left:20px;right:20px;bottom:18px}
 .deck{padding-top:96px}.why{font-size:15.5px}.body{font-size:15px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}
 h2 .w,.rv>*,.stp .n{opacity:1!important;transform:none!important}.cmp .tr b{width:var(--w)!important}.stp .n::after{transform:none!important}}
"""

JS = r"""
{
const deck=document.getElementById('deck'),prog=document.getElementById('prog'),play=document.getElementById('play'),
 still=matchMedia('(prefers-reduced-motion: reduce)').matches,DUR=%SEC%*1000;
let all=[...deck.children],vis=all.slice(),cur=0,playing=!still,t0=performance.now(),raf=0;
function bars(){prog.innerHTML=vis.map(()=>'<i><b></b></i>').join('');mark()}
function mark(){[...prog.children].forEach((x,k)=>{x.classList.toggle('done',k<cur);x.firstChild.style.width=k<cur?'100%':'0'})}
function count(el){const to=el.dataset.to,m=to.match(/^(\D*)([\d,]+(?:\.\d+)?)(.*)$/);if(!m||still){el.textContent=to;return}
 const n=parseFloat(m[2].replace(/,/g,'')),dec=(m[2].split('.')[1]||'').length,st=performance.now();
 (function f(now){const p=Math.min(1,(now-st)/1100),v=n*(1-Math.pow(1-p,3));
  el.textContent=m[1]+v.toLocaleString('ko-KR',{minimumFractionDigits:dec,maximumFractionDigits:dec})+m[3];if(p<1)requestAnimationFrame(f)})(st)}
function activate(i){cur=Math.max(0,Math.min(vis.length-1,i));all.forEach(s=>s.classList.remove('on'));const s=vis[cur];if(!s)return;
 s.classList.add('on');s.querySelectorAll('.cnt').forEach(count);
 s.querySelectorAll('.cmp .tr b').forEach(b=>{b.style.width='0';requestAnimationFrame(()=>requestAnimationFrame(()=>b.style.width=b.dataset.w))});
 t0=performance.now();mark();if(history.replaceState)history.replaceState(null,'','#'+(s.id||('p'+(cur+1))))}
function go(i){i=Math.max(0,Math.min(vis.length-1,i));vis[i].scrollIntoView({behavior:still?'auto':'smooth',inline:'center',block:'nearest'});activate(i)}
function tick(now){if(playing&&vis.length){const p=Math.min(1,(now-t0)/DUR),b=prog.children[cur];if(b)b.firstChild.style.width=(p*100)+'%';
 if(p>=1){cur<vis.length-1?go(cur+1):(playing=false,setPlay())}}raf=requestAnimationFrame(tick)}
function setPlay(){play.textContent=playing?'❚❚':'▶';play.setAttribute('aria-label',playing?'자동 넘김 멈춤':'자동 넘김 재생');t0=performance.now()}
let sc;deck.addEventListener('scroll',()=>{clearTimeout(sc);sc=setTimeout(()=>{const x=deck.scrollLeft+deck.clientWidth/2;
 let best=0,d=1e9;vis.forEach((s,k)=>{const c=s.offsetLeft+s.clientWidth/2,dd=Math.abs(c-x);if(dd<d){d=dd;best=k}});if(best!==cur)activate(best)},90)});
document.getElementById('prev').onclick=()=>go(cur-1);document.getElementById('next').onclick=()=>go(cur+1);
play.onclick=()=>{playing=!playing;setPlay()};
addEventListener('keydown',ev=>{if(ev.target.closest('summary,select,input'))return;
 if(ev.key==='ArrowRight'||ev.key==='PageDown'){ev.preventDefault();go(cur+1)}
 if(ev.key==='ArrowLeft'||ev.key==='PageUp'){ev.preventDefault();go(cur-1)}
 if(ev.key===' '){ev.preventDefault();playing=!playing;setPlay()}if(ev.key==='Home')go(0);if(ev.key==='End')go(vis.length-1)});
document.querySelectorAll('.f').forEach(b=>b.onclick=()=>{document.querySelectorAll('.f').forEach(x=>x.classList.toggle('on',x===b));
 const k=b.dataset.k;all.forEach(s=>s.classList.toggle('hid',k!=='all'&&!(s.dataset.k||'').split(' ').includes(k)&&!s.classList.contains('keep')));
 vis=all.filter(s=>!s.classList.contains('hid'));cur=0;bars();deck.scrollLeft=0;activate(0)});
document.querySelectorAll('.v img').forEach(im=>im.onerror=()=>{const c=im.parentNode.querySelector('.credit');im.remove();if(c)c.remove()});
const wk=document.getElementById('wk');if(wk)wk.onchange=()=>location.href=wk.value;
bars();setPlay();const h=location.hash.slice(1),j=vis.findIndex(s=>s.id===h);setTimeout(()=>j>0?go(j):activate(0),40);raf=requestAnimationFrame(tick);
}
"""


def _wafer(seed: str) -> str:
    """웨이퍼 다이 격자 (원 안의 사각 칩) + 결함 점 몇 개. 항목마다 결함 위치가 다름."""
    import hashlib
    h = int(hashlib.sha1(seed.encode()).hexdigest(), 16)
    cells = []
    for gy in range(-5, 6):
        for gx in range(-5, 6):
            x, y = gx * 34, gy * 34
            if x * x + y * y < 180 * 180:
                cells.append(f'<rect x="{x - 15}" y="{y - 15}" width="30" height="30" rx="3"/>')
    dots = "".join(f'<circle cx="{((h >> (i * 9)) % 300) - 150}" cy="{((h >> (i * 9 + 4)) % 300) - 150}" r="3.5" fill="#ff7a1a"/>'
                   for i in range(5))
    return (f'<svg class="wafer" viewBox="-220 -220 440 440" aria-hidden="true"><circle r="200" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="2"/>'
            f'<g fill="none" stroke="#fff" stroke-opacity=".22">{"".join(cells)}</g>{dots}</svg>')


def _words(t: str) -> str:
    return " ".join(f'<span class="w" style="transition-delay:{120 + i * 70}ms">{e(w)}</span>' for i, w in enumerate((t or "").split()))


def _fig(v: dict | None, big: dict | None) -> str:
    """도식: 숫자 세기 · 비교 막대 · 단계."""
    if isinstance(v, dict) and v.get("type") == "compare" and isinstance(v.get("items"), list) and 2 <= len(v["items"]) <= 3:
        rows = [x for x in v["items"] if isinstance(x, dict)]
        nums = [float(re.sub(r"[^\d.]", "", str(x.get("value", "")).split()[0] or "0") or 0) for x in rows] if rows else []
        mx = max(nums or [0]) or 1
        out = "".join(f'<div class="r"><span>{e(str(x.get("label", ""))[:14])}</span><span class="tr"><b data-w="{max(8, int(100 * n / mx))}%" '
                      f'style="--w:{max(8, int(100 * n / mx))}%;transition-delay:{300 + k * 200}ms"></b></span><span class="val">{e(str(x.get("value", ""))[:12])}</span></div>'
                      for k, (x, n) in enumerate(zip(rows, nums)))
        return f'<div class="fig cmp">{out}</div>'
    if isinstance(v, dict) and v.get("type") == "steps" and isinstance(v.get("items"), list) and 2 <= len(v["items"]) <= 4:
        out = "".join(f'<div class="n" style="transition-delay:{300 + k * 260}ms">{e(str(x)[:14])}</div>' for k, x in enumerate(v["items"]))
        return f'<div class="fig stp">{out}</div>'
    num = (v if isinstance(v, dict) and v.get("type") == "number" and v.get("value") else None) or big
    if num and num.get("value"):
        return (f'<div class="fig"><div class="num cnt" data-to="{e(str(num["value"])[:14])}">{e(str(num["value"])[:14])}</div>'
                f'<div class="lab">{e(str(num.get("label") or "")[:24])}</div></div>')
    return ""


def _card(n: int, total: int, c: dict) -> str:
    from . import mi
    it = c["item"]
    is_mi = mi.is_mi(it) or any(mi.is_mi(m) for m in c["related"])
    kind = it.get("kind") or "news"
    keys = " ".join(x for x in (kind if kind in ("news", "paper") else "news", "mi" if is_mi else "") if x)
    img = ""
    if c.get("image"):
        img = (f'<img src="{safe_url(c["image"])}" alt="" loading="lazy" referrerpolicy="no-referrer">'
               f'<span class="credit">이미지 {e(it.get("source"))}</span>')
    fig = _fig(c.get("visual"), c.get("big"))
    vis = (f'<div class="v{" mi" if is_mi else ""}">{_wafer(it["id"])}{img}<div class="beam"></div>'
           f'{"<div class=shade></div>" if img else ""}<div class="no">{n:02d} / {total:02d}</div>{fig}</div>')
    head = c.get("headline") or it["title"]
    body = c.get("body") or c.get("ko") or ""
    pts = "".join(f"<li>{e(p)}</li>" for p in (c.get("points") or [])[:3])
    rel = f'관련 보도 {len(c["sources"])}곳 · ' if len(c["sources"]) > 1 else ""
    when = fmt_date(it.get("published"))
    rv = [f'<div class="why">{e(c["why"])}</div>' if c.get("why") else "",
          f'<div class="body">{e(body)}</div>' if body else (f'<div class="body" style="color:var(--mute)">{e((c.get("summary") or "")[:260])}</div>' if c.get("summary") else ""),
          f'<ul class="pts">{pts}</ul>' if pts else "",
          f'<div class="us"><b>계측·검사 관점</b>{e(c["for_us"])}</div>' if c.get("for_us") else ""]
    rv = "".join(f'<div style="transition-delay:{500 + k * 160}ms">{x}</div>' for k, x in enumerate(x for x in rv if x))
    tags = "".join(f"<span>#{e(t)}</span>" for t in (c.get("tags") or [])[:3])
    return (f'<section class="s" data-k="{keys}"><article class="c">{vis}<div class="t">'
            f'<div class="k"><span class="pill{" mi" if is_mi else ""}">{"계측·검사" if is_mi else e(c["section"]["title"])}</span>'
            f'<span>{e(it.get("source"))}{" · " + e(when) if when else ""}</span>{tags}</div>'
            f'<h2>{_words(head)}</h2>' + (f'<div class="orig">{e(it["title"][:110])}</div>' if c.get("headline") else "")
            + f'<div class="rv">{rv}</div>'
            f'<div class="ft"><a class="go" href="{safe_url(it.get("orig") or it.get("link"))}" target="_blank" rel="noopener">원문 보기 ↗</a>'
            f'<span class="src">{e(rel)}{e(", ".join(c["sources"][1:3]))}</span></div></div></article></section>')


def _cover(week: str, rng: str, cards: list[dict], total: int, mi_n: int) -> str:
    tags = []
    for c in cards:
        tags += [t for t in c.get("tags", []) if t not in tags]
    chips = "".join(f"<span>#{e(t)}</span>" for t in tags[:7])
    return (f'<section class="s keep" id="cover"><article class="c cover"><div class="v">{_wafer(week)}<div class="beam"></div>'
            f'<div class="fig"><div class="num cnt" data-to="{total}">{total}</div><div class="lab">이번 주 모인 반도체 기사·논문</div></div></div>'
            f'<div class="t"><div class="rv"><div class="k" style="transition-delay:100ms">{e(week)} · {e(rng)}</div>'
            f'<h1 style="transition-delay:250ms">이번 주<br>반도체 핵심 {len(cards)}</h1>'
            f'<div class="sub" style="transition-delay:420ms">계측·검사 관련 {mi_n}건을 따로 표시했어요. 자동으로 넘어가고, 스페이스로 멈출 수 있어요.</div>'
            f'<div class="tags" style="transition-delay:560ms">{chips}</div></div></div></article></section>')


def _flow(flow: list[str], for_team: str | None, label: str) -> str:
    if not flow:
        return ""
    lis = "".join(f'<li style="transition-delay:{200 + k * 250}ms">{e(x)}</li>' for k, x in enumerate(flow))
    team = f'<div class="us" style="transition-delay:{300 + len(flow) * 250}ms"><b>{e(label)}</b>{e(for_team)}</div>' if for_team else ""
    return (f'<section class="s keep" id="flow"><article class="c full"><div class="t" style="justify-content:center">'
            f'<div class="k"><span class="pill">자동 정리</span></div><h2>{_words("이번 주 반도체 흐름")}</h2>'
            f'<ul class="flow rv" style="padding:0;margin:10px 0 0">{lis}</ul><div class="rv">{team}</div></div></article></section>')


def _mi(news: list[dict], papers: list[dict], angles: dict) -> str:
    if not news and not papers:
        return ""

    def item(k, it):
        body = it.get("ko_summary") or (it.get("summary") or "")[:200]
        pt = f'<div class="pt"><b>볼 포인트</b> {e(angles[it["id"]])}</div>' if angles.get(it["id"]) else ""
        return (f'<details style="transition-delay:{200 + k * 90}ms"><summary>{e(it["title"][:100])}'
                f'<small>{e(it.get("source"))} · {e(fmt_date(it.get("published")))}</small></summary>'
                f'<p>{e(body)}</p>{pt}<a href="{safe_url(it.get("orig") or it.get("link"))}" target="_blank" rel="noopener" class="src">원문 보기 ↗</a></details>')

    col = lambda t, xs, o: (f'<div><h3>{t} {len(xs)}</h3><div class="rv">{"".join(item(o + k, i) for k, i in enumerate(xs))}</div></div>' if xs else "")
    return (f'<section class="s" id="mi" data-k="mi"><article class="c full"><div class="t">'
            f'<div class="k"><span class="pill mi">계측·검사 픽</span><span>이번 주 모은 것 중에서 · 눌러서 펼치기</span></div>'
            f'<h2>{_words("계측·검사 픽")}</h2><div class="mil">{col("뉴스", news, 0)}{col("논문", papers, len(news))}</div>'
            f'</div></article></section>')


def page(app: dict, week: str, monday: date, cards: list[dict], data: dict, weeks: list[tuple[str, date]],
         flow: list[str] | None, for_team: str | None, team_label: str, news: list[dict], papers: list[dict], angles: dict,
         classic_href: str) -> str:
    from . import mi
    from .cards import week_range
    total = sum(len(s["items"]) for s in data["sections"])
    mi_n = len({i["id"] for s in data["sections"] for i in s["items"] if mi.is_mi(i)})
    slides = [_cover(week, week_range(monday), cards, total, mi_n), _flow(flow or [], for_team, team_label)]
    slides += [_card(n, len(cards), c) for n, c in enumerate(cards, 1)]
    slides.append(_mi(news, papers, angles))
    opts = "".join(f'<option value="{k}.html"{" selected" if k == week else ""}>{k} ({week_range(m)})</option>' for k, m in weeks)
    filters = "".join(f'<button class="f{" on" if k == "all" else ""}" data-k="{k}">{n}</button>'
                      for k, n in (("all", "전체"), ("mi", "계측·검사"), ("news", "뉴스"), ("paper", "논문")))
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>반도체 카드뉴스 모션 · {e(week)}</title>
<meta name="claude:search" content="반도체 주간 카드뉴스를 움직이는 슬라이드로 보는 페이지. 제목이 단어별로 올라오고 숫자가 세어지며 웨이퍼 위를 검사 빔이 훑는 그림 위로 기사 요약과 계측·검사 관점이 나타난다. 스토리처럼 자동으로 넘어가며 계측·검사, 뉴스, 논문으로 거를 수 있다.">
<link rel="stylesheet" href="{FONT}"><style>{CSS}</style></head><body>
<div class="bar"><div class="prog" id="prog"></div><div class="row"><div class="brand">반도체 카드뉴스<span>{e(week)} · {e(week_range(monday))}</span></div>
{filters}<button class="ic" id="prev" aria-label="이전">‹</button><button class="ic" id="play" aria-label="자동 넘김">❚❚</button><button class="ic" id="next" aria-label="다음">›</button>
<select id="wk" class="f" aria-label="주차">{opts}</select><a class="f" href="{e(classic_href)}" style="text-decoration:none">기존 카드</a></div></div>
<main class="deck" id="deck">{"".join(x for x in slides if x)}</main>
<div class="hint">← → 넘기기 · 스페이스 멈춤 · 손가락으로 밀기</div>
<script>{JS.replace("%SEC%", str(SECONDS))}</script></body></html>"""
