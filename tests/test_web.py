"""End-to-end tests of the Nghe YouTube web page with a mocked YouTube player and API.
Run: python3 -I test_web.py <site_dir>    (prints PASS/FAIL per check, exit 1 on any failure)"""
import json, os, re, sys, threading, time, functools, http.server, urllib.parse
from playwright.sync_api import sync_playwright

SITE = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
MOCK = open(os.path.join(HERE, 'mock_yt.js'), encoding='utf-8').read()
PORT = 8765
ORIGIN = f'http://localhost:{PORT}'
results = []

def check(name, ok, info=''):
    results.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  -> ' + str(info)))

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=SITE))
threading.Thread(target=srv.serve_forever, daemon=True).start()

api_log = []
PNG = bytes.fromhex('89504e470d0a1a0a0000000d4948445200000001000000010806000000'
                    '1f15c4890000000d49444154789c6360f8cfc0000003010100c9fe92ef0000000049454e44ae426082')
MINE1 = [f'V{n:010d}' for n in range(120)]

def api_route(route):
    req = route.request
    u = urllib.parse.urlparse(req.url)
    q = dict(urllib.parse.parse_qsl(u.query))
    path = u.path.rsplit('/', 1)[-1]
    api_log.append((path, q, req.headers.get('authorization', '')))
    body = {}
    if req.headers.get('authorization', '') in ('', 'Bearer expired'):
        return route.fulfill(status=401, body='{"error":{"message":"bad"}}', content_type='application/json')
    if path == 'channels':
        body = {'items': [{'snippet': {'title': 'Lê Hoàng', 'thumbnails': {'default': {'url': 'https://i.ytimg.com/me.jpg'}}},
                           'contentDetails': {'relatedPlaylists': {'likes': 'LLabcdefghijk'}}}]}
    elif path == 'playlists' and q.get('mine'):
        body = {'items': [{'id': 'PLmine1aaaaaa', 'snippet': {'title': 'Truyện ma', 'thumbnails': {}}, 'contentDetails': {'itemCount': 120}},
                          {'id': 'PLmine2bbbbbb', 'snippet': {'title': 'Nhạc', 'thumbnails': {}}, 'contentDetails': {'itemCount': 3}}]}
    elif path == 'playlists':
        body = {'items': [{'snippet': {'title': {'PLmine1aaaaaa': 'Truyện ma', 'PLmine2bbbbbb': 'Nhạc'}.get(q.get('id'), 'X')}}]}
    elif path == 'playlistItems':
        ids = MINE1 if q['playlistId'] == 'PLmine1aaaaaa' else ['MMMMMMMMMM1', 'MMMMMMMMMM2', 'MMMMMMMMMM3']
        start = int(q.get('pageToken') or 0)
        page = ids[start:start + 50]
        body = {'items': [{'snippet': {'title': 'Tập ' + i, 'resourceId': {'videoId': i}}} for i in page]}
        if start + 50 < len(ids): body['nextPageToken'] = str(start + 50)
        body['items'].append({'snippet': {'title': 'Deleted video', 'resourceId': {'videoId': 'DDDDDDDDDDD'}}}) if start == 0 else None
    elif path == 'search':
        body = {'items': [{'id': {'kind': 'youtube#video', 'videoId': 'SSSSSSSSSSS'}, 'snippet': {'title': 'Truy&#7879;n ma &amp; hay', 'channelTitle': 'Kênh A', 'thumbnails': {}}},
                          {'id': {'kind': 'youtube#playlist', 'playlistId': 'PLmine2bbbbbb'}, 'snippet': {'title': 'Nhạc hay', 'channelTitle': 'Kênh B', 'thumbnails': {}}}]}
    route.fulfill(status=200, body=json.dumps(body), content_type='application/json', headers={'access-control-allow-origin': '*'})

def oembed_route(route):
    u = urllib.parse.urlparse(route.request.url)
    target = dict(urllib.parse.parse_qsl(u.query)).get('url', '')
    m = re.search(r'v=([\w-]{11})', target)
    title = ('Oembed ' + m.group(1)[:3]) if m else 'Playlist thử'
    route.fulfill(status=200, body=json.dumps({'title': title}), content_type='application/json', headers={'access-control-allow-origin': '*'})

auth_urls = []
def setup(ctx):
    ctx.route('https://www.youtube.com/iframe_api', lambda r: r.fulfill(status=200, body=MOCK, content_type='text/javascript'))
    ctx.route(re.compile(r'https://www\.youtube\.com/oembed.*'), oembed_route)
    ctx.route(re.compile(r'https://noembed\.com/.*'), lambda r: r.fulfill(status=500, body=''))
    ctx.route(re.compile(r'https://www\.googleapis\.com/youtube/v3/.*'), api_route)
    ctx.route(re.compile(r'https://i\.ytimg\.com/.*'), lambda r: r.fulfill(status=200, body=PNG, content_type='image/png'))
    def acc(r):
        auth_urls.append(r.request.url)
        r.fulfill(status=200, body='<html>google</html>', content_type='text/html')
    ctx.route(re.compile(r'https://accounts\.google\.com/.*'), acc)

def calls(page, name=None):
    c = page.evaluate('window.__calls || []')
    return [x for x in c if name is None or x[0] == name]

def wait(page, js, timeout=5000):
    try:
        page.wait_for_function(js, timeout=timeout); return True
    except Exception:
        return False

def submit(page, text):
    page.fill('#q', text); page.press('#q', 'Enter')

with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    # ---------------- web mode ----------------
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
    setup(ctx)
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.goto(ORIGIN + '/')
    check('T1 trang mở, trình phát sẵn sàng', wait(page, 'window.__player && ready'))
    check('T1 Gần đây trống có hướng dẫn', 'Dán link video' in page.inner_text('#list'))
    page.screenshot(path='/tmp/ny_0_empty.png')

    # T2 single link with t=
    page.fill('#q', 'https://youtu.be/AAAAAAAAAAA?t=90')
    check('T2 nút đổi thành Phát khi dán link', page.inner_text('#go') == 'Phát')
    page.press('#q', 'Enter')
    check('T2 phát video đúng mã, từ giây 90', wait(page, "__calls.some(c => c[0]=='loadVideoById' && c[1]=='AAAAAAAAAAA' && c[2]==90)"))
    check('T2 hiện tiêu đề', wait(page, "document.querySelector('#now').textContent.includes('Tiêu đề AAA')"))
    check('T2 lưu vào Gần đây', wait(page, "S.hist[0] && S.hist[0].id=='AAAAAAAAAAA'"))
    check('T2 nút giữa là Dừng khi đang phát', wait(page, "document.querySelector('#pp').innerHTML.includes('M7 5h3.5')"))

    # T3 resume after reload
    page.evaluate("__player.__setTime(300); savePos()")
    page.reload()
    check('T3 mở lại: nạp sẵn video cũ đúng giây 300', wait(page, "__calls.some(c => c[0]=='cueVideoById' && c[1]=='AAAAAAAAAAA' && c[2]==300)"))
    check('T3 không tự phát khi mở lại', page.evaluate('__player.state') in (5, -1))
    page.click('#pp')
    check('T3 bấm phát -> phát tiếp', wait(page, '__player.state==1 && __player.getCurrentTime() >= 299'))

    # T4 playlist link without login
    submit(page, 'https://www.youtube.com/watch?v=BBBBBBBBBBB&list=PLtest123456')
    check('T4 nạp danh sách bằng trình phát', wait(page, "__calls.some(c => c[0]=='cuePlaylist' && c[1]=='PLtest123456')"))
    check('T4 nhảy tới đúng tập B (vị trí 1)', wait(page, "__calls.some(c => c[0]=='playVideoAt' && c[1]==1) && cur.id=='BBBBBBBBBBB'"))
    check('T4 tab Các tập hiện 3 tập', wait(page, "document.querySelectorAll('#list .row').length==3 && tab=='eps'"))
    check('T4 tên tập lấy được', wait(page, "document.querySelector('#list').textContent.includes('Oembed CCC')"))
    check('T4 tên playlist', wait(page, "document.querySelector('#lh').textContent.includes('Playlist thử')"))
    check('T4 tập đang nghe được tô màu', wait(page, "document.querySelector('#list .row.on .t') && document.querySelector('#list .row.on').dataset.i=='1'"))
    check('T4 số tập trên tab', page.inner_text('#ne') == '3')
    page.screenshot(path='/tmp/ny_1_eps.png')

    # T5 next / prev
    page.click('#next')
    check('T5 Tập sau -> C', wait(page, "cur.id=='CCCCCCCCCCC'"))
    check('T5 hết tập cuối thì nút Tập sau bị khóa', wait(page, "document.querySelector('#next').disabled"))
    page.click('#prev')
    check('T5 Tập trước -> B', wait(page, "cur.id=='BBBBBBBBBBB'"))
    # T5b resume per episode inside playlist: A was at 300 -> play A from list
    page.click("#list .row[data-i='0']")
    check('T5b bấm tập A trong danh sách -> nghe tiếp từ giây 300', wait(page, "cur.id=='AAAAAAAAAAA' && __calls.some(c => c[0]=='seekTo' && c[1]==300)"))
    # T6 auto advance A -> B when A ends
    page.evaluate("__player.__setTime(599.7)")
    check('T6 hết tập tự sang tập sau', wait(page, "cur.id=='BBBBBBBBBBB'", 4000))
    check('T6 Gần đây nhớ thuộc playlist', page.evaluate("hget('BBBBBBBBBBB').list") == 'PLtest123456')

    # T7 speed
    page.click('#spd'); page.click("#sh [data-r='1.5']")
    check('T7 đặt tốc độ 1,5×', wait(page, "__calls.some(c => c[0]=='setPlaybackRate' && c[1]==1.5)") and page.inner_text('#spd') == '1,5×')
    page.click('#next')
    check('T7 tập mới vẫn giữ 1,5×', wait(page, "cur.id=='CCCCCCCCCCC' && __player.rate==1.5"))

    # T8 sleep timer
    page.click('#slp'); page.click("#sh [data-m='15']")
    check('T8 hẹn 15 phút hiện trên nút', "15'" in page.inner_text('#slp'))
    page.evaluate("sleep.until = Date.now() + 300")
    check('T8 hết giờ thì tự dừng', wait(page, "__player.state==2 && !sleep.until", 3000))
    page.click('#pp')
    page.evaluate("sleep.end = true; __player.__setTime(__player.getDuration() - 1.5)")
    check('T9 hẹn "hết tập này": dừng trước khi sang tập mới', wait(page, "__player.state==2 && !sleep.end", 4000) and page.evaluate("cur.id") == 'CCCCCCCCCCC')

    # T10 search without login
    submit(page, 'truyen ma')
    check('T10 tìm khi chưa đăng nhập -> mời đăng nhập', wait(page, "tab=='search' && document.querySelector('#list').textContent.includes('Đăng nhập Google để tìm')"))

    # T11 login (web redirect flow)
    page.click('#acct')
    check('T11 có sẵn Client ID trong trang -> chuyển thẳng tới Google', wait(page, "location.host=='accounts.google.com'", 5000) and '334321809016-' in auth_urls[-1])
    page.goto(ORIGIN + '/'); wait(page, 'ready')
    page.click('#gear'); page.fill('#cw', '123-web.apps.googleusercontent.com'); page.click('#sv')
    page.click('#acct')
    check('T11 chuyển sang trang đăng nhập Google', wait(page, "location.host=='accounts.google.com'", 5000) or len(auth_urls) > 0, auth_urls)
    au = urllib.parse.urlparse(auth_urls[-1]) if auth_urls else None
    aq = dict(urllib.parse.parse_qsl(au.query)) if au else {}
    check('T11 tham số đăng nhập đúng', aq.get('client_id') == '123-web.apps.googleusercontent.com' and aq.get('redirect_uri') == ORIGIN + '/' and aq.get('response_type') == 'token' and 'youtube.readonly' in aq.get('scope', ''), aq)
    page.goto(ORIGIN + '/#access_token=tokWEB&token_type=Bearer&expires_in=3599&state=' + aq.get('state', ''))
    check('T11 nhận token, xóa phần # trên địa chỉ', wait(page, "S.tok && S.tok.t=='tokWEB' && !location.hash"))
    check('T11 hiện tên tài khoản', wait(page, "document.querySelector('#acct').textContent.includes('Hoàng')"))
    check('T11 gọi API kèm token', any(a[2] == 'Bearer tokWEB' for a in api_log))
    page.goto(ORIGIN + '/#access_token=evil&expires_in=3599&state=wrong')
    check('T11 token sai mã state bị từ chối', page.evaluate("S.tok.t") == 'tokWEB' if wait(page, 'ready') else False)

    # T12 my playlists
    page.click("#tabs [data-t='mine']")
    check('T12 Playlist của tôi: thích + 2 playlist', wait(page, "document.querySelectorAll('#list .row').length==3 && document.querySelector('#list').textContent.includes('Video đã thích')"))
    page.screenshot(path='/tmp/ny_2_mine.png')
    page.click("#list .row[data-i='1']")
    check('T12 mở playlist 120 tập (bỏ video đã xóa)', wait(page, "tab=='eps' && E.items.length==120 && E.src=='api' && document.querySelectorAll('#list .row').length==120"))
    check('T12 chỉ xem tập, chưa phát', not any(c[0] == 'loadPlaylist' for c in calls(page)))
    page.click("#list .row[data-i='4']")
    check('T12 bấm tập 5 -> nạp 100 tập từ tập 5', wait(page, "__calls.some(c => c[0]=='loadPlaylist' && c[1]=='ids' && c[2]==100 && c[3]=='V0000000004')"))
    check('T12 đang nghe tập 5', wait(page, "cur.id=='V0000000004'"))
    # T13 window end -> load next window
    page.evaluate("PQ.offset = 4; __player.idx = 99; __player._load('V0000000103', 0, false)")
    wait(page, "cur.id=='V0000000103'")
    page.evaluate("__player.__setTime(599.8)")
    check('T13 hết 100 tập đã nạp -> tự nạp tiếp', wait(page, "__calls.some(c => c[0]=='loadPlaylist' && c[1]=='ids' && c[3]=='V0000000104')", 4000))
    # T14 embed error -> skip
    page.evaluate("__player.broken['V0000000006'] = 150")
    page.click("#list .row[data-i='6']")
    check('T14 video bị chặn nhúng -> thông báo + sang tập sau', wait(page, "cur.id=='V0000000006' || __calls.some(c=>c[0]=='loadPlaylist' && c[3]=='V0000000006')") and wait(page, "document.querySelector('#toast').textContent.includes('không cho phát')", 3000))
    check('T14 tự sang tập 7', wait(page, "__calls.some(c => c[0]=='loadPlaylist' && c[3]=='V0000000007') && cur.id=='V0000000007'", 4000))

    # T15 search with login
    submit(page, 'truyen ma')
    check('T15 kết quả tìm kiếm (giải mã ký tự)', wait(page, "tab=='search' && document.querySelector('#list').textContent.includes('Truyện ma & hay')"))
    sq = [a for a in api_log if a[0] == 'search']
    check('T15 tìm cả video và playlist', sq and sq[-1][1].get('type') == 'video,playlist')
    page.screenshot(path='/tmp/ny_3_search.png')
    page.click("#list .row[data-i='1']")
    check('T15 bấm playlist -> xem tập', wait(page, "tab=='eps' && E.list=='PLmine2bbbbbb' && E.items.length==3"))
    page.click("#tabs [data-t='search']"); page.click("#list .row[data-i='0']")
    check('T15 bấm video -> phát', wait(page, "cur.id=='SSSSSSSSSSS'"))

    # T16 token expired on web -> asks to log in again, no crash
    page.evaluate("S.tok.exp = 0; mine = null")
    page.click("#tabs [data-t='mine']")
    check('T16 token hết hạn -> hiện nút đăng nhập lại', wait(page, "document.querySelector('#list').textContent.includes('Đăng nhập Google để xem')") and 'Đăng nhập' in page.inner_text('#acct'))

    # T17 history delete
    page.click("#tabs [data-t='recent']")
    n0 = page.evaluate('S.hist.length')
    page.click("#list .row[data-i='0'] .x")
    check('T17 xóa 1 mục Gần đây', page.evaluate('S.hist.length') == n0 - 1)
    page.screenshot(path='/tmp/ny_4_recent.png')
    page.click('#slp'); page.screenshot(path='/tmp/ny_5_sleep.png'); page.click('#ov', position={'x': 10, 'y': 10})
    page.click('#gear'); page.screenshot(path='/tmp/ny_6_settings.png'); page.click('#ov', position={'x': 10, 'y': 10})
    check('T18 không có lỗi JavaScript (web)', not errors, errors)
    ctx.close()

    # ---------------- app mode (iPhone bridge) ----------------
    ctx = br.new_context(viewport={'width': 390, 'height': 844})
    setup(ctx)
    ctx.add_init_script("window.__native=[];window.webkit={messageHandlers:{nghe:{postMessage:m=>window.__native.push(JSON.parse(JSON.stringify(m)))}}};")
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(ORIGIN + '/?app=1')
    wait(page, 'ready')
    submit(page, 'https://www.youtube.com/watch?v=BBBBBBBBBBB&list=PLtest123456')
    check('A1 báo trạng thái cho app (đang phát, tiêu đề)', wait(page, "__native.some(m => m.cmd=='state' && m.playing && m.id=='BBBBBBBBBBB' && m.title.includes('BBB') && m.hasNext)"))
    page.click('#acct')
    check('A2 app chưa có iOS Client ID -> mở Cài đặt', wait(page, "document.querySelector('#ci')"))
    page.fill('#ci', '456-ios.apps.googleusercontent.com'); page.click('#sv'); page.click('#acct')
    check('A2 bấm Đăng nhập -> nhờ app đăng nhập', wait(page, "__native.some(m => m.cmd=='login' && m.clientId=='456-ios.apps.googleusercontent.com')"))
    page.evaluate("NgheNative.onToken('tokAPP', 3600)")
    check('A3 app trả token -> đăng nhập xong', wait(page, "S.set.appLogged && document.querySelector('#acct').textContent.includes('Hoàng')"))
    page.evaluate("S.tok.exp = 0; mine = null")
    page.click("#tabs [data-t='mine']")
    check('A4 token hết hạn -> xin app cấp lại', wait(page, "__native.some(m => m.cmd=='token')"))
    page.evaluate("NgheNative.onToken('tokAPP2', 3600)")
    check('A4 dùng token mới', wait(page, "document.querySelectorAll('#list .row').length==3") and any(a[2] == 'Bearer tokAPP2' for a in api_log))
    page.evaluate("__player.state = 1; lastChange = 0")
    page.evaluate("NgheApp.remote('next')")
    check('A5 nút Tập sau ở màn hình khóa', wait(page, "cur.id=='CCCCCCCCCCC'"))
    page.evaluate("NgheApp.remote('next')")
    time.sleep(0.3)
    check('A5 bấm 2 lần liền không nhảy 2 tập', page.evaluate("cur.id") == 'CCCCCCCCCCC')
    page.evaluate("NgheApp.remote('pause')")
    check('A6 Dừng từ màn hình khóa', wait(page, "__player.state==2 && !wantPlay"))
    page.evaluate("NgheApp.bg(1)"); time.sleep(1.5)
    check('A6 đã dừng thì vào nền không tự phát lại', page.evaluate('__player.state') == 2)
    page.evaluate("NgheApp.bg(0); NgheApp.remote('play')")
    wait(page, '__player.state==1')
    page.evaluate("NgheApp.bg(1); setTimeout(() => __player.__systemPause(), 100)")
    check('A7 iPhone tự dừng khi tắt màn hình -> phát lại', wait(page, "__calls.filter(c=>c[0]=='playVideo').length>0 && __player.state==1 && wantPlay", 4000))
    page.evaluate("NgheApp.remote('seek', 123)")
    check('A8 kéo thanh thời gian ở màn hình khóa', wait(page, "Math.abs(__player.getCurrentTime()-123) < 3"))
    page.click('#gear'); page.click('#lo')
    check('A9 đăng xuất báo cho app', wait(page, "__native.some(m => m.cmd=='logout') && !S.set.appLogged"))
    check('A10 không có lỗi JavaScript (app)', not errors, errors)
    br.close()

srv.shutdown()
bad = [n for n, ok in results if not ok]
print(f'\n{len(results) - len(bad)}/{len(results)} PASS')
sys.exit(1 if bad else 0)
