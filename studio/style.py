STYLE = """
QWidget { color: #f4f4f5; font-family: "Segoe UI"; font-size: 14px; }
QMainWindow, QDialog { background: #101214; }
QFrame#header { background: #15191d; border-bottom: 1px solid #303138; }
QFrame#surface, QFrame#sceneRail { background: #191d21; border: 0; border-radius: 9px; }
QFrame#inspector { background: #191d21; border: 0; border-radius: 8px; }
QFrame#inspector QLabel#section { font-size: 18px; font-weight: 600; }
QFrame#inspector QCheckBox { min-height: 28px; }
QFrame#inspector QPushButton#subtle { background: #26282e; }
QFrame#inspector QPushButton#subtle:hover { background: #35383f; }
QFrame#inspector QPushButton#subtle:disabled { background: #191d21; }
QWidget#pageContent, QScrollArea, QListView#sceneList { background: transparent; border: 0; }
QWidget#viewport { background: #08090a; border: 1px solid #2e3035; border-radius: 5px; }
QFrame#summaryStrip { border-top: 1px solid #333b42; background: transparent; }
QFrame#summaryStrip QLabel#detail { color: #d3d5da; }
QFrame#metadata QLabel#muted { font-weight: 600; }
QSplitter::handle { background: #101214; }
QSplitter::handle:hover { background: #76777e; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 2px; }
QScrollBar:horizontal { height: 8px; background: transparent; margin: 2px; }
QScrollBar::handle { background: #63656d; min-height: 28px; min-width: 28px; border-radius: 4px; }
QScrollBar::handle:hover { background: #a0a0a5; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QFrame#fileRow { border-bottom: 1px solid #333b42; }
QLabel#fileName { font-family: Consolas; color: #efeff1; font-size: 14px; }
QPushButton#info { padding: 0; background: transparent; border: 1px solid transparent; }
QPushButton#info:hover, QPushButton#info:focus { background: #333b42; border-color: #9bd7ff; }
QLabel#readout { font-family: Consolas; font-size: 17px; color: #9bd7ff; }
QPushButton#mode {
  text-align: left; padding: 8px 14px; min-height: 26px; font-size: 15px;
  background: #1d2329; border: 1px solid #49545f; border-radius: 6px;
}
QPushButton#mode:hover { background: #272f37; border-color: #8293a3; }
QPushButton#mode:checked {
  color: #d3efff; background: #20394c; border-color: #9bd7ff;
}
QPushButton#mode:checked:hover { background: #294861; }
QPushButton#mode:focus { border-color: #e7f2fa; }
QPushButton#mode:disabled { background: #202126; color: #8d8d94; border-color: #34353a; }
QSlider::groove:horizontal { height: 5px; background: #3d3f46; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #9bd7ff; border-radius: 2px; }
QSlider::handle:horizontal { background: #f4f4f5; width: 16px; margin: -6px 0; border-radius: 8px; }
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus { background: #9bd7ff; }
QLabel#timecode { font-family: Consolas; color: #9bd7ff; font-size: 23px; font-weight: 600; }
QFrame#surface QLabel#workTitle {
  font-size: 20px; font-weight: 600; padding-bottom: 8px; border-bottom: 1px solid #30383f;
}
QLabel#workTitle { font-size: 20px; font-weight: 600; }
QLabel#filename { font-size: 17px; font-weight: 600; }
QLabel#section { font-size: 16px; font-weight: 600; }
QLabel#fieldLabel { color: #e0e1e6; font-size: 15px; font-weight: 600; }
QLabel#sourceTitle { font-size: 23px; font-weight: 600; }
QFrame#drop QLabel#muted { font-size: 15px; }
QFrame#drop QPushButton#primary { font-size: 15px; min-height: 28px; padding: 10px 21px; }
QFrame#drop QPushButton#primary:focus { padding: 9px 20px; }
QLabel#emptyTitle { font-size: 22px; font-weight: 600; }
QLabel#ocrBadge { color: #9bd7ff; font-size: 14px; font-weight: 600; }
QLabel#muted, QLabel#detail, QLabel#status { color: #c1c3cb; }
QLabel#warning, QLabel#status[kind="warning"] { color: #ffbf66; }
QLabel#status[kind="error"] { color: #ff8083; }
QLabel#status[kind="success"] { color: #99e4bc; }
QPushButton { background: #262d34; border: 1px solid #50525b; border-radius: 6px;
  padding: 7px 14px; min-height: 23px; font-weight: 600; }
QPushButton:hover { background: #33343a; border-color: #67676b; }
QPushButton:pressed { background: #12171c; border-color: #73757e; }
QPushButton:disabled { color: #8d8d94; border-color: #34353a; background: #202126; }
QPushButton#primary { color: #10202c; background: #e7f2fa; border-color: #e7f2fa; font-weight: 650; }
QPushButton#primary:hover { background: #c6e8ff; border-color: #c6e8ff; }
QPushButton#primary:pressed { background: #76bce7; }
QPushButton#primary:disabled { color: #86868b; background: #22272c; border-color: #34353a; }
QPushButton#nav {
  text-align: center; min-height: 30px; font-size: 15px; background: transparent; border: 1px solid transparent;
  border-bottom: 3px solid transparent; border-radius: 0; padding: 7px 17px; color: #c8c9d0;
}
QPushButton#nav[compact="true"] { text-align: center; padding: 7px 1px; }
QPushButton#nav:hover { background: #22272c; color: white; }
QPushButton#nav:checked { color: #9bd7ff; background: transparent; border-bottom-color: #9bd7ff; }
QPushButton#nav:disabled { color: #85858d; background: transparent; border-color: transparent; }
QPushButton#subtle { padding: 5px 10px; min-height: 22px; background: transparent; border-color: #4a4b54; }
QPushButton#subtle:hover { background: #2d2e33; }
QPushButton#subtle:focus { border-color: #9bd7ff; }
QLineEdit, QComboBox, QAbstractSpinBox, QPlainTextEdit { background: #12171c; border: 1px solid #494b53;
  border-radius: 6px; padding: 7px 12px; min-height: 25px; selection-background-color: #265375; }
QLineEdit:hover, QComboBox:hover, QAbstractSpinBox:hover { border-color: #64646a; }
QLineEdit:read-only { color: #c1c3cb; background: #16171b; }
QComboBox { padding-right: 38px; font-size: 15px; }
QComboBox#languageMenu { font-size: 14px; background: #16171a; }
QComboBox::drop-down { subcontrol-origin: border; subcontrol-position: center right; width: 33px; border: 0; background: transparent; }
QComboBox::drop-down:hover { background: #292b31; border-radius: 5px; }
QComboBox::down-arrow { image: url("ASSET_ROOT/chevron-down.png"); width: 18px; height: 18px; }
QComboBox::down-arrow:on { image: url("ASSET_ROOT/chevron-up.png"); }
QComboBox QAbstractItemView, QListView#selectMenu {
  color: #f1f1f2; background: #202126; border: 1px solid #393b42;
  padding: 5px; selection-background-color: #223a4c; selection-color: #ffffff;
}
QAbstractSpinBox { padding-right: 34px; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
  subcontrol-origin: border; width: 30px; border: 0; background: transparent;
}
QAbstractSpinBox::up-button { subcontrol-position: top right; border-top-right-radius: 3px; }
QAbstractSpinBox::down-button { subcontrol-position: bottom right; border-bottom-right-radius: 3px; }
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover { background: #2d2f35; }
QAbstractSpinBox::up-arrow { image: url("ASSET_ROOT/chevron-up.png"); width: 14px; height: 14px; }
QAbstractSpinBox::down-arrow { image: url("ASSET_ROOT/chevron-down.png"); width: 14px; height: 14px; }
QCheckBox { min-height: 26px; spacing: 10px; }
QFrame#surface QCheckBox { font-size: 15px; min-height: 30px; }
QCheckBox:hover { color: #ffffff; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 4px; }
QCheckBox::indicator:unchecked { background: #12171c; border: 1px solid #808086; }
QCheckBox::indicator:unchecked:hover { border-color: #9bd7ff; }
QCheckBox::indicator:checked { background: #9bd7ff; border: 1px solid #9bd7ff; image: url("ASSET_ROOT/check.png"); }
QCheckBox::indicator:checked:hover { background: #c6e8ff; }
QCheckBox::indicator:checked:disabled { background: #707074; border-color: #707074; }
QWidget:disabled { color: #858589; }
QLineEdit:read-only:disabled { color: #858589; }
QPlainTextEdit { padding: 12px; font-size: 15px; }
QPlainTextEdit#briefGoal { padding: 14px; font-size: 16px; background: #12171c; border-color: #30383f; }
QPlainTextEdit#ocrText { background: #101214; border: 1px solid #383a40; padding: 12px; }
QTabWidget::pane { border: 0; }
QTabBar::tab { background: transparent; color: #c1c3cb; padding: 8px 16px; margin-right: 4px;
  border: 0; border-bottom: 2px solid #303237; font-size: 15px; font-weight: 600; }
QTabBar::tab:selected { background: transparent; color: #9bd7ff; border-bottom: 2px solid #9bd7ff; }
QTabBar::tab:hover { color: white; background: #202126; }
QTabBar::tab:selected:hover { color: #c1e6ff; }
QTabBar::tab:focus { border-bottom-color: white; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus,
QTableView:focus, QListView:focus, QPlainTextEdit:focus { border: 1px solid #9bd7ff; }
QPushButton#nav:focus { border-bottom-color: #9bd7ff; }
QPlainTextEdit#ocrText:focus { border-color: #9bd7ff; }
QPushButton#primary:focus { border: 2px solid white; padding: 6px 13px; }
QCheckBox:focus { outline: 1px solid #9bd7ff; }
QListView#filmstrip { background: #101214; border: 0; padding: 2px; }
QListView#filmstrip:focus { border-color: #9bd7ff; }
QTableView { background: #191d21; alternate-background-color: #212329;
  selection-background-color: #223a4c; selection-color: white; border: 1px solid #303237; }
QHeaderView, QHeaderView::section { background: #262d34; color: #c7c7cb; border: 0; }
QHeaderView::section { border-bottom: 1px solid #37373a; padding: 7px 10px; font-weight: 600; }
QProgressBar { min-height: 3px; max-height: 3px; border: 0; background: #2b2b2f; }
QProgressBar::chunk { background: #9bd7ff; }
QDialog#updateDialog { background: #191d21; }
QDialog#updateDialog QLabel#workTitle { font-size: 24px; }
QDialog#updateDialog QFrame#releaseRow { background: #12171c; border-radius: 6px; min-height: 44px; }
QDialog#updateDialog QLabel#currentVersion, QDialog#updateDialog QLabel#nextVersion {
  font-family: Consolas; font-size: 19px; color: #b7c1cc;
}
QDialog#updateDialog QLabel#nextVersion { font-weight: 600; color: #9bd7ff; }
QDialog#updateDialog QLabel#muted, QDialog#updateDialog QLabel#fileName { font-size: 16px; }
QDialog#updateDialog QLabel#readout { font-size: 20px; }
QDialog#updateDialog QPushButton { font-size: 16px; min-height: 30px; padding: 8px 20px; }
QDialog#updateDialog QPushButton:focus { padding: 7px 19px; }
QDialog#updateDialog QLabel#percent { font-size: 34px; font-weight: 600; color: #9bd7ff; }
QDialog#updateDialog QProgressBar { min-height: 7px; max-height: 7px; background: #353d46; border-radius: 3px; }
QDialog#updateDialog QProgressBar::chunk { border-radius: 3px; }
QLabel#instantHelp, QToolTip { color: #f5f5f6; background: #23242a; border: 1px solid #686a72; padding: 8px; }
QFrame#footer { background: #15191d; border-top: 1px solid #37383d; }
"""
