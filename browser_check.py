"""Check the same interactions locally, in CI, or against GitHub Pages."""
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8000/"
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (390,1440):
        page = browser.new_page(viewport={"width":width,"height":900})
        assert page.goto(url).ok
        assert page.locator("#risk").inner_text()=="0.24%"
        page.locator("#fault").click()
        assert page.locator("#risk").inner_text()=="Withheld"
        page.locator('[data-h="20"]').click()
        assert page.locator(".state").all_inner_texts()==["Show","Warn","Withhold"]
        page.locator('[data-h="36"]').click()
        assert page.locator(".state").all_inner_texts()==["Show"]*3
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
    browser.close()
print("Desktop and mobile replay passed.")
