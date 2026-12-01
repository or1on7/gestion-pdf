"""Fenêtre principale de gestion-pdf : vignettes, filtres, export, renommage.

3 panneaux :
  - gauche  : arborescence scannée
  - centre  : résultats de recherche (avec vignette de la 1ʳᵉ page) + filtres
  - droite  : aperçu (vignette grand format), métadonnées, sujet, renommage
"""

from __future__ import annotations

import csv
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QThread, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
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
from ..domain.entities import RenameProposal, ScanStats, SearchHit, TopicLabel
from ..domain.events import DocumentProcessed, ScanEvent, ScanStarted
from ..infrastructure.classifier.rules_classifier import RulesClassifier
from ..infrastructure.db.sqlite_index import SqliteIndex
from ..infrastructure.fs.crawler import FileCrawlerImpl
from ..infrastructure.ocr.tesseract_ocr import TesseractOcr
from ..infrastructure.pdf.mupdf_extractor import MupdfExtractor

RESULT_COLUMNS = ["Aperçu", "Nom", "Chemin", "Sujet", "Confiance", "Extrait"]
THUMB_SIZE = QSize(48, 64)
PREVIEW_SIZE = 220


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


def _thumbnail_icon(data: bytes | None, size: QSize) -> QIcon:
    if not data:
        return QIcon()
    pix = QPixmap()
    pix.loadFromData(data)
    return QIcon(
        pix.scaled(
            size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
    )


class MainWindow(QMainWindow):
    """Fenêtre principale (scan → recherche/filtres → classification → renommage)."""

    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__()
        self.setWindowTitle("gestion-pdf — scan, recherche et renommage de PDF")
        self.resize(1400, 850)
        self._config = config or AppConfig.load()
        self._index = SqliteIndex(self._config.db_path)
        self._proposals: list[RenameProposal] = []
        self._hits: list[SearchHit] = []
        self._scan_thread: ScanThread | None = None
        self._last_batch = ""

        self._build_ui()
        self._wire_services()

    # -- construction de l'UI ---------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)

        # ligne 1 : dossier + scan
        top = QHBoxLayout()
        self.root_edit = QLineEdit()
        self.root_edit.setPlaceholderText("Dossier racine à scanner…")
        browse = QPushButton("Parcourir…")
        browse.clicked.connect(self._browse)
        self.scan_btn = QPushButton("Scanner")
        self.scan_btn.clicked.connect(self._start_scan)
        top.addWidget(QLabel("Dossier:"))
        top.addWidget(self.root_edit, 2)
        top.addWidget(browse)
        top.addWidget(self.scan_btn)
        layout.addLayout(top)

        # ligne 2 : recherche + filtres + actions
        filters = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            'Recherche (ex: "facture" -brouillon, regex… Ctrl+Entrée)'
        )
        self.search_edit.returnPressed.connect(self._search)
        search_btn = QPushButton("Rechercher")
        search_btn.clicked.connect(self._search)
        self.topic_filter = QComboBox()
        self.topic_filter.addItem("Tous les sujets")
        self.topic_filter.currentIndexChanged.connect(self._refresh_table)
        self.dir_filter = QComboBox()
        self.dir_filter.addItem("Tous les dossiers")
        self.dir_filter.currentIndexChanged.connect(self._refresh_table)
        self.classify_btn = QPushButton("Classer par sujet")
        self.classify_btn.clicked.connect(self._classify)
        self.export_btn = QPushButton("Exporter résultats (CSV)…")
        self.export_btn.clicked.connect(self._export_results_csv)
        filters.addWidget(self.search_edit, 3)
        filters.addWidget(search_btn)
        filters.addWidget(QLabel("Sujet:"))
        filters.addWidget(self.topic_filter)
        filters.addWidget(QLabel("Dossier:"))
        filters.addWidget(self.dir_filter, 2)
        filters.addWidget(self.classify_btn)
        filters.addWidget(self.export_btn)
        layout.addLayout(filters)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Arborescence"])
        splitter.addWidget(self.tree)

        self.table = QTableWidget(0, len(RESULT_COLUMNS))
        self.table.setHorizontalHeaderLabels(RESULT_COLUMNS)
        self.table.setIconSize(THUMB_SIZE)
        self.table.setRowHeight(0, 0)  # ajusté au chargement
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.currentCellChanged.connect(self._on_selection)
        self.table.setColumnWidth(0, 56)
        splitter.addWidget(self.table)

        right = QWidget()
        rlayout = QVBoxLayout(right)
        self.preview = QLabel("Aucun document sélectionné")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(PREVIEW_SIZE)
        self.preview.setFrameShape(QFrame.Shape.StyledPanel)
        rlayout.addWidget(self.preview)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        rlayout.addWidget(self.detail, 1)
        self.rename_edit = QLineEdit()
        self.rename_edit.setPlaceholderText("Nouveau nom proposé…")
        btns = QHBoxLayout()
        self.plan_btn = QPushButton("Proposer renommages")
        self.plan_btn.clicked.connect(self._plan_renames)
        self.export_prop_btn = QPushButton("Exporter propositions…")
        self.export_prop_btn.clicked.connect(self._export_proposals_csv)
        self.apply_btn = QPushButton("Appliquer")
        self.apply_btn.clicked.connect(self._apply_renames)
        self.undo_btn = QPushButton("Annuler le lot")
        self.undo_btn.clicked.connect(self._undo)
        for b in (self.plan_btn, self.export_prop_btn, self.apply_btn, self.undo_btn):
            btns.addWidget(b)
        rlayout.addWidget(QLabel("Renommage"))
        rlayout.addWidget(self.rename_edit)
        rlayout.addLayout(btns)
        splitter.addWidget(right)
        splitter.setSizes([280, 640, 420])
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

    # -- scan ---------------------------------------------------------------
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
            self.tree.addTopLevelItem(QTreeWidgetItem(self.tree, [str(event.root)]))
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
        self._reload_filters()

    # -- recherche + filtres -------------------------------------------------
    def _reload_filters(self) -> None:
        """Recharge les combos de filtres (sujets + dossiers) depuis l'index."""
        self.topic_filter.blockSignals(True)
        self.topic_filter.clear()
        self.topic_filter.addItem("Tous les sujets")
        for label in self._index.list_topics():
            self.topic_filter.addItem(label)
        self.topic_filter.blockSignals(False)

        self.dir_filter.blockSignals(True)
        self.dir_filter.clear()
        self.dir_filter.addItem("Tous les dossiers")
        dirs = sorted({str(d.path.parent) for d in self._index.iter_documents()})
        for d in dirs:
            self.dir_filter.addItem(d)
        self.dir_filter.blockSignals(False)

    def _search(self) -> None:
        try:
            self._hits = self._search_service.search(self.search_edit.text())
        except Exception as exc:  # requête invalide
            QMessageBox.warning(self, "gestion-pdf", f"Recherche invalide : {exc}")
            return
        self._reload_filters()
        self._refresh_table()
        self.status.setText(
            f"{len(self._hits)} occurrence(s) — {self.table.rowCount()} affichée(s) après filtres."
        )

    def _refresh_table(self) -> None:
        """Applique les filtres sujet/dossier et remplit la table (avec vignettes)."""
        topic_sel = self.topic_filter.currentText()
        dir_sel = self.dir_filter.currentText()
        rows = []
        for hit in self._hits:
            if topic_sel != "Tous les sujets":
                t = self._index.get_topic(hit.path)
                if not t or t.label != topic_sel:
                    continue
            if dir_sel != "Tous les dossiers" and str(hit.path.parent) != dir_sel:
                continue
            rows.append(hit)
        self.table.setRowCount(len(rows))
        for row, hit in enumerate(rows):
            topic = self._index.get_topic(hit.path)
            thumb_item = QTableWidgetItem()
            thumb_item.setIcon(_thumbnail_icon(self._index.get_thumbnail(hit.path), THUMB_SIZE))
            thumb_item.setFlags(Qt.ItemFlag.NoItemFlags)  # vignette non éditable
            values = [
                None,
                hit.path.name,
                str(hit.path.parent),
                topic.label if topic else "",
                f"{topic.score:.0%}" if topic else "",
                f"p.{hit.page} : {hit.snippet}",
            ]
            for col, v in enumerate(values):
                if col == 0:
                    self.table.setItem(row, col, thumb_item)
                else:
                    self.table.setItem(row, col, QTableWidgetItem(v or ""))
            self.table.setRowHeight(row, 56)

    def _on_selection(self, row: int, *_args: int) -> None:
        if row < 0 or row >= len(self._filtered_rows()):
            return
        hit = self._filtered_rows()[row]
        topic = self._index.get_topic(hit.path)
        thumb = self._index.get_thumbnail(hit.path)
        if thumb:
            pix = QPixmap()
            pix.loadFromData(thumb)
            self.preview.setPixmap(
                pix.scaled(
                    PREVIEW_SIZE,
                    PREVIEW_SIZE,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.preview.setText("Pas d'aperçu")
        lines = [
            f"Fichier : {hit.path}",
            f"Sujet : {topic.label if topic else '—'} ({f'{topic.score:.0%}' if topic else ''})",
            f"Preuves : {', '.join(topic.evidence[:3])}" if topic and topic.evidence else "",
            f"Occurrence p.{hit.page} : {hit.snippet}",
        ]
        self.detail.setPlainText("\n".join(ln for ln in lines if ln))
        # pré-remplit le champ de renommage pour ce document
        doc = next((d for d in self._index.iter_documents() if d.path == hit.path), None)
        if doc is not None:
            self.rename_edit.setText(self._rename_service.build_name(doc, topic))

    def _filtered_rows(self) -> list[SearchHit]:
        topic_sel = self.topic_filter.currentText()
        dir_sel = self.dir_filter.currentText()
        out = []
        for hit in self._hits:
            if topic_sel != "Tous les sujets":
                t = self._index.get_topic(hit.path)
                if not t or t.label != topic_sel:
                    continue
            if dir_sel != "Tous les dossiers" and str(hit.path.parent) != dir_sel:
                continue
            out.append(hit)
        return out

    # -- classification ------------------------------------------------------
    def _classify(self) -> None:
        topics = self._classify_service.classify_all()
        self.status.setText(f"Classification terminée : {len(topics)} documents classés.")
        self._reload_filters()
        self._refresh_table()

    # -- renommage ------------------------------------------------------------
    def _plan_renames(self) -> None:
        docs = [d for d in self._index.iter_documents() if d.status.value == "ok"]
        doc_topics: dict[Path, TopicLabel] = {}
        for d in docs:
            topic = self._index.get_topic(d.path)
            if topic is not None:
                doc_topics[d.path] = topic
        self._proposals = self._rename_service.plan(docs, doc_topics)
        lines = [
            f"[{p.status.value}] {p.path.name} → {p.new_path.name} {p.reason}".replace("→", "->")
            for p in self._proposals
        ]
        self.detail.setPlainText("\n".join(lines) if lines else "Aucune proposition.")
        n_ok = sum(1 for p in self._proposals if p.status.value in ("ok", "conflict"))
        self.status.setText(
            f"{len(self._proposals)} proposition(s), {n_ok} applicables (simulation)."
        )

    def _apply_renames(self) -> None:
        if not self._proposals:
            return
        self._last_batch = self._rename_service.apply(self._proposals)
        applied = sum(1 for p in self._proposals if p.status.value == "applied")
        QMessageBox.information(
            self, "gestion-pdf", f"{applied} renommage(s) appliqué(s). Lot : {self._last_batch}"
        )
        self.status.setText(f"Lot {self._last_batch} appliqué ({applied} renommages).")
        self._reload_filters()

    def _undo(self) -> None:
        if not self._last_batch:
            return
        n = self._rename_service.undo_batch(self._last_batch)
        self.status.setText(f"Annulation du lot {self._last_batch} : {n} nom(s) restauré(s).")
        self._reload_filters()

    # -- exports ---------------------------------------------------------------
    def _export_results_csv(self) -> None:
        if not self._hits:
            QMessageBox.information(self, "gestion-pdf", "Lancez d'abord une recherche.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter les résultats", "resultats.csv", "CSV (*.csv)"
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["chemin", "page", "sujet", "confiance", "extrait"])
            for hit in self._filtered_rows():
                topic = self._index.get_topic(hit.path)
                writer.writerow(
                    [
                        str(hit.path),
                        hit.page,
                        topic.label if topic else "",
                        f"{topic.score:.2f}" if topic else "",
                        hit.snippet.replace("\n", " "),
                    ]
                )
        self.status.setText(f"Résultats exportés : {path}")

    def _export_proposals_csv(self) -> None:
        if not self._proposals:
            QMessageBox.information(
                self, "gestion-pdf", "Générez d'abord les propositions de renommage."
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter les propositions", "propositions.csv", "CSV (*.csv)"
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["ancien_chemin", "nouveau_chemin", "statut", "raison"])
            for p in self._proposals:
                writer.writerow([str(p.path), str(p.new_path), p.status.value, p.reason])
        self.status.setText(f"Propositions exportées : {path}")
