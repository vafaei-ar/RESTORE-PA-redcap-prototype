"""Real Chromium smoke run and screenshots of synthetic demo pages.

Run against a local Streamlit server. No patient data or credentials required.
AppTest separately exercises save/edit/validation behavior.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

PAGES = {
    "Overview":"Registry overview", "Work queue":"Work queue",
    "Patients":"Patient & episode workspace", "New entry":"New stroke episode",
    "Follow-up":"Follow-up worklist", "Reports":"Reports",
    "Data quality":"Data quality", "Data dictionary":"Prototype data dictionary",
    "Workflow":"Proposed workflow",
}

def main():
    out=Path("browser_artifacts")
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width,height in ((1440,1000),(1024,800)):
            page=browser.new_page(viewport={"width":width,"height":height})
            page.goto("http://127.0.0.1:8501",wait_until="domcontentloaded")
            expect(page.get_by_role("heading",name="Registry overview",exact=True)).to_be_visible(timeout=60000)
            # Exercise direct navigation via an overview action.
            page.get_by_role("button",name="View ehr linkage",exact=True).click()
            expect(page.get_by_role("heading",name="Work queue",exact=True)).to_be_visible(timeout=30000)
            page.get_by_role("button",name="Open episode",exact=True).click()
            expect(page.get_by_role("heading",name="Patient & episode workspace",exact=True)).to_be_visible(timeout=30000)
            for name,title in PAGES.items():
                sidebar=page.get_by_test_id("stSidebar")
                sidebar.get_by_text(name,exact=True).click()
                expect(page.get_by_role("heading",name=title,exact=True)).to_be_visible(timeout=30000)
                expect(page.get_by_test_id("stException")).to_have_count(0)
                page.screenshot(path=str(out/f"{width}_{name.lower().replace(' ','_')}.png"),full_page=True)
            page.close()
        browser.close()

if __name__=="__main__":
    main()
