"""Short-lived Chromium review worker. Only receives the preview over stdin."""

import base64
import json
import os
import sys
import shutil
from playwright.sync_api import sync_playwright, Error

AUDIT = r"""() => {
 const issues=[], rect=e=>e.getBoundingClientRect(), visible=e=>rect(e).width && rect(e).height && getComputedStyle(e).visibility!=='hidden';
 const contrast=[];
 const h=document.querySelector('h1');
 if (!h || !visible(h) || !h.textContent.trim()) issues.push("Missing visible h1");
 else if(rect(h).top>innerHeight || rect(h).bottom<0) issues.push("Headline outside initial viewport");
 if(document.documentElement.scrollWidth>innerWidth+2) issues.push("Horizontal overflow");
 const labels=[...document.querySelectorAll("nav a,nav button,h1")].filter(visible).slice(0,24);
 if(labels.some((a,i)=>labels.slice(i+1).some(b=>{
   let x=rect(a),y=rect(b);
   return !a.contains(b)&&!b.contains(a)&&Math.min(x.right,y.right)-Math.max(x.left,y.left)>3&&Math.min(x.bottom,y.bottom)-Math.max(x.top,y.top)>3
 }))) issues.push("Navigation or title overlap");
 if([...document.links].some(a=>a.getAttribute("href")==="#" || (a.hash&&!document.getElementById(a.hash.slice(1))))) issues.push("Broken anchor link");
 const lum=s=>{
   if(!s.startsWith('rgb('))return null;
   return s.match(/[0-9.]+/g).slice(0,3).reduce((r,x,i)=>{
    let v=x/255;return r+[.2126,.7152,.0722][i]*(v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
   },0)
 };
 for(const el of [...document.querySelectorAll('h1,h2,p,button,a')].slice(0,45)){
   if(!visible(el)||!el.textContent.trim())continue;
   const s=getComputedStyle(el),fg=lum(s.color);
   let bg=null;
   for(let p=el;p;p=p.parentElement){
     const b=getComputedStyle(p);
     if(b.backgroundImage!=='none')break;
     bg=lum(b.backgroundColor);if(bg!==null||b.backgroundColor!=='rgba(0, 0, 0, 0)')break;
   }
   if(bg!==null&&fg!==null&&(Math.max(bg,fg)+.05)/(Math.min(bg,fg)+.05)<(parseFloat(s.fontSize)>=24?3:4.5)){
     const id=el.id?"#"+el.id:el.classList.length?"."+el.classList[0]:"";
     issues.push("Low contrast on "+el.tagName+id.slice(0,42));
     const path=[];
     for(let n=el;n&&n!==document.body;n=n.parentElement){
       path.unshift([...n.parentElement.children].indexOf(n)+1);
     }
     if(path.length)contrast.push([path,document.documentElement.dataset.theme||'',bg>0.17912878475?"black":"white"]);
   }
 }
 return {issues,contrast};
}"""
# Playwright visibility alone includes translated drawers outside the viewport.
TARGETS = r"""els=>els.map((e,i)=>{
 const r=e.getBoundingClientRect(),s=getComputedStyle(e);
 if(!r.width||!r.height||r.right<=0||r.left>=innerWidth||e.closest('[inert],[hidden],[aria-hidden=true]')||
   e.matches(':disabled,[aria-disabled=true],[aria-selected=true]')||s.visibility!=='visible'||s.pointerEvents==='none'||+s.opacity===0)return null;
 const x=(Math.max(0,r.left)+Math.min(innerWidth,r.right))/2,y=(Math.max(0,r.top)+Math.min(innerHeight,r.bottom))/2;
 const onScreen=r.bottom>0&&r.top<innerHeight;
 if(onScreen&&!e.contains(document.elementFromPoint(x,y)))return null;
 const name=(e.getAttribute('aria-label')||e.innerText||e.id||e.tagName).trim().slice(0,50);
 return {i,name,score:(onScreen?0:4)+(e.hasAttribute('aria-expanded')?0:e.hasAttribute('aria-pressed')?1:2)};
}).filter(Boolean).sort((a,b)=>a.score-b.score).slice(0,6)"""
STATE = """()=>[document.documentElement.className,document.documentElement.dataset.theme,document.body.className,document.body.innerHTML.slice(0,200000),location.hash,[...document.querySelectorAll('input,select,textarea')].map(x=>[x.value,x.checked])]"""


def probe(frame, page, width):
    buttons = frame.locator(
        "button,[role=button],[role=switch],[role=tab],input[type=button],input[type=checkbox]"
    )
    attempts = []
    for candidate in buttons.evaluate_all(TARGETS):
        btn = buttons.nth(candidate["i"])
        try:
            btn.scroll_into_view_if_needed(timeout=550)
            btn.click(trial=True, timeout=650)
            before = frame.evaluate(STATE)
            btn.click(timeout=850)
            attempts.append(candidate["name"])
            for delay in (100, 250, 400):
                page.wait_for_timeout(delay)
                if frame.evaluate(STATE) != before:
                    return dict(
                        width=width,
                        changed=True,
                        control=candidate["name"],
                        tested=attempts,
                    )
        except Error:
            continue
    return dict(width=width, changed=False, control="", tested=attempts)


def inspect(document):
    with sync_playwright() as pw:
        exe = os.getenv("NEXUS_TEST_CHROMIUM")
        choices = (
            [{"executable_path": exe}]
            if exe
            else (
                [{"channel": "msedge"}, {"channel": "chrome"}, {}]
                if sys.platform == "win32"
                else [{"channel": "chrome"}]
                + (
                    [{"executable_path": shutil.which("chromium")}]
                    if shutil.which("chromium")
                    else []
                )
                + [{}]
            )
        )
        if os.getenv("NEXUS_REVIEW_BROWSER") == "bundled":
            choices = [{}]
        elif sys.platform == "win32" and not exe:
            choices = [{}, {"channel": "msedge"}, {"channel": "chrome"}]
        opened = False
        for opt in choices:
            try:
                browser = pw.chromium.launch(
                    **opt, timeout=8000, chromium_sandbox=sys.platform == "win32"
                )
                opened = True
                try:
                    result = measure(browser, document)
                    result["engine"] = opt.get("channel", "Chromium")
                    return result
                finally:
                    try:
                        browser.close()
                    except Error:
                        pass
            except Error:
                continue
        message = (
            "Review browser stopped during testing."
            if opened
            else "No review browser could start."
        )
        return dict(
            widths=[],
            clicks=0,
            images=[],
            issues=[message + " Run SETUP-REVIEW.cmd, then Recheck locally."],
        )


def measure(browser, document):
    issues, images, widths = [], [], []
    clicks = 0
    colors = {}
    probes = []
    context = browser.new_context(
        offline=True,
        accept_downloads=False,
        service_workers="block",
        reduced_motion="reduce",
    )
    context.route("**/*", lambda r: r.abort())
    page = context.new_page()
    for width in (360, 768, 1366):
        page.set_viewport_size(dict(width=width, height=800))
        page.set_default_timeout(4500)

        def on_error(e):
            if len(issues) < 15:
                issues.append(f"{width}px JS: {str(e)[:120]}")

        def on_dialog(dialog):
            dialog.dismiss()

        page.on("pageerror", on_error)
        page.on("dialog", on_dialog)
        try:
            page.set_content(
                '<body style="margin:0"><iframe sandbox="allow-scripts" style="width:100%;height:100vh;border:0;display:block"></iframe></body>'
            )
            page.evaluate(
                """doc=>new Promise(resolve=>{const f=document.querySelector('iframe');f.onload=()=>resolve(true);f.srcdoc=doc})""",
                document,
            )
            frame = page.frames[1]
            page.wait_for_timeout(220)
            widths.append(width)
            result = frame.evaluate(AUDIT)
            issues.extend(f"{width}px {m}" for m in result["issues"])
            for path, theme, color in result["contrast"]:
                if (
                    color in ("black", "white")
                    and isinstance(theme, str)
                    and (not theme or (theme.isalnum() and len(theme) < 32))
                    and 0 < len(path) <= 18
                    and all(type(i) == int and 0 < i < 1000 for i in path)
                ):
                    colors.setdefault((tuple(path), theme), set()).add(color)
            images.append(
                base64.b64encode(page.screenshot(type="jpeg", quality=58)).decode()
            )
            check = probe(frame, page, width)
            probes.append(check)
            if check["changed"]:
                clicks += 1
            elif check["tested"]:
                issues.append(
                    f"{width}px no button state change detected on "
                    + ", ".join(check["tested"])[:120]
                )
            else:
                issues.append(f"{width}px no reachable button found")
        except Error:
            issues.append(f"{width}px unable to finish inspection")
        finally:
            page.remove_listener("pageerror", on_error)
            page.remove_listener("dialog", on_dialog)
            page.set_content("<body></body>")
    return dict(
        probes=probes,
        contrast=[
            (f'html[data-theme="{theme}"] body' if theme else "body")
            + "".join(f" > :nth-child({i})" for i in path)
            + " { color: "
            + next(iter(values))
            + " !important; }"
            for (path, theme), values in colors.items()
            if len(values) == 1
        ],
        widths=widths,
        images=images,
        issues=list(dict.fromkeys(issues))[:15],
        clicks=clicks,
    )


if __name__ == "__main__":
    sys.stdout.buffer.write(
        json.dumps(inspect(sys.stdin.buffer.read().decode())).encode("utf-8")
    )
