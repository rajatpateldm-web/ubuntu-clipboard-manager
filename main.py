"""
main.py
Entry point for ClipVault, the Ubuntu clipboard manager.

Run from the project root (with the venv active):
    python main.py
"""

import logging
import os
import sys

from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from ui.main_window import MainWindow
from ui.styles import (
    DEFAULT_COLOR_SCHEME,
    DEFAULT_FONT_FAMILY,
    DEFAULT_FONT_SIZE,
    DEFAULT_FONT_STYLE,
    build_stylesheet,
    clamp_font_size,
    normalize_color_scheme,
    normalize_font_style,
    sanitize_font_family,
)

SERVER_NAME = "ClipVaultLocalServer"
_MAX_IPC_BYTES = 64
DEFAULT_DESKTOP_FILE_NAME = "com.teckscaler.ClipVault"


def parse_ipc_command(raw_data: bytes) -> str:
    """Decode and bound an incoming IPC command payload."""
    return raw_data[:_MAX_IPC_BYTES].decode("utf-8", errors="ignore").strip()


def resolve_desktop_file_name() -> str:
    """Return the desktop entry ID expected by Wayland/X11 compositors."""
    snap_name = os.environ.get("SNAP_NAME", "").strip()
    snap_instance = os.environ.get("SNAP_INSTANCE_NAME", "").strip() or snap_name
    if snap_instance:
        target_app = snap_name or snap_instance
        return f"{snap_instance}_{target_app}"
    return DEFAULT_DESKTOP_FILE_NAME


def resolve_app_icon() -> QIcon:
    """Load the ClipVault application icon from packaged or repo assets."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates: list[str] = []

    snap_dir = os.environ.get("SNAP", "").strip()
    if snap_dir:
        candidates.extend([
            os.path.join(snap_dir, "meta", "gui", "icon.png"),
            os.path.join(snap_dir, "meta", "gui", "icon.svg"),
        ])

    candidates.extend([
        os.path.join(base_dir, "data", "icons", "com.teckscaler.ClipVault.png"),
        os.path.join(base_dir, "data", "icons", "com.teckscaler.ClipVault.svg"),
        "/app/share/icons/hicolor/512x512/apps/com.teckscaler.ClipVault.png",
        "/app/share/icons/hicolor/scalable/apps/com.teckscaler.ClipVault.svg",
    ])

    for path in candidates:
        if os.path.isfile(path):
            icon = QIcon(path)
            if not icon.isNull():
                return icon

    return QIcon.fromTheme(DEFAULT_DESKTOP_FILE_NAME)


def configure_icon_theme() -> None:
    """Ensure Wayland window decoration icons resolve inside strict Snap confinement."""
    snap_dir = os.environ.get("SNAP")
    if snap_dir:
        snap_icons = os.path.join(snap_dir, "usr", "share", "icons")
        if os.path.isdir(snap_icons):
            paths = QIcon.themeSearchPaths()
            if snap_icons not in paths:
                QIcon.setThemeSearchPaths([snap_icons, *paths])
    if not QIcon.themeName():
        QIcon.setThemeName("Adwaita")
    QIcon.setFallbackThemeName("Adwaita")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Check if ClipVault is already running by attempting a local socket connection
    socket = QLocalSocket()
    socket.connectToServer(SERVER_NAME)

    # If connection succeeds, another instance is already running
    if socket.waitForConnected(200):
        # Notify the running instance to toggle/focus the window and exit
        socket.write(b"toggle\n")
        socket.flush()
        socket.disconnectFromServer()
        sys.exit(0)

    # Otherwise, this is the primary instance. Create the Qt application.
    app = QApplication(sys.argv)
    app.setApplicationName("ClipVault")
    app.setDesktopFileName(resolve_desktop_file_name())
    configure_icon_theme()
    app_icon = resolve_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    # Load saved theme, color scheme, and font preferences from QSettings
    settings = QSettings("ClipVault", "App")
    saved_theme = settings.value("theme", "dark")
    saved_color_scheme = normalize_color_scheme(settings.value("color_scheme", DEFAULT_COLOR_SCHEME))
    saved_font_family = sanitize_font_family(settings.value("font_family", DEFAULT_FONT_FAMILY))
    saved_font_size = clamp_font_size(settings.value("font_size", DEFAULT_FONT_SIZE))
    saved_font_style = normalize_font_style(settings.value("font_style", DEFAULT_FONT_STYLE))
    app.setStyleSheet(
        build_stylesheet(
            saved_theme,
            font_family=saved_font_family,
            font_size=saved_font_size,
            font_style=saved_font_style,
            color_scheme=saved_color_scheme,
        )
    )

    # Create the main window
    window = MainWindow()

    # Create the local server for IPC restricted to the current user
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    server.removeServer(SERVER_NAME)  # Clean up any stale sockets from crashes

    if server.listen(SERVER_NAME):
        def handle_new_connection():
            client_socket = server.nextPendingConnection()
            if client_socket is None:
                return
            if client_socket.waitForReadyRead(200):
                raw_data = client_socket.read(_MAX_IPC_BYTES)
                if parse_ipc_command(raw_data) == "toggle":
                    window.toggle_window()
            client_socket.disconnectFromServer()
            client_socket.close()
            client_socket.deleteLater()

        server.newConnection.connect(handle_new_connection)

    # Show the window on startup
    window.show()

    # Enter the Qt event loop
    exit_code = app.exec()

    # Clean up the server on close
    server.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
