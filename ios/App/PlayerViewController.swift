import UIKit
import WebKit
import AVFoundation
import MediaPlayer

/// Mở trang Nghe YouTube trên GitHub Pages trong WKWebView, cho phép phát khi tắt màn hình,
/// điều khiển ở màn hình khóa và đăng nhập Google bằng cửa sổ đăng nhập của iPhone.
final class PlayerViewController: UIViewController, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    static let home = URL(string: "https://huang9933.github.io/NgheYouTube/?app=1")!
    private static let bg = UIColor(red: 0.078, green: 0.067, blue: 0.090, alpha: 1)

    private var web: WKWebView!
    private let auth = GoogleAuth()
    private var nowInfo: [String: Any] = [:]
    private var artworkId = ""
    private var errorView: UIView?

    override var preferredStatusBarStyle: UIStatusBarStyle { return .lightContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Self.bg

        let content = WKUserContentController()
        content.add(WeakHandler(self), name: "nghe")
        content.addUserScript(WKUserScript(source: BackgroundScript.source,
                                           injectionTime: .atDocumentStart, forMainFrameOnly: false))
        let cfg = WKWebViewConfiguration()
        cfg.userContentController = content
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        cfg.allowsPictureInPictureMediaPlayback = true
        cfg.applicationNameForUserAgent = "Version/17.0 Mobile/15E148 Safari/604.1"
        cfg.websiteDataStore = .default()

        web = WKWebView(frame: .zero, configuration: cfg)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.isOpaque = false
        web.backgroundColor = Self.bg
        web.scrollView.backgroundColor = Self.bg
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(web)
        NSLayoutConstraint.activate([
            web.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            web.topAnchor.constraint(equalTo: view.topAnchor),
            web.bottomAnchor.constraint(equalTo: view.bottomAnchor)
        ])
        web.load(URLRequest(url: Self.home))

        setupRemoteCommands()
        let nc = NotificationCenter.default
        nc.addObserver(self, selector: #selector(didEnterBackground),
                       name: UIApplication.didEnterBackgroundNotification, object: nil)
        nc.addObserver(self, selector: #selector(willEnterForeground),
                       name: UIApplication.willEnterForegroundNotification, object: nil)
        nc.addObserver(self, selector: #selector(audioInterrupted(_:)),
                       name: AVAudioSession.interruptionNotification, object: nil)
    }

    // MARK: - Gọi vào trang

    private func js(_ code: String) {
        DispatchQueue.main.async { [weak self] in
            self?.web.evaluateJavaScript(code, completionHandler: nil)
        }
    }

    private static func jsString(_ s: String) -> String {
        if let d = try? JSONSerialization.data(withJSONObject: [s]), let a = String(data: d, encoding: .utf8) {
            return String(a.dropFirst().dropLast())
        }
        return "\"\""
    }

    private func remote(_ cmd: String, _ value: Double? = nil) -> MPRemoteCommandHandlerStatus {
        if let v = value {
            js("window.NgheApp && NgheApp.remote('\(cmd)', \(v))")
        } else {
            js("window.NgheApp && NgheApp.remote('\(cmd)')")
        }
        return .success
    }

    // MARK: - Tin nhắn từ trang

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame,
              let body = message.body as? [String: Any],
              let cmd = body["cmd"] as? String else { return }
        switch cmd {
        case "state":
            updateNowPlaying(body)
        case "login":
            guard let cid = body["clientId"] as? String, !cid.isEmpty else { return }
            auth.login(clientId: cid, anchor: view.window) { [weak self] result in
                switch result {
                case .success(let t):
                    self?.js("NgheNative.onToken(\(Self.jsString(t.access)), \(t.expiresIn))")
                case .failure(let e):
                    if !GoogleAuth.isCancel(e) {
                        self?.js("NgheNative.onLoginError(\(Self.jsString(e.localizedDescription)))")
                    }
                }
            }
        case "token":
            auth.refresh(clientId: body["clientId"] as? String) { [weak self] result in
                switch result {
                case .success(let t):
                    self?.js("NgheNative.onToken(\(Self.jsString(t.access)), \(t.expiresIn))")
                case .failure(let e):
                    // Lỗi mạng tạm thời thì giữ đăng nhập; token bị thu hồi thì báo đăng xuất.
                    let keep = !(e is GoogleAuth.AuthError)
                    self?.js("NgheNative.onToken(null, 0, \(keep))")
                }
            }
        case "logout":
            auth.logout()
        case "open":
            if let s = body["url"] as? String, let u = URL(string: s) { UIApplication.shared.open(u) }
        default:
            break
        }
    }

    // MARK: - Màn hình khóa / tai nghe

    private func setupRemoteCommands() {
        let c = MPRemoteCommandCenter.shared()
        c.playCommand.addTarget { [weak self] _ in self?.remote("play") ?? .commandFailed }
        c.pauseCommand.addTarget { [weak self] _ in self?.remote("pause") ?? .commandFailed }
        c.togglePlayPauseCommand.addTarget { [weak self] _ in self?.remote("toggle") ?? .commandFailed }
        c.nextTrackCommand.addTarget { [weak self] _ in self?.remote("next") ?? .commandFailed }
        c.previousTrackCommand.addTarget { [weak self] _ in self?.remote("prev") ?? .commandFailed }
        c.changePlaybackPositionCommand.addTarget { [weak self] event in
            guard let e = event as? MPChangePlaybackPositionCommandEvent else { return .commandFailed }
            return self?.remote("seek", e.positionTime) ?? .commandFailed
        }
        c.nextTrackCommand.isEnabled = false
        c.previousTrackCommand.isEnabled = false
    }

    private func updateNowPlaying(_ b: [String: Any]) {
        let id = b["id"] as? String ?? ""
        let playing = (b["playing"] as? NSNumber)?.boolValue ?? false
        let rate = (b["rate"] as? NSNumber)?.doubleValue ?? 1
        var info: [String: Any] = [
            MPMediaItemPropertyTitle: (b["title"] as? String).flatMap { $0.isEmpty ? nil : $0 } ?? "Nghe YouTube",
            MPMediaItemPropertyArtist: "Nghe YouTube",
            MPMediaItemPropertyPlaybackDuration: (b["dur"] as? NSNumber)?.doubleValue ?? 0,
            MPNowPlayingInfoPropertyElapsedPlaybackTime: (b["pos"] as? NSNumber)?.doubleValue ?? 0,
            MPNowPlayingInfoPropertyPlaybackRate: playing ? rate : 0.0,
            MPNowPlayingInfoPropertyDefaultPlaybackRate: rate
        ]
        if id == artworkId, let art = nowInfo[MPMediaItemPropertyArtwork] {
            info[MPMediaItemPropertyArtwork] = art
        }
        nowInfo = info
        MPNowPlayingInfoCenter.default().nowPlayingInfo = info

        let c = MPRemoteCommandCenter.shared()
        c.nextTrackCommand.isEnabled = (b["hasNext"] as? NSNumber)?.boolValue ?? false
        c.previousTrackCommand.isEnabled = (b["hasPrev"] as? NSNumber)?.boolValue ?? false

        if id != artworkId, let s = b["thumb"] as? String, let u = URL(string: s) {
            artworkId = id
            URLSession.shared.dataTask(with: u) { [weak self] data, _, _ in
                guard let data = data, let img = UIImage(data: data) else { return }
                DispatchQueue.main.async {
                    guard let self = self, self.artworkId == id else { return }
                    self.nowInfo[MPMediaItemPropertyArtwork] = MPMediaItemArtwork(boundsSize: img.size) { _ in img }
                    MPNowPlayingInfoCenter.default().nowPlayingInfo = self.nowInfo
                }
            }.resume()
        }
    }

    @objc private func didEnterBackground() {
        js("window.NgheApp && NgheApp.bg(1)")
    }

    @objc private func willEnterForeground() {
        try? AVAudioSession.sharedInstance().setActive(true)
        js("window.NgheApp && NgheApp.bg(0)")
        if errorView != nil { retry() }
    }

    @objc private func audioInterrupted(_ n: Notification) {
        guard let info = n.userInfo,
              let raw = info[AVAudioSessionInterruptionTypeKey] as? UInt,
              raw == AVAudioSession.InterruptionType.ended.rawValue else { return }
        try? AVAudioSession.sharedInstance().setActive(true)
        if let o = info[AVAudioSessionInterruptionOptionKey] as? UInt,
           AVAudioSession.InterruptionOptions(rawValue: o).contains(.shouldResume) {
            _ = remote("play")
        }
    }

    // MARK: - Điều hướng

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if let frame = action.targetFrame, !frame.isMainFrame {
            return decisionHandler(.allow)                   // khung trình phát YouTube
        }
        let scheme = url.scheme?.lowercased() ?? ""
        if action.targetFrame != nil && (url.host == Self.home.host || scheme == "about" || scheme == "blob") {
            return decisionHandler(.allow)
        }
        // Link ra ngoài (Xem trên YouTube, GitHub...) mở bằng app YouTube / Safari.
        if scheme == "http" || scheme == "https" || scheme == "youtube" {
            UIApplication.shared.open(url)
        }
        decisionHandler(.cancel)
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = action.request.url { UIApplication.shared.open(u) }
        return nil
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        errorView?.removeFromSuperview()
        errorView = nil
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        showError(error)
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        showError(error)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        webView.reload()
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: "OK", style: .default) { _ in completionHandler() })
        present(a, animated: true)
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: "Hủy", style: .cancel) { _ in completionHandler(false) })
        a.addAction(UIAlertAction(title: "Đồng ý", style: .destructive) { _ in completionHandler(true) })
        present(a, animated: true)
    }

    // MARK: - Mất mạng

    private func showError(_ error: Error) {
        let e = error as NSError
        if e.domain == NSURLErrorDomain && e.code == NSURLErrorCancelled { return }
        if e.domain == "WebKitErrorDomain" && e.code == 102 { return }   // link bị chuyển ra Safari / YouTube
        errorView?.removeFromSuperview()
        let box = UIView()
        box.backgroundColor = Self.bg
        box.translatesAutoresizingMaskIntoConstraints = false
        let label = UILabel()
        label.text = "Không tải được Nghe YouTube.\nKiểm tra mạng rồi bấm Thử lại."
        label.textColor = .white
        label.numberOfLines = 0
        label.textAlignment = .center
        let button = UIButton(type: .system)
        button.setTitle("Thử lại", for: .normal)
        button.titleLabel?.font = .boldSystemFont(ofSize: 17)
        button.setTitleColor(.white, for: .normal)
        button.backgroundColor = UIColor(red: 0.93, green: 0.32, blue: 0.30, alpha: 1)
        button.layer.cornerRadius = 20
        button.contentEdgeInsets = UIEdgeInsets(top: 10, left: 28, bottom: 10, right: 28)
        button.addTarget(self, action: #selector(retry), for: .touchUpInside)
        let stack = UIStackView(arrangedSubviews: [label, button])
        stack.axis = .vertical
        stack.spacing = 18
        stack.alignment = .center
        stack.translatesAutoresizingMaskIntoConstraints = false
        box.addSubview(stack)
        view.addSubview(box)
        NSLayoutConstraint.activate([
            box.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            box.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            box.topAnchor.constraint(equalTo: view.topAnchor),
            box.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            stack.centerXAnchor.constraint(equalTo: box.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: box.centerYAnchor),
            stack.leadingAnchor.constraint(greaterThanOrEqualTo: box.leadingAnchor, constant: 24)
        ])
        errorView = box
    }

    @objc private func retry() {
        errorView?.removeFromSuperview()
        errorView = nil
        web.load(URLRequest(url: Self.home))
    }
}

/// Tránh giữ vòng tham chiếu giữa WKUserContentController và màn hình.
final class WeakHandler: NSObject, WKScriptMessageHandler {
    weak var target: WKScriptMessageHandler?
    init(_ target: WKScriptMessageHandler) { self.target = target }
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) {
        target?.userContentController(c, didReceive: m)
    }
}
