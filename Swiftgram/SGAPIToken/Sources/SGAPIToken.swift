import Foundation
import SwiftSignalKit
import AccountContext
import SGConfig

public enum SGAPITokenError {
    case generic(String? = nil)
}

/// Private build: the Swiftgram bot token flow is disabled, so no webview is
/// opened to the service bot and no blocked status is changed.
public func getSGApiToken(context: AccountContext, botUsername: String = SG_CONFIG.botUsername) -> Signal<String, SGAPITokenError> {
    return .fail(.generic("Swiftgram API is disabled in this build"))
}

public func getSGSettingsURL(context: AccountContext, botUsername: String = SG_CONFIG.botUsername, url: String = SG_CONFIG.webappUrl, themeParams: [String: Any]? = nil) -> Signal<String, SGAPITokenError> {
    return .fail(.generic("Swiftgram API is disabled in this build"))
}
