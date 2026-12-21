# Nghe YouTube trên điện thoại

Dán link video hoặc playlist YouTube để nghe/xem, có danh sách tập, tự nhớ chỗ đang nghe,
đổi tốc độ, hẹn giờ tắt, đăng nhập Google để xem **Playlist của tôi** và **tìm kiếm**.

- **Trang web:** https://huang9933.github.io/NgheYouTube/ (mở bằng Safari/Chrome, có thể "Thêm vào MH chính").
- **App iPhone:** tắt màn hình vẫn nghe tiếp như Cốc Cốc, điều khiển ở màn hình khóa.
  Tải file IPA ở mục [Releases → App iPhone mới nhất](https://github.com/Huang9933/NgheYouTube/releases/tag/ipa-moi-nhat),
  rồi ký bằng công cụ bạn vẫn dùng (ESign, Sideloadly…). App mở chính trang web trên, nên sửa trang web là app tự có bản mới.

## Đăng nhập Google (làm 1 lần)

Google Cloud → APIs & Services → Credentials → Create credentials → OAuth client ID:

| Loại | Điền | Dùng cho |
|---|---|---|
| Web application | Authorized JavaScript origins: `https://huang9933.github.io` · Authorized redirect URIs: `https://huang9933.github.io/NgheYouTube/` | Safari / Chrome |
| iOS | Bundle ID: `com.huang9933.ngheyoutube` | App iPhone |

Dán 2 mã Client ID vào `config.js` (hoặc vào ⚙ Cài đặt ngay trong trang). Bật **YouTube Data API v3**
và để màn hình đồng ý OAuth ở chế độ **In production** (nếu để Testing, 7 ngày phải đăng nhập lại).

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `index.html`, `config.js`, `manifest.webmanifest`, `*.png` | Trang web (một file, không cần dựng) |
| `ios/` | App iPhone: WKWebView + phát nền + màn hình khóa + đăng nhập Google (PKCE) |
| `.github/workflows/build-ipa.yml` | Tự dựng IPA chưa ký khi sửa `ios/` |
| `tests/` | Kiểm thử trang web (trình phát YouTube giả lập) và đoạn mã phát nền |

Chạy kiểm thử: `python3 -I tests/test_web.py .` và `python3 -I tests/test_bgscript.py ios/App/BackgroundScript.swift`
(cần `pip install playwright` và Chrome).
