import Foundation
import UIKit
import AuthenticationServices
import CryptoKit
import Security

/// Đăng nhập Google bằng cửa sổ đăng nhập của iPhone (Google chặn đăng nhập ngay trong WKWebView).
/// Dùng mã "iOS Client ID" + PKCE, giữ refresh token để không phải đăng nhập lại.
final class GoogleAuth: NSObject, ASWebAuthenticationPresentationContextProviding {
    struct Token {
        let access: String
        let expiresIn: Int
    }

    enum AuthError: LocalizedError {
        case notLoggedIn, revoked, message(String)
        var errorDescription: String? {
            switch self {
            case .notLoggedIn: return "Chưa đăng nhập"
            case .revoked: return "Phiên đăng nhập đã hết, hãy đăng nhập lại"
            case .message(let m): return m
            }
        }
    }

    private static let scope = "https://www.googleapis.com/auth/youtube.readonly"
    private static let clientKey = "ny_client_id"
    private var session: ASWebAuthenticationSession?
    private weak var anchor: UIWindow?

    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
        return anchor ?? ASPresentationAnchor()
    }

    static func isCancel(_ error: Error) -> Bool {
        let e = error as NSError
        return e.domain == ASWebAuthenticationSessionErrorDomain
            && e.code == ASWebAuthenticationSessionError.canceledLogin.rawValue
    }

    func login(clientId: String, anchor: UIWindow?, done: @escaping (Result<Token, Error>) -> Void) {
        self.anchor = anchor
        let prefix = clientId.replacingOccurrences(of: ".apps.googleusercontent.com", with: "")
        let scheme = "com.googleusercontent.apps." + prefix
        let redirect = scheme + ":/oauth2redirect"
        let verifier = Self.randomString(64)
        let challenge = Self.base64url(Data(SHA256.hash(data: Data(verifier.utf8))))
        let state = Self.randomString(20)

        var c = URLComponents(string: "https://accounts.google.com/o/oauth2/v2/auth")!
        c.queryItems = [
            URLQueryItem(name: "client_id", value: clientId),
            URLQueryItem(name: "redirect_uri", value: redirect),
            URLQueryItem(name: "response_type", value: "code"),
            URLQueryItem(name: "scope", value: Self.scope),
            URLQueryItem(name: "code_challenge", value: challenge),
            URLQueryItem(name: "code_challenge_method", value: "S256"),
            URLQueryItem(name: "state", value: state),
            URLQueryItem(name: "prompt", value: "select_account")
        ]
        guard let url = c.url else { return done(.failure(AuthError.message("Client ID không hợp lệ"))) }

        let s = ASWebAuthenticationSession(url: url, callbackURLScheme: scheme) { [weak self] callback, error in
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.session = nil
                if let error = error { return done(.failure(error)) }
                let items = callback.flatMap { URLComponents(url: $0, resolvingAgainstBaseURL: false)?.queryItems } ?? []
                func value(_ n: String) -> String? { return items.first(where: { $0.name == n })?.value }
                if let e = value("error") { return done(.failure(AuthError.message(e))) }
                guard value("state") == state, let code = value("code") else {
                    return done(.failure(AuthError.message("Google trả về phản hồi không hợp lệ")))
                }
                self.tokenRequest([
                    "grant_type": "authorization_code",
                    "code": code,
                    "client_id": clientId,
                    "redirect_uri": redirect,
                    "code_verifier": verifier
                ], clientId: clientId, done: done)
            }
        }
        s.presentationContextProvider = self
        s.prefersEphemeralWebBrowserSession = false
        session = s
        if !s.start() {
            session = nil
            done(.failure(AuthError.message("Không mở được cửa sổ đăng nhập")))
        }
    }

    /// Xin access token mới bằng refresh token đã lưu.
    func refresh(clientId: String?, done: @escaping (Result<Token, Error>) -> Void) {
        guard let rt = TokenStore.load() else { return done(.failure(AuthError.notLoggedIn)) }
        let saved = UserDefaults.standard.string(forKey: Self.clientKey) ?? ""
        let cid = saved.isEmpty ? (clientId ?? "") : saved
        tokenRequest(["grant_type": "refresh_token", "refresh_token": rt, "client_id": cid], clientId: cid, done: done)
    }

    func logout() {
        TokenStore.delete()
        UserDefaults.standard.removeObject(forKey: Self.clientKey)
    }

    private func tokenRequest(_ params: [String: String], clientId: String,
                              done: @escaping (Result<Token, Error>) -> Void) {
        var r = URLRequest(url: URL(string: "https://oauth2.googleapis.com/token")!)
        r.httpMethod = "POST"
        r.timeoutInterval = 20
        r.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        r.httpBody = params.map { "\($0.key)=\(Self.form($0.value))" }.joined(separator: "&").data(using: .utf8)
        URLSession.shared.dataTask(with: r) { data, _, error in
            DispatchQueue.main.async {
                if let error = error { return done(.failure(error)) }
                let j = (try? JSONSerialization.jsonObject(with: data ?? Data())) as? [String: Any] ?? [:]
                guard let access = j["access_token"] as? String else {
                    let code = j["error"] as? String ?? ""
                    if code == "invalid_grant" || code == "unauthorized_client" {
                        TokenStore.delete()
                        return done(.failure(AuthError.revoked))
                    }
                    let msg = j["error_description"] as? String ?? (code.isEmpty ? "Lỗi máy chủ Google" : code)
                    return done(.failure(AuthError.message(msg)))
                }
                if let rt = j["refresh_token"] as? String {
                    TokenStore.save(rt)
                    UserDefaults.standard.set(clientId, forKey: Self.clientKey)
                }
                let exp = (j["expires_in"] as? NSNumber)?.intValue ?? 3600
                done(.success(Token(access: access, expiresIn: exp)))
            }
        }.resume()
    }

    private static func randomString(_ n: Int) -> String {
        let chars = Array("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
        return String((0..<n).map { _ in chars.randomElement()! })
    }

    private static func base64url(_ d: Data) -> String {
        return d.base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }

    private static func form(_ s: String) -> String {
        var ok = CharacterSet.alphanumerics
        ok.insert(charactersIn: "-._~")
        return s.addingPercentEncoding(withAllowedCharacters: ok) ?? s
    }
}

/// Lưu refresh token trong Keychain; nếu bản ký tay không cho dùng Keychain thì lưu tạm UserDefaults.
enum TokenStore {
    private static let fallbackKey = "ny_refresh_token"
    private static var query: [String: Any] {
        return [kSecClass as String: kSecClassGenericPassword,
                kSecAttrService as String: "NgheYouTube",
                kSecAttrAccount as String: "google_refresh"]
    }

    static func save(_ value: String) {
        delete()
        var q = query
        q[kSecValueData as String] = Data(value.utf8)
        q[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
        if SecItemAdd(q as CFDictionary, nil) != errSecSuccess {
            UserDefaults.standard.set(value, forKey: fallbackKey)
        }
    }

    static func load() -> String? {
        var q = query
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: CFTypeRef?
        if SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data,
           let s = String(data: d, encoding: .utf8) {
            return s
        }
        return UserDefaults.standard.string(forKey: fallbackKey)
    }

    static func delete() {
        SecItemDelete(query as CFDictionary)
        UserDefaults.standard.removeObject(forKey: fallbackKey)
    }
}
