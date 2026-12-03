# Snap Store Listing Details: clipvault-teckscaler

This document provides ready-to-use copy and metadata for the Canonical Snap Store (Snapcraft) listing submission.

## Listing Metadata

*   **Snap Name:** `clipvault-teckscaler` (or `clipvault`)
*   **Application Title:** `ClipVault`
*   **Primary Category:** `Utilities`
*   **Secondary Category:** `Productivity`
*   **License:** `MIT`
*   **Website:** `https://teckscaler.com/`
*   **Video URL:** `https://teckscaler.com/`
*   **Issue Tracker:** `https://github.com/rajatpateldm-web/ubuntu-clipboard-manager/issues`

## Summary (Max 79 characters)

```text
Privacy-first Linux clipboard manager with Wayland and password filtering
```
*(72 characters: strictly within the 78-character Snap Store boundary)*

## Detailed Description (Markdown for Store Listing)

```markdown
ClipVault is a lightweight, privacy-focused clipboard manager for Linux desktop environments, built specifically for modern Wayland compositors (GNOME, Ubuntu) and X11 sessions.

### Key Capabilities

* **Smart Duplicate Detection:** Re-copying existing clips refreshes their timestamp instead of creating duplicate entries, preserving pinned status and history order.
* **Quick Copy Shortcuts:** Press Ctrl+1 through Ctrl+9 or Enter to copy visible clips and dismiss the window instantly, guided by visible card badges.
* **Bulk History Cleanup:** Selectively prune unpinned clipboard history older than 24 hours, 7 days, 30 days, or all unpinned entries, with safety confirmation and permanent pinned protection.
* **Privacy and Password Protection:** Automatically detects and filters sensitive clipboard metadata from password managers such as KeePassXC, 1Password, Bitwarden, and KWallet. Secrets are dropped immediately without touching memory or disk history.
* **10 Themeable Palettes:** Switch between developer-tailored color schemes (Classic, Cyan, One Dark, Dracula, Nord, Tokyo Night, Monokai, Gruvbox, Solarized, Catppuccin), each with Dark and Light variants.
* **Font Customization:** Select font families, adjust sizes from 10px to 22px, and preview changes live with automatic card scaling.
* **Wayland and X11 Native Monitoring:** Background capture engine catches copies across active applications without UI stuttering or GNOME dock flickering.
* **Virtualized Performance:** Built on Qt's Model-View-Delegate architecture. Renders hundreds of clipboard history items with constant O(1) memory overhead and smooth scrolling.
* **Instant Substring Search:** Filter through code snippets, URLs, and multi-line notes in real time.
* **Card Pinning:** Pin important snippets, API keys, or templates so they stay permanently anchored at the top of your list.
* **Keyboard Ergonomics:** Complete keyboard flow. Use Down Arrow to jump from search into items, Ctrl+1 through Ctrl+9 or Enter to copy, Delete to remove, and Escape for instant window dismissal.
* **Strict Snap Confinement:** Runs within Ubuntu's secure AppArmor sandbox with restricted UNIX file permissions (0600) on local SQLite databases.

### Recommended Desktop Shortcut

To toggle ClipVault using a global keyboard shortcut (such as Super+V):
1. Open Ubuntu Settings > Keyboard > Keyboard Shortcuts > Custom Shortcuts.
2. Add a new shortcut named "Toggle ClipVault".
3. Set the command to: `clipvault-teckscaler.toggle` (or `clipvault.toggle`).
4. Assign your preferred key combination.
```

## Keywords / Tags

```text
clipboard, clipboard-manager, wayland, x11, privacy, keepassxc, bitwarden, 1password, productivity, utilities, ubuntu
```

## Permission Justifications (For Reviewers)

*   `wayland` / `x11`: Required to listen for system clipboard events and paste text across active Wayland and XWayland windows.
*   `desktop` / `desktop-legacy`: Required to display application windows, system tray integration, and desktop icons.
*   `network-bind`: Required exclusively for local UNIX domain socket binding (`QLocalServer`), enabling single-instance detection and shortcut toggle triggers. Does not access external networks.

