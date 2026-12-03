import sys
import typing
from collections import deque

from jeepney import DBusAddress, FileDescriptor, MatchRule, message_bus, new_method_call
from jeepney.io.blocking import open_dbus_connection
from PySide6.QtCore import QObject, QSocketNotifier, Qt, QUrl
from PySide6.QtWebEngineCore import (
    QWebEngineNotification,
    QWebEnginePage,
    QWebEnginePermission,
    QWebEngineProfile,
    qWebEngineChromiumVersion,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

CHROMIUM_VERSION = qWebEngineChromiumVersion()
USER_AGENT = f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{CHROMIUM_VERSION} Safari/537.36"
URL = QUrl("https://www.bennish.net/web-notifications.html")
# URL = QUrl("https://web.whatsapp.com/")


class Notifications:
    def __init__(self, parent: QObject):
        self.notifications = DBusAddress(
            "/org/freedesktop/Notifications",
            bus_name="org.freedesktop.Notifications",
            interface="org.freedesktop.Notifications",
        )

        self.connection = open_dbus_connection(bus="SESSION")
        self.mr = MatchRule(
            interface="org.freedesktop.Notifications",
            path="/org/freedesktop/Notifications",
            type="signal",
        )

        self.dq = deque(maxlen=5)
        self.filter = self.connection.filter(rule=self.mr, queue=self.dq)
        self._subs_to_signal()

        self.socket_notifier = QSocketNotifier(
            self.connection.sock.fileno(),
            QSocketNotifier.Type.Read,
            parent=parent,
        )

        self.socket_notifier.activated.connect(self.receive_action)

    def send(self, title: str, msg: str) -> None:
        msg = new_method_call(
            self.notifications,
            "Notify",
            "susssasa{sv}i",
            (
                "jeepney_test",  # App name
                0,  # Not replacing any previous notification
                "",  # Icon
                title,  # Summary
                msg,
                [],
                {},  # Actions, hints
                -1,  # expire_timeout (-1 = default)
            ),
        )

        # Send the message and wait for the reply
        reply = self.connection.send_and_get_reply(msg)
        print("Notification ID:", reply.body[0])

    def _subs_to_signal(self):
        msg = message_bus.AddMatch(self.mr)
        reply = self.connection.send_and_get_reply(msg)
        print(reply)

    def receive_action(self):
        while True:
            try:
                msg = self.connection.recv_until_filtered(self.dq, timeout=0)
            except TimeoutError:
                break

            return msg


class WhatsAppPage(QWebEnginePage):
    def __init__(self, profile, parent=None):
        super().__init__(profile, parent)
        self.initial_setup()
        self.permissionRequested.connect(self.accept_permission)
        self.profile().setNotificationPresenter(self.receive_notifications)
        self.notification = Notifications(self)

        # self.notification.socket_notifier.activated.connect(lambda x: print(x))

    def receive_notifications(self, n: QWebEngineNotification):
        self.notification.send(title=n.title(), msg=n.message())

    def initial_setup(self) -> None:
        # Initial config when loading the page (set url, useragent and enable notifications)
        self.profile().setHttpUserAgent(USER_AGENT)
        self.setUrl(URL)
        self.profile().queryPermission(
            URL, QWebEnginePermission.PermissionType.Notifications
        ).grant()

    def accept_permission(self, p: QWebEnginePermission) -> None:
        p.grant()
        print(f"Permission type {p.permissionType().name} accepted.")


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setFixedSize(800, 600)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)

        view = QWebEngineView()
        profile = QWebEngineProfile("friday_profile")
        page = WhatsAppPage(profile, view)

        view.setPage(page)
        self.setCentralWidget(view)


if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = Window()
    window.show()

    app.exec()
