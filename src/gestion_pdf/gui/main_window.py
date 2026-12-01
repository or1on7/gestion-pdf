"""Fenêtre principale de gestion-pdf (3 panneaux : arborescence / résultats / détail)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..application.classify_service import ClassifyService
from ..application.rename_service import RenameService
from ..application.scan_service import ScanService
from ..application.search_service import SearchService
from ..config import AppConfig
from ..domain.entities import RenameProposal, ScanStats, TopicLabel
from ..domain.events import DocumentProcessed, ScanEvent, ScanStarted
from ..infrastructure.classifier.rules_classifier import RulesClassifier
from ..infrastructure.db.sqlite_index import SqliteIndex
from ..infrastructure.fs.crawler import FileCrawlerImpl
from ..infrastructure.ocr.tesseract_ocr import TesseractOcr
from ..infrastructure.pdf.mupdf_extractor import MupdfExtractor

RESULT_COLUMNS = ["Nom", "Chemin", "Sujet", "Confiance", "Extrait"]


class ScanSignals(QObject):
    scan_event = Signal(object)  # ScanEvent
    finished = Signal(object)  # ScanStats


class ScanThread(QThread):
    def __init__(self, service: ScanService, root: Path, signals: ScanSignals) -> None:
        super().__init__()
        self._service = service
        self._root = root
        self._signals = signals

    def run(self) -> None:
        self._service._on_event = self._signals.scan_event.emit  # pont vers le thread UI
        stats = self._service.scan(self._root)
        self._signals.finished.emit(stats)


class MainWindow(QMainWindow):
    """Fenêtre principale (scan → recherche → classification → renommage)."""

    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__()
        self.setWindowTitle("gestion-pdf — scan, recherche et renommage de PDF")
        self.resize(1280, 800)
        self._config = config or AppConfig.load()
        self._index = SqliteIndex(self._config.db_path)
        self._proposals: list[RenameProposal] = []
        self._scan_thread: ScanThread | None = None

        self._build_ui()
        self._wire_services()

    # -- UI ----------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)

        top = QHBoxLayout()
        self.root_edit = QLineEdit()
        self.root_edit.setPlaceholderText("Dossier racine à scanner…")
        browse = QPushButton("Parcourir…")
        browse.clicked.connect(self._browse)
        self.scan_btn = QPushButton("Scanner")
        self.scan_btn.clicked.connect(self._start_scan)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText('Recherche plein texte (ex: "facture" -brouillon)…')
        self.search_edit.returnPressed.connect(self._search)
        search_btn = QPushButton("Rechercher")
        search_btn.clicked.connect(self._search)
        self.classify_btn = QPushButton("Classer par sujet")
        self.classify_btn.clicked.connect(self._classify)
        top.addWidget(QLabel("Dossier:"))
        top.addWidget(self.root_edit, 2)
        top.addWidget(browse)
        top.addWidget(self.scan_btn)
        top.addWidget(self.search_edit, 3)
        top.addWidget(search_btn)
        top.addWidget(self.classify_btn)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Arborescence"])
        splitter.addWidget(self.tree)

        self.table = QTableWidget(0, len(RESULT_COLUMNS))
        self.table.setHorizontalHeaderLabels(RESULT_COLUMNS)
        splitter.addWidget(self.table)

        right = QWidget()
        rlayout = QVBoxLayout(right)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.rename_edit = QLineEdit()
        self.rename_edit.setPlaceholderText("Nouveau nom proposé…")
        btns = QHBoxLayout()
        self.plan_btn = QPushButton("Proposer renommages")
        self.plan_btn.clicked.connect(self._plan_renames)
        self.apply_btn = QPushButton("Appliquer")
        self.apply_btn.clicked.connect(self._apply_renames)
        self.undo_btn = QPushButton("Annuler le lot")
        self.undo_btn.clicked.connect(self._undo)
        for b in (self.plan_btn, self.apply_btn, self.undo_btn):
            btns.addWidget(b)
        rlayout.addWidget(QLabel("Détail / renommage"))
        rlayout.addWidget(self.detail, 1)
        rlayout.addWidget(self.rename_edit)
        rlayout.addLayout(btns)
        splitter.addWidget(right)
        splitter.setSizes([300, 600, 380])
        layout.addWidget(splitter, 1)

        self.status = QLabel("Prêt. Choisissez un dossier puis « Scanner ».")
        layout.addWidget(self.status)
        self.setCentralWidget(central)

    def _wire_services(self) -> None:
        crawler = FileCrawlerImpl(
            excludes=self._config.excludes,
            include_hidden=self._config.include_hidden,
            follow_symlinks=self._config.follow_symlinks,
        )
        self._scan_service = ScanService(
            crawler=crawler,
            extractor=MupdfExtractor(),
            ocr=TesseractOcr(),
            index=self._index,
            ocr_languages=self._config.ocr_languages,
            ocr_enabled=self._config.ocr_enabled,
            passwords=self._config.passwords,
        )
        self._search_service = SearchService(self._index)
        self._classify_service = ClassifyService(
            self._index, RulesClassifier(self._config.topics_path, self._config.min_confidence)
        )
        self._rename_service = RenameService(self._index, self._config.rename_pattern)

    # -- actions -----------------------------------------------------------
    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Dossier racine")
        if d:
            self.root_edit.setText(d)

    def _start_scan(self) -> None:
        root = Path(self.root_edit.text().strip())
        if not root.is_dir():
            QMessageBox.warning(self, "gestion-pdf", "Choisissez un dossier valide.")
            return
        self.status.setText(f"Scan de {root}…")
        signals = ScanSignals()
        signals.scan_event.connect(self._on_scan_event)
        signals.finished.connect(self._on_scan_finished)
        self._scan_thread = ScanThread(self._scan_service, root, signals)
        self._scan_thread.start()

    def _on_scan_event(self, event: ScanEvent) -> None:
        if isinstance(event, ScanStarted):
            self.tree.clear()
            root_item = QTreeWidgetItem(self.tree, [str(event.root)])
            self.tree.addTopLevelItem(root_item)
        elif isinstance(event, DocumentProcessed):
            item = QTreeWidgetItem([f"{event.path.name} ({'OCR' if event.ocr else 'texte'})"])
            top = self.tree.topLevelItem(0)
            if top is not None:
                top.addChild(item)
            self.status.setText(f"{event.index}/{event.total} : {event.path.name}")

    def _on_scan_finished(self, stats: ScanStats) -> None:
        self.status.setText(
            f"Scan terminé : {stats.processed}/{stats.total} documents, "
            f"{stats.errors} erreurs, {stats.locked} verrouillés, {stats.ocr} OCR."
        )

    def _search(self) -> None:
        hits = self._search_service.search(self.search_edit.text())
        self.table.setRowCount(len(hits))
        for row, hit in enumerate(hits):
            topic = self._index.get_topic(hit.path)
            values = [
                hit.path.name,
                str(hit.path.parent),
                topic.label if topic else "",
                f"{topic.score:.0%}" if topic else "",
                f"p.{hit.page} : {hit.snippet}",
            ]
            for col, v in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem(v))
        self.status.setText(f"{len(hits)} occurrence(s).")

    def _classify(self) -> None:
        topics = self._classify_service.classify_all()
        self.status.setText(f"Classification terminée : {len(topics)} documents classés.")

    def _plan_renames(self) -> None:
        docs = [d for d in self._index.iter_documents() if d.status.value == "ok"]
        topics: dict[Path, TopicLabel] = {}
        for d in docs:
            topic = self._index.get_topic(d.path)
            if topic is not None:
                topics[d.path] = topic
        self._proposals = self._rename_service.plan(docs, topics)
        lines = [
            f"{p.path.name} → {p.new_path.name} [{p.status.value}] {p.reason}"
            for p in self._proposals
        ]
        self.detail.setPlainText("\n".join(lines) if lines else "Aucune proposition.")
        self.status.setText(
            f"{len(self._proposals)} proposition(s) (simulation, rien n'est modifié)."
        )

    def _apply_renames(self) -> None:
        if not self._proposals:
            return
        batch = self._rename_service.apply(self._proposals)
        applied = sum(1 for p in self._proposals if p.status.value == "applied")
        self._last_batch = batch
        QMessageBox.information(
            self, "gestion-pdf", f"{applied} renommage(s) appliqué(s). Lot : {batch}"
        )
        self.status.setText(f"Lot {batch} appliqué ({applied} renommages).")

    def _undo(self) -> None:
        batch = getattr(self, "_last_batch", "")
        if not batch:
            return
        n = self._rename_service.undo_batch(batch)
        self.status.setText(f"Annulation du lot {batch} : {n} nom(s) restauré(s).")

    _last_batch: str = ""
