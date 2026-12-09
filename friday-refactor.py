import sys

from jeepney import DBusAddress, MatchRule, message_bus, new_method_call
from jeepney.io.blocking import DBusConnection, open_dbus_connection
from jeepney.low_level import HeaderFields
from PySide6.QtCore import QSocketNotifier, Qt, QUrl
from PySide6.QtWebEngineCore import (
    QWebEngineNotification,
    QWebEnginePage,
    QWebEnginePermission,
    QWebEngineProfile,
    qWebEngineChromiumVersion,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

APP_NAME = "Friday"
CHROMIUM_VERSION = qWebEngineChromiumVersion()
USER_AGENT = f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{CHROMIUM_VERSION} Safari/537.36"
URL = QUrl("https://www.bennish.net/web-notifications.html")
# URL = QUrl("https://web.whatsapp.com/")


class DBus:
    def __init__(self):
        self.notifications = DBusAddress(
            "/org/freedesktop/Notifications",
            bus_name="org.freedesktop.Notifications",
            interface="org.freedesktop.Notifications",
        )
        self.conn = open_dbus_connection()

    @property
    def socket(self) -> int:
        return self.conn.sock.fileno()

    def call_notify(
        self, title: str, msg: str, icon: str = "", timeout: int = -1
    ) -> None:
        msg = new_method_call(
            self.notifications,
            "Notify",
            "susssasa{sv}i",
            (
                APP_NAME,
                0,
                icon,
                title,
                msg,
                ["default", "click-action"],
                {},
                timeout,
            ),
        )
        self.conn.send_message(msg)

    def receive_actions(self) -> list[tuple[str | int, str | int | None]]:
        actions = []
        while True:
            try:
                msg = self.conn.receive(timeout=0)
                actions.append(msg.body)
            except TimeoutError:
                break
        return actions


class Notifications:
    def __init__(self, parent: QWebEnginePage):
        self.dbus = DBus()
        self.sock_notifier = QSocketNotifier(
            self.dbus.socket, QSocketNotifier.Type.Read, parent=parent
        )
        self.actives: dict[int, QWebEngineNotification] = {}
