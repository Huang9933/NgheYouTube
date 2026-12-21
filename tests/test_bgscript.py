"""Checks the iPhone background-play script (embedded in BackgroundScript.swift) in headless Chrome.
Simulates the screen turning off by faking Document.prototype.hidden before the script loads."""
import re, sys, io, wave, base64
from playwright.sync_api import sync_playwright

swift = open(sys.argv[1], encoding='utf-8').read()
src = re.search(r'#"""\n(.*?)\n"""#', swift, re.S).group(1)

buf = io.BytesIO()
with wave.open(buf, 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b'\0\0' * 8000 * 60)
wav = 'data:audio/wav;base64,' + base64.b64encode(buf.getvalue()).decode()
FAKE = "window.__fake=false;Object.defineProperty(Document.prototype,'hidden',{get(){return window.__fake},configurable:true});"
results = []
def check(n, ok):
    results.append(ok); print(('PASS ' if ok else 'FAIL ') + n)

with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
    pg = br.new_page()
    pg.add_init_script(FAKE)
    pg.add_init_script(src)
    html = f"<audio id=a src='{wav}'></audio><script>window.pageSaw=0;document.addEventListener('visibilitychange',()=>pageSaw++);</script>"
    pg.route('https://test.local/', lambda r: r.fulfill(status=200, body=html, content_type='text/html'))
    pg.goto('https://test.local/')
    a = "document.getElementById('a')"
    pg.evaluate(f"{a}.play()"); pg.wait_for_timeout(300)
    def hide(on):
        pg.evaluate(f"window.__fake={'true' if on else 'false'}; document.dispatchEvent(new Event('visibilitychange'))")
    hide(True)
    check('B1 trang/YouTube luôn thấy "đang hiện"', pg.evaluate("document.hidden===false && document.visibilityState==='visible' && pageSaw===0"))
    pg.evaluate(f"setTimeout(()=>{a}.pause(),100)"); pg.wait_for_timeout(1500)
    check('B2 iPhone dừng ngay khi tắt màn hình -> tự phát lại', pg.evaluate(f"!{a}.paused"))
    pg.wait_for_timeout(3000)
    pg.evaluate(f"{a}.pause()"); pg.wait_for_timeout(3500)
    check('B3 bấm dừng ở màn hình khóa (sau vài giây) -> giữ dừng', pg.evaluate(f"{a}.paused"))
    hide(False); pg.evaluate(f"{a}.play()"); pg.wait_for_timeout(300)
    pg.evaluate(f"{a}.pause()"); pg.wait_for_timeout(200); hide(True); pg.wait_for_timeout(1500)
    check('B4 dừng xảy ra trước khi báo tắt màn hình -> vẫn phát lại', pg.evaluate(f"!{a}.paused"))
    hide(False); pg.wait_for_timeout(3500); pg.evaluate(f"{a}.pause()"); pg.wait_for_timeout(1500)
    check('B5 đang mở app mà bấm dừng -> giữ dừng', pg.evaluate(f"{a}.paused"))
    pg.evaluate(src)
    check('B6 chạy 2 lần không lỗi', pg.evaluate("window.__ngheBG===1"))
    br.close()
print(f"{sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)
