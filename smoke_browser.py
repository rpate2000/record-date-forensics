"""Optional end-to-end check: install Playwright and set CHROMIUM if needed."""
from pathlib import Path
import csv
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    args={"headless":True}
    if "CHROMIUM" in os.environ:
        args["executable_path"]=os.environ["CHROMIUM"]
    browser=pw.chromium.launch(**args)
    for width in (360,768,1440):
        page=browser.new_page(viewport={"width":width,"height":1000})
        exceptions=[]
        page.on("pageerror",lambda error: exceptions.append(str(error)))
        page.goto((Path(__file__).resolve().parent/"index.html").as_uri())
        assert page.locator("#coverage").inner_text()=="315,484 versions · 36 corporate actions"
        assert page.locator("#gross").inner_text()=="$4,100.14"
        assert page.locator("#net").inner_text()=="+$463.98"
        assert page.locator("#history tr").count()==4
        assert page.get_by_text("Future effective · excluded").is_visible()
        assert page.get_by_text("Arrived after 12:00 · deferred").is_visible()
        page.locator("#filter").select_option("stock")
        assert page.locator("#event option").count()==12
        assert page.locator("#case-id").inner_text().endswith("CA-103")
        assert page.locator("#book-change").inner_text().endswith("(+18 sh.).")
        assert "3/4 share" in page.locator("#remainder").inner_text()
        with page.expect_download() as download_info:
            page.get_by_role("button",name="Download exhibit CSV").click()
        out=download_info.value
        assert out.suggested_filename=="CA-103-B00001-exhibit.csv"
        with Path(out.path()).open(newline="") as file:
            rows=list(csv.DictReader(file))
        assert len(rows)==4 and rows[2]["effective_day"]=="1" and rows[2]["used_1200"]=="0"
        assert rows[1]["used_1200"]=="1" and rows[1]["corrected_amount"]=="93"
        page.locator("#book").select_option(index=1)
        assert "B00001" not in page.locator("#book-change").inner_text()
        page.locator("#event").select_option(index=1)
        assert page.locator("#case-id").inner_text().endswith("CA-106")
        assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
        assert not exceptions, exceptions
        if width==1440:
            page.screenshot(path="/tmp/record-date-forensics.png")
        page.close()
    browser.close()
print("Browser verified at 360, 768 and 1440 px: witness, stock filter, CSV, overflow and console.")
