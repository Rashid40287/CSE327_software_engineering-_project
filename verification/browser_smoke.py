"""Optional browser smoke test. Start a fresh server and install playwright + Chromium.
Run from project root: python verification/browser_smoke.py
Set AP_BASE_URL or AP_CHROMIUM to override defaults.
"""
import os
import hashlib
from urllib.parse import urljoin
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
base=os.getenv("AP_BASE_URL","http://127.0.0.1:8000")
output=Path(os.getenv("AP_SCREENSHOT_DIR","verification/ui_screenshots"))
output.mkdir(parents=True,exist_ok=True)

with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.getenv("AP_CHROMIUM") or None,headless=True,args=["--no-sandbox"])
 page=browser.new_page(viewport={"width":1440,"height":1050},device_scale_factor=1)
 errors=[]
 page.on("pageerror",lambda e: errors.append(str(e)))
 page.goto(base+"/plan",wait_until="networkidle")
 expect(page.get_by_role("button", name="Ground Floor",exact=True)).to_be_visible()
 page.get_by_role("searchbox").nth(0).fill("Information desk")
 page.get_by_role("button",name="Information desk Ground Floor").click()
 page.get_by_role("searchbox").fill("NAC 311")
 page.get_by_role("button",name="NAC 311 / Exam hall Floor 3").click()
 page.get_by_text("Step-free",exact=True).click()
 page.get_by_role("button",name="Find route").click()
 expect(page.get_by_role("heading",name="Route found")).to_be_visible()
 expect(page.get_by_text("Take NAC Lift 1A to Floor 3.")).to_be_visible()
 expect(page.locator("svg[aria-label='Map of Ground Floor'] .route-line polyline").first).to_be_visible()
 page.screenshot(path=str(output/"ground.png"),full_page=True)
 page.get_by_role("button",name="Floor 3 on your route").click()
 expect(page.locator("svg[aria-label='Map of Floor 3'] .route-line polyline").first).to_be_visible()
 page.get_by_role("button",name="Zoom in").click()
 expect(page.get_by_text("150% · Scroll to pan")).to_be_visible()
 page.screenshot(path=str(output/"floor3.png"),full_page=True)
 page.get_by_role("button",name="Fit").click()
 # mobile
 page.set_viewport_size({"width":390,"height":844})
 page.screenshot(path=str(output/"mobile.png"),full_page=True)
 assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"), "Horizontal page overflow"
 # Floor 2 regression: search through the shifted classroom row, then inspect
 # the rendered SVG asset bytes and the start/end coordinates in the route line.
 page.set_viewport_size({"width":1440,"height":1050})
 page.goto(base+"/plan",wait_until="networkidle")
 page.get_by_role("searchbox").nth(0).fill("NAC 202")
 page.get_by_role("button",name="NAC 202 Floor 2",exact=True).click()
 page.get_by_role("searchbox").fill("SAC 214")
 page.get_by_role("button",name="SAC 214 Floor 2",exact=True).click()
 page.get_by_text("Step-free",exact=True).click()
 page.get_by_role("button",name="Find route").click()
 expect(page.get_by_role("heading",name="Route found")).to_be_visible()
 floor2=page.locator("svg[aria-label='Map of Floor 2']")
 line=floor2.locator(".route-line polyline").first
 expect(line).to_be_visible()
 coords=line.get_attribute("points").split()
 assert float(coords[0].split(",")[0]) == 433
 assert float(coords[-1].split(",")[0]) == 557
 url=floor2.locator("image").get_attribute("href")
 assert "NSU-Floor2-aligned" in url
 expect(page.get_by_text("Aligned map",exact=True)).to_be_visible()
 response=page.request.get(urljoin(base,url))
 assert response.ok
 approved=Path("backend/campus/map_data/nsu_v7/NSU-Floor2-aligned.svg").read_bytes()
 assert hashlib.sha256(response.body()).digest()==hashlib.sha256(approved).digest()
 page.screenshot(path=str(output/"floor2.png"),full_page=True)
 page.get_by_role("button",name="Zoom in").click()
 page.get_by_role("button",name="Zoom in").click()
 expect(page.get_by_text("200% · Scroll to pan")).to_be_visible()
 pane=page.get_by_label("Scrollable floor plan")
 pane.evaluate("(el) => { el.scrollLeft=(el.scrollWidth-el.clientWidth)/2; el.scrollTop=el.scrollHeight*0.29; }")
 page.screenshot(path=str(output/"floor2_zoom.png"),full_page=True)
 assert not errors, errors
 print("PASS: Chromium search, step-free routes, floor switch, overlay, zoom, mobile overflow, Floor 2 SVG bytes and route endpoints, no JS errors")
 browser.close()
