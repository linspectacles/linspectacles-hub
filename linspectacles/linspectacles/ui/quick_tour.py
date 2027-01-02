"""Offline, reusable native Quick Tour for LinSpectacles (CLI help tour)."""
from __future__ import annotations

import html

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QListWidget,
                             QPushButton, QTextBrowser, QVBoxLayout)

from .. import APP_NAME

CHAPTERS: tuple[tuple[str, str], ...] = (
    ('Welcome to LinSpectacles', 'LinSpectacles is a read-only Linux inspection workbench. Applets inspect individual Linux subsystems and also work standalone. The Hub connects, organizes and contextualizes them. Hub Modules extend the workbench rather than providing standalone inspectors.'),
    ('Dashboard and sidebar', 'Dashboard reports installed, enabled and loaded components without scanning Linux. Select an enabled applet in the sidebar to inspect its subsystem. A green dot indicates an applet loaded in this Hub session, not necessarily the selected view. Ctrl+Shift+F focuses applet search; Ctrl+W returns to Dashboard.'),
    ('Applets', "Configuration → Applets shows installed User and Package-managed copies. Enable the copies you want available in the sidebar. Right-click an applet for Options when supported or Launch Standalone. F5 starts the active applet's separate standalone window. Lazy loading defers importing enabled applets until first opened."),
    ('Hub Modules', 'Configuration → Modules manages logical module enablement and Dashboard visibility. Modules may extend navigation, Dashboard, configuration and contextual help. User and Package-managed copies can coexist; the source preference chooses which implementation runs.'),
    ('Install and update', 'Use Configuration → Applets or Modules, or drop a component ZIP on the Dashboard/sidebar. Only the active User store is writable. A newer version can replace the existing User copy after confirmation; equal and older versions are refused. Restart after replacing loaded code. Package-managed component files belong to their package provider.'),
    ('Runtime and storage', 'Source Portable keeps preferences and User components in the Hub tree. Source Integrated and Packaged use XDG configuration and data paths. Configuration → Runtime can migrate a Source installation between Portable and Integrated, with optional component copying. Existing target component folders are never overwritten. The preferred component source does not change the runtime paths.'),
    ('Terminal commands', "Run linspectacles -h for the complete command reference, -d for diagnostics and storage paths, -al and -ml to list applets and modules, and -s APPLET_ID (also -as or -os) to launch standalone. Use -o APPLET_ID to open in the Hub. Launch commands also accept aliases made from the first three characters of the first and last ID particles, such as profin for problem-finder; use full IDs if aliases collide. If Applet Organizer is installed, -g lists default and custom groups with user assignments taking priority and -g \"My Group\" launches members standalone. -r refreshes the running Hub's inventory; -rs restarts only the Hub. Close the Hub before modifying components or preferences from the terminal."),
    ('Documentation and shortcuts', 'F1 opens the public README. Ctrl+, and Ctrl+. cycle applets; Ctrl+W returns to Dashboard; Ctrl+Shift+/ opens Configuration; Ctrl+Shift+F focuses search. F5 launches the active applet standalone. Shift+F1 is reserved for contextual help from Encyclopedia when provided. List the Hub keyboard shortcuts with linspectacles -h shortcuts. Reopen this tour with linspectacles -h tour.'),
)

class QuickTourDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f'{APP_NAME} — Quick Tour')
        self.setMinimumSize(760, 540)
        self.resize(940, 680)
        layout = QVBoxLayout(self)
        heading = QLabel('LinSpectacles Hub — Quick Tour')
        font = heading.font(); font.setPointSize(max(font.pointSize() + 5, 16)); font.setBold(True)
        heading.setFont(font)
        layout.addWidget(heading)
        subheading = QLabel('Expose. Explore. Explain.  ·  An offline guide to the Hub and its components.')
        subheading.setWordWrap(True)
        layout.addWidget(subheading)
        middle = QHBoxLayout()
        self.chapter_list = QListWidget()
        self.chapter_list.setMinimumWidth(225)
        self.chapter_list.setMaximumWidth(285)
        for index, (title, _) in enumerate(CHAPTERS, 1):
            self.chapter_list.addItem(f'{index:02d}   {title}')
        self.chapter_list.currentRowChanged.connect(self._show_chapter)
        middle.addWidget(self.chapter_list)
        self.article = QTextBrowser()
        self.article.setOpenExternalLinks(False)
        self.article.setReadOnly(True)
        middle.addWidget(self.article, 1)
        layout.addLayout(middle, 1)
        buttons = QHBoxLayout()
        self.position = QLabel()
        buttons.addWidget(self.position)
        buttons.addStretch(1)
        self.previous = QPushButton('Previous')
        self.previous.clicked.connect(lambda: self.chapter_list.setCurrentRow(max(0, self.chapter_list.currentRow()-1)))
        buttons.addWidget(self.previous)
        self.next = QPushButton('Next')
        self.next.clicked.connect(lambda: self.chapter_list.setCurrentRow(min(len(CHAPTERS)-1, self.chapter_list.currentRow()+1)))
        buttons.addWidget(self.next)
        close = QPushButton('Close')
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.chapter_list.setCurrentRow(0)

    def _show_chapter(self, index: int) -> None:
        if not 0 <= index < len(CHAPTERS):
            return
        title, description = CHAPTERS[index]
        blocks = '\n'.join(f'<p>{html.escape(paragraph).replace(chr(10), '<br>')}</p>' for paragraph in description.strip().split('\n\n'))
        self.article.setHtml(f'<h2>{index+1:02d}. {html.escape(title)}</h2>{blocks}')
        self.position.setText(f'Chapter {index+1} of {len(CHAPTERS)}')
        self.previous.setEnabled(index > 0)
        self.next.setEnabled(index < len(CHAPTERS)-1)

def show_quick_tour(parent=None):
    """Open the shared tour in the existing QApplication."""
    from ..styles import DARK_STYLESHEET

    dialog = QuickTourDialog(parent)
    dialog.setStyleSheet(DARK_STYLESHEET)
    dialog.exec()


def run_quick_tour(program_root):
    from pathlib import Path

    app = QApplication([])
    app.setApplicationName(APP_NAME)
    icon_path = Path(program_root) / "assets" / "linspectacles-icon.png"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))
    show_quick_tour()
    return 0
