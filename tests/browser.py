"""Optional real-browser acceptance run. Install Playwright and Chromium first."""
from playwright.sync_api import sync_playwright
import sys


with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (1280, 412):
        page = browser.new_page(viewport={'width': width, 'height': 900})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto('http://127.0.0.1:8765/')
        if width == 1280:
            key = sys.stdin.read().strip()
        page.fill('#token', key)
        page.click('#enter')
        page.wait_for_selector('#connect', state='hidden')
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
        page.click('[data-name=area]')
        for x, y in [(43, 55), (137, 60), (105, 140)]:
            page.click('#map', position={'x': x, 'y': y})
        page.click('#apply')
        page.wait_for_function("document.querySelector('#status').textContent.includes('m²')")
        page.click('#save')
        page.wait_for_function("document.querySelector('#status').textContent.includes('revision')")
        page.click('#walk')
        page.wait_for_selector('#view', state='visible')
        page.keyboard.press('ArrowUp')
        page.click('#plan')
        page.click('#projects')
        page.click('#new')
        page.wait_for_selector('#library', state='hidden')
        page.click('#projects')
        page.locator('#list button').first.click()
        page.wait_for_selector('#library', state='hidden')
        assert page.input_value('#title') == 'Orchard terrace'
        page.click('#export')
        with page.expect_download() as down:
            page.click('[data-export=svg]')
        assert down.value.suggested_filename == 'site.svg'
        assert not errors, errors
        page.close()
    browser.close()
