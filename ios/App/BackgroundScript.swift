import Foundation

/// Chạy trong trang và trong khung YouTube (mọi frame), trước mọi mã của trang:
/// 1. Luôn báo "trang đang hiện" để trình phát YouTube không tự dừng khi tắt màn hình.
/// 2. Nếu iPhone dừng video ngay lúc app vào nền (trong ~3 giây), tự bấm phát lại.
///    Bấm dừng sau đó (ví dụ ở màn hình khóa) thì giữ nguyên, không phát lại.
enum BackgroundScript {
    static let source = #"""
(function () {
  if (window.__ngheBG) return;
  window.__ngheBG = 1;
  var hd = Object.getOwnPropertyDescriptor(Document.prototype, 'hidden');
  function realHidden() {
    try { return hd && hd.get ? !!hd.get.call(document) : false; } catch (e) { return false; }
  }
  var hiddenAt = 0, lastPause = null;
  function revive(v) {
    [250, 800, 1600, 3000].forEach(function (ms) {
      setTimeout(function () {
        if (v.paused && !v.ended && v.readyState > 0) {
          var p = v.play();
          if (p && p.catch) p.catch(function () {});
        }
      }, ms);
    });
  }
  function onVis(e) {
    if (realHidden()) {
      hiddenAt = Date.now();
      if (lastPause && hiddenAt - lastPause.at < 1500) revive(lastPause.v);
    } else {
      hiddenAt = 0;
    }
    e.stopImmediatePropagation();
  }
  window.addEventListener('visibilitychange', onVis, true);
  window.addEventListener('webkitvisibilitychange', onVis, true);
  try {
    Object.defineProperty(document, 'hidden', { get: function () { return false; }, configurable: true });
    Object.defineProperty(document, 'visibilityState', { get: function () { return 'visible'; }, configurable: true });
    Object.defineProperty(document, 'webkitHidden', { get: function () { return false; }, configurable: true });
    Object.defineProperty(document, 'webkitVisibilityState', { get: function () { return 'visible'; }, configurable: true });
  } catch (e) {}
  document.addEventListener('pause', function (e) {
    var v = e.target;
    if (!v || !(v instanceof HTMLMediaElement) || v.ended) return;
    lastPause = { v: v, at: Date.now() };
    if (hiddenAt && Date.now() - hiddenAt < 3000) revive(v);
  }, true);
})();
"""#
}
