
import sys

from ui import StormRadarApp
from qt_compat import Window
from PySide6.QtWidgets import QApplication


def main() -> None:
    application = QApplication(sys.argv)
    root = Window()
    StormRadarApp(root)
    root.show()
    sys.exit(application.exec())


if __name__ == "__main__":
    main()
