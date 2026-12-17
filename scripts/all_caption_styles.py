"""Exercise the shipped renderer for every registered style at two and three rows."""
import cv2
import numpy as np
from playwright.sync_api import sync_playwright
from cuttoedit import env,learned_style as ls,caption_layout as layout

def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=env.chrome())
        page=browser.new_page(viewport={"width":1080,"height":1920})
        page.goto((env.ENGINE/"templates"/"stellar.html").as_uri())
        page.evaluate("async()=>{await Promise.all([...document.fonts].map(f=>f.load().catch(()=>null)))}")
        styles=page.evaluate("()=>['lit',...Object.keys(window.CAP)]")
        print(styles,flush=True)
        assert sorted(styles)==sorted(ls.ROW_STYLES)
        page.add_style_tag(content="[data-cte-caption] * {text-shadow:none!important; box-shadow:none!important;background-color:transparent!important}")
        for style in styles:
            for n in (2,3):
                lines=[dict(y=.45+i*.092,height=.03) for i in range(n)]
                rows=layout.initial(lines)
                cue=dict(t0=0,t1=3,words=[dict(w=s,t=i*.12) for i,s in enumerate("ONE TWO RED FOX RAN FAR".split())])
                plan=dict(captions=[cue],caption_style=style)
                for attempt in range(3):
                    plan["caption_rows"]=rows
                    frames=[]
                    for time in (1.,1.7,2.4):
                        actual=page.evaluate("""([p,t])=>{
                            window.render(p,t,'back');window.render(p,t,'front');
                            return [...document.querySelectorAll('.capsline')].map(r=>[...r.children].map(w=>w.textContent.trim().toUpperCase()))
                        }""",[plan,time])
                        assert len(actual)==n and sum(actual,[])=="ONE TWO RED FOX RAN FAR".split(),(style,actual)
                        ink=cv2.imdecode(np.frombuffer(page.screenshot(omit_background=True),np.uint8),-1)
                        matte=cv2.cvtColor(ink[:,:,3],cv2.COLOR_GRAY2BGR)
                        measured=ls.measure(ink,matte,n)
                        assert "lines" in measured,(style,measured)
                        frames.append(measured)
                    result=layout.evaluate(frames,lines)
                    if result["status"]!="adjust":
                        break
                    rows=layout.refine(rows,result)
                assert result["status"]=="pass",(style,result)
            print(style,"geometry OK",flush=True)
        browser.close()

if __name__=="__main__":
    main()
