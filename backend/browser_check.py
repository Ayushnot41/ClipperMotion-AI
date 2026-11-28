"""Exercise the shipped studio against a running backend and retain its downloaded MP4."""
import re
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

output=Path("verification")
output.mkdir(exist_ok=True)
source=output/"source.mp4"
subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=12",
                "-f","lavfi","-i","sine=frequency=330","-t","3","-c:v","libx264","-c:a","aac",
                "-y",str(source)],check=True)
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    page=browser.new_page(accept_downloads=True)
    page.set_default_timeout(60000)
    page.goto("http://localhost:3000/login")
    page.get_by_role("textbox",name="email").fill("ci@example.test")
    page.get_by_role("button",name="Continue with email").click()
    page.wait_for_function("Boolean(localStorage.getItem('clippermotion_user_v1'))")
    page.goto("http://localhost:3000/dashboard")
    page.locator('input[type="file"]').set_input_files(str(source))
    page.get_by_role("button",name="Get free clips",exact=True).click()
    page.wait_for_url(re.compile(r"/projects/[a-f0-9]{32}$"),timeout=150000)
    page.locator('a[href^="/editor/"]').first.click()
    page.wait_for_selector("video")
    page.locator("video").first.evaluate("(v) => {v.muted=true; return v.play()}")
    page.wait_for_function("document.querySelector('video').currentTime > 0.1")
    name=page.locator("input").first
    name.fill("Verified studio clip")
    page.get_by_role("button",name=re.compile("Export \\(No Watermark\\)",re.I)).click()
    page.get_by_role("button",name=re.compile("1080p Full HD")).click()
    link=page.locator("a[download]").last
    with page.expect_download() as download:
        link.click()
    dest=output/"clippermotion-studio-1080p.mp4"
    download.value.save_as(str(dest))
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(dest),"-f","null","-"],check=True)
    browser.close()
