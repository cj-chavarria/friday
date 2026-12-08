import sys

from jeepney import DBusAddress, new_method_call
from jeepney.io.blocking import open_dbus_connection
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

CHROMIUM_VERSION = qWebEngineChromiumVersion()
USER_AGENT = f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{CHROMIUM_VERSION} Safari/537.36"
URL = QUrl("https://www.bennish.net/web-notifications.html")
# URL = QUrl("https://web.whatsapp.com/")


class Notifications:
    def __init__(self, parent: QWebEnginePage):
        self.notifications = DBusAddress(
            "/org/freedesktop/Notifications",
            bus_name="org.freedesktop.Notifications",
            interface="org.freedesktop.Notifications",
        )
        self.connection = open_dbus_connection()
        self.socket_notifier = QSocketNotifier(
            self.connection.sock.fileno(),
            QSocketNotifier.Type.Read,
            parent=parent,
        )
        self.actives: dict[int, QWebEngineNotification] = {}

        self.socket_notifier.activated.connect(self.process_actions)
        parent.profile().setNotificationPresenter(self.send)

    def send(self, n: QWebEngineNotification):
        msg = new_method_call(
            self.notifications,
            "Notify",
            "susssasa{sv}i",
            (
                "friday",  # App name
                0,  # Not replacing any previous notification
                "",  # Icon
                n.title(),  # Summary
                n.message(),
                ["default", "click-action"],
                {},  # Actions, hints
                -1,  # expire_timeout (-1 = default)
            ),
        )
        while True:
            try:
                reply = self.connection.send_and_get_reply(msg, timeout=0)
                print(reply)
            except TimeoutError:
                break

        id = reply.body[0]
        self.actives[id] = n
        n.show()
        print(id, "show")

    def process_actions(self):
        actions = self.receive_actions()
        print(actions)
        for action in actions:
            id, action_key = action
            match action_key:
                case "default":
                    print(id, action, "clicked")
                    self.actives[id].click()
                case 2:
                    print(id, action, "dismiss")
                    self.actives[id].close()
                    del self.actives[id]

    def receive_actions(self):
        print("receive action triggered")
        actions = []
        while True:
            try:
                msg = self.connection.receive(timeout=0)
                actions.append(msg.body)
            except TimeoutError:
                break

        return actions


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
