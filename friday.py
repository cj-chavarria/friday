import sys

from jeepney import DBusAddress, MatchRule, message_bus, new_method_call
from jeepney.io.blocking import open_dbus_connection
from jeepney.low_level import HeaderFields, Message
from PySide6.QtCore import QSocketNotifier, QUrl
from PySide6.QtWebEngineCore import (
    QWebEngineNotification,
    QWebEnginePage,
    QWebEnginePermission,
    QWebEngineProfile,
    qWebEngineChromiumVersion,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

APP_NAME = "friday"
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
        self._subscribe_signal()

    @property
    def socket(self) -> int:
        return self.conn.sock.fileno()

    def call_notify(
        self, title: str, msg: str, icon: str = "", timeout: int = -1
    ) -> int:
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
        reply = self.conn.send_and_get_reply(msg)
        id: int = reply.body[0]
        return id

    def receive_messages(self) -> list[Message]:
        messages = []
        while True:
            try:
                msg = self.conn.receive(timeout=0)
                print(msg, "\n")
                messages.append(msg)
            except TimeoutError:
                break
        return messages

    def _subscribe_signal(self):
        members = ("ActionInvoked", "NotificationClosed")
        for member in members:
            mr = MatchRule(
                interface="org.freedesktop.Notifications",
                path="/org/freedesktop/Notifications",
                member=member,
                type="signal",
                sender="org.freedesktop.Notifications",
            )
            msg = message_bus.AddMatch(mr)
            reply = self.conn.send_and_get_reply(msg)
            print("subscribe: ", reply)


class Notifications:
    def __init__(self, parent: QWebEnginePage):
        self.dbus = DBus()
        self.sock_notifier = QSocketNotifier(
            self.dbus.socket, QSocketNotifier.Type.Read, parent=parent
        )
        self.web_profile = parent.profile()
        self.actives: dict[int, QWebEngineNotification] = {}

        self.web_profile.setNotificationPresenter(self.send_notification)
        self.sock_notifier.activated.connect(self.recv)

    def send_notification(self, n: QWebEngineNotification) -> None:
        id = self.dbus.call_notify(title=n.title(), msg=n.message())
        self.actives[id] = n
        n.show()

    def recv(self) -> None:
        msgs = self.dbus.receive_messages()
        for msg in msgs:
            # print(msg)
            self.__process_message(msg)

    def __process_message(self, msg: Message) -> None:
        member = msg.header.fields.get(HeaderFields.member, "")
        body = msg.body
        # if member == "ActionInvoked":
        #     self.actives[body[0]].click()
        # elif member == "NotificationClosed":
        #     self.actives[body[0]].close()
        #     del self.actives[body[0]]


class WhatsAppPage(QWebEnginePage):
    def __init__(self, profile: QWebEngineProfile, parent=None):
        super().__init__(profile, parent)
        self.initial_setup()
        self.permissionRequested.connect(self.accept_permission)
        self.notifications = Notifications(self)

    def initial_setup(self) -> None:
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
        self.setFixedSize(600, 400)
        # self.setWindowFlags(Qt.WindowType.FramelessWindowHint)

        view = QWebEngineView()
        profile = QWebEngineProfile("friday_profile")
        page = WhatsAppPage(profile, view)

        view.setPage(page)
        self.setCentralWidget(view)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    window = Window()
    window.show()

    app.exec()
