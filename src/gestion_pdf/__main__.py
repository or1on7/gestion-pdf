"""Point d'entrée CLI : `python -m gestion_pdf <commande>` (et script `gestion-pdf`)."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from . import __version__
from .application.classify_service import ClassifyService
from .application.rename_service import RenameService
from .application.scan_service import ScanService
from .application.search_service import SearchService
from .config import AppConfig
from .domain.entities import TopicLabel
from .domain.events import DocumentProcessed, ScanEvent
from .infrastructure.classifier.rules_classifier import RulesClassifier
from .infrastructure.db.sqlite_index import SqliteIndex
from .infrastructure.fs.crawler import FileCrawlerImpl
from .infrastructure.ocr.tesseract_ocr import TesseractOcr
from .infrastructure.pdf.mupdf_extractor import MupdfExtractor


def _build_services(
    config: AppConfig,
) -> tuple[SqliteIndex, ScanService, SearchService, ClassifyService, RenameService]:
    index = SqliteIndex(config.db_path)
    crawler = FileCrawlerImpl(
        excludes=config.excludes,
        include_hidden=config.include_hidden,
        follow_symlinks=config.follow_symlinks,
    )
    scan = ScanService(
        crawler=crawler,
        extractor=MupdfExtractor(),
        ocr=TesseractOcr(),
        index=index,
        ocr_languages=config.ocr_languages,
        ocr_enabled=config.ocr_enabled,
        passwords=config.passwords,
    )
    search = SearchService(index)
    classify = ClassifyService(index, RulesClassifier(config.topics_path, config.min_confidence))
    rename = RenameService(index, config.rename_pattern)
    return index, scan, search, classify, rename


def _on_event(event: ScanEvent) -> None:
    if isinstance(event, DocumentProcessed):
        print(f"  [{event.index}/{event.total}] {event.path.name}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gestion-pdf", description="Scan, recherche et renommage de PDF (100 % local)"
    )
    parser.add_argument("--version", action="version", version=f"gestion-pdf {__version__}")
    parser.add_argument("--config", type=Path, default=None, help="fichier config.toml")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="lance l'interface graphique (défaut si aucune commande)")
    p_scan = sub.add_parser("scan", help="scanne un dossier")
    p_scan.add_argument("root", type=Path)
    p_search = sub.add_parser("search", help="recherche plein texte")
    p_search.add_argument("query")
    p_search.add_argument("--csv", type=Path, default=None, help="exporte les résultats en CSV")
    sub.add_parser("classify", help="classifie les documents indexés par sujet")
    p_rename = sub.add_parser("rename", help="propose/applique des renommages")
    p_rename.add_argument("root", type=Path)
    p_rename.add_argument("--apply", action="store_true", help="applique (défaut : simulation)")
    p_rename.add_argument("--undo", metavar="BATCH_ID", help="annule un lot de renommages")
    args = parser.parse_args(argv)
    if args.cmd is None:
        args.cmd = "gui"  # double-clic sur l'AppImage → GUI

    config = AppConfig.load(args.config)

    if args.cmd == "gui":
        from .gui.app import run_gui

        return run_gui()

    index, scan, search, classify, rename = _build_services(config)

    if args.cmd == "scan":
        scan._on_event = _on_event
        stats = scan.scan(args.root)
        print(
            f"Total={stats.total} traités={stats.processed} erreurs={stats.errors} "
            f"verrouillés={stats.locked} ocr={stats.ocr}"
        )
        return 0 if stats.errors == 0 else 1

    if args.cmd == "search":
        hits = search.search(args.query)
        for hit in hits:
            topic = index.get_topic(hit.path)
            label = f" [{topic.label} {topic.score:.0%}]" if topic else ""
            print(f"{hit.path} (p.{hit.page}){label}\n    {hit.snippet}")
        if args.csv:
            with args.csv.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["chemin", "page", "sujet", "confiance", "extrait"])
                for hit in hits:
                    topic = index.get_topic(hit.path)
                    writer.writerow(
                        [
                            str(hit.path),
                            hit.page,
                            topic.label if topic else "",
                            f"{topic.score:.2f}" if topic else "",
                            hit.snippet.replace("\n", " "),
                        ]
                    )
            print(f"CSV exporté : {args.csv} ({len(hits)} ligne(s))")
        return 0

    if args.cmd == "classify":
        topics = classify.classify_all()
        for path, t in sorted(topics.items(), key=lambda kv: str(kv[0])):
            print(f"{t.label:15s} {t.score:.0%}  {path}")
        return 0

    if args.cmd == "rename":
        if args.undo:
            n = rename.undo_batch(args.undo, base_dir=args.root)
            print(f"{n} nom(s) restauré(s).")
            return 0
        docs = [
            d
            for d in index.iter_documents()
            if d.status.value == "ok" and str(d.path).startswith(str(args.root))
        ]
        doc_topics: dict[Path, TopicLabel] = {}
        for d in docs:
            topic = index.get_topic(d.path)
            if topic is not None:
                doc_topics[d.path] = topic
        proposals = rename.plan(docs, doc_topics)
        for p in proposals:
            print(f"[{p.status.value}] {p.path.name} -> {p.new_path.name} {p.reason}")
        if args.apply:
            batch = rename.apply(proposals)
            applied = sum(1 for p in proposals if p.status.value == "applied")
            print(f"Lot {batch}: {applied} renommage(s) appliqué(s).")
            print(f"Annulation: gestion-pdf rename {args.root} --undo {batch}")
        else:
            print("Simulation uniquement (aucun fichier modifié).")
            print("Relancer avec --apply pour appliquer.")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
