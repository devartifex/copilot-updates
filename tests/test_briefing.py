import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import create_pptx
import fetch_articles
import process_articles
from briefing import load_plan


START, END = "2025-01-01", "2025-01-31"
SLUGS = [f"2025-01-{i:02}-fixture-{i}" for i in range(1, 9)]
UI = dict(zip(
    ("agenda", "appendix", "previous", "next", "published", "effective", "reference",
     "primary", "supplemental", "curated", "takeaway", "decisions"),
    ("Agenda", "Appendice", "Indietro", "Avanti", "Pubblicato", "Effettivo", "Vedi anche",
     "Ambito primario", "Correlato", "Selezione correlata", "Da ricordare", "Decisioni"),
))


class BriefingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan_path = self.root / "plan.json"
        self.inventory_path = self.root / "inventory.json"
        self.plan = {
            "locale": "it", "from_date": START, "to_date": END, "title": "Aggiornamenti",
            "ui": UI, "statuses": {"confirmed_retirement": "Ritiro confermato"},
            "chapters": [{"title": "Strumenti", "topics": [{
                "title": "Flussi di lavoro", "takeaway": "Usare il nuovo flusso.",
                "entries": [
                    {"text": "Avviso e ritiro.", "sources": [SLUGS[0], SLUGS[2]],
                     "references": [SLUGS[5]], "milestones": [
                         {"status": "confirmed_retirement", "date": "2025-01-23"}]},
                    {"text": "Aggiornamento correlato.", "sources": [SLUGS[1]]},
                    {"text": "Anteprima.", "sources": [SLUGS[3]]},
                    {"text": "Aggiornamento del client.", "sources": [SLUGS[4]]},
                ],
            }]}],
            "appendix_only": {SLUGS[5]: "Riepilogo: dettagli citati sopra."},
            "decisions": [{"text": "Verificare la migrazione.", "sources": [SLUGS[2]]}],
        }

    def cli(self, module, *args):
        with patch.object(sys, "argv", [module.__name__, "--output-dir", str(self.root), *args]):
            with contextlib.redirect_stdout(io.StringIO()):
                module.main()

    def fetch(self):
        class Response:
            def __init__(self, content, url):
                self.content = content.encode()
                self.text = content
                self.url = url

            def raise_for_status(self):
                pass

        def listing(slug, labels):
            tags = "".join(f'<a href="?label={label}">{label.upper()}</a>' for label in labels)
            return f'<div><a href="/changelog/{slug}/">Article {slug}</a>{tags}</div>'

        def get(url, timeout):
            tail = urlsplit(url).path.strip("/").split("/")[-1]
            if tail == "2025":
                labels = [
                    ("copilot", "actions"), ("actions",), ("copilot",), ("copilot",),
                    ("copilot",), ("copilot",), ("actions",), ("client-apps",),
                ]
                html = "".join(listing(slug, tags) for slug, tags in zip(SLUGS, labels))
                return Response(html + listing(SLUGS[0], ("copilot",)), url)
            return Response(
                f'<meta property="og:image" content="/images/hero.png">'
                f'<h1>Article "{tail}"</h1><div class="changelog-toc"><p>Outline only.</p></div>'
                '<div class="markdown-body--changelog"><p>Source detail.</p></div>', url
            )

        with patch.object(fetch_articles.requests.Session, "get", side_effect=get):
            with patch.object(fetch_articles.time, "sleep"):
                self.cli(fetch_articles, "--briefing", "--labels", "copilot",
                         "--supplemental-labels", "actions", "--from-date", START, "--to-date", END)
        raw = (self.root / "raw" / f"{SLUGS[0]}.md").read_text(encoding="utf-8")
        self.assertIn("Source detail.", raw)
        self.assertNotIn("Outline only.", raw)
        self.assertIn('image_url: "https://github.blog/images/hero.png"', raw)

    def prepare(self):
        self.fetch()
        self.cli(process_articles, "--prepare", "--briefing", "--locale", "it")
        batch = json.loads((self.root / "batch.json").read_text(encoding="utf-8"))
        for item in batch["articles"]:
            meta = "\n".join(f"{key}: {json.dumps(item[key])}"
                             for key in ("title", "date", "type", "labels", "article_url"))
            Path(item["target_file"]).write_text(
                f"---\n{meta}\n---\n\n# Titolo\n\n---\n\n## What changed\n\n"
                "Dettagli della fonte.\n\n<!-- speaker_notes:\nNote per la presentazione.\n-->\n",
                encoding="utf-8",
            )
        self.cli(process_articles, "--prepare", "--briefing", "--locale", "it")
        self.assertEqual(json.loads((self.root / "batch.json").read_text())["articles"], [])
        self.cli(create_pptx, "--locale", "it", "--briefing-inventory", str(self.inventory_path))
        return json.loads(self.inventory_path.read_text(encoding="utf-8"))

    def test_end_to_end_and_article_mode_default(self):
        inventory = self.prepare()
        self.assertEqual(list(inventory["articles"]), SLUGS[:7])
        self.assertEqual(inventory["articles"][SLUGS[0]]["scope"], "primary")
        self.assertEqual(inventory["articles"][SLUGS[1]]["scope"], "supplemental")
        self.assertIn("Dettagli", inventory["articles"][SLUGS[6]]["summary"])
        self.plan_path.write_text(json.dumps(self.plan), encoding="utf-8")
        briefing_path = self.root / "briefing.pptx"
        self.cli(create_pptx, "--locale", "it", "--briefing-plan", str(self.plan_path),
                 "--output", str(briefing_path))
        prs = Presentation(briefing_path)
        slides = list(prs.slides)
        parts = {slide.part for slide in slides}
        text = ["\n".join(shape.text for shape in slide.shapes if shape.has_text_frame) for slide in slides]
        self.assertEqual(sum("Flussi di lavoro\n" in value for value in text), 2)
        self.assertIn("Effettivo: Ritiro confermato: 2025-01-23", "\n".join(text))
        self.assertIn("Vedi anche: 2025-01-06", "\n".join(text))
        self.assertNotIn(SLUGS[6], "\n".join(text))
        self.assertEqual(sum(slide.has_notes_slide for slide in slides), 6)
        self.assertIn("Note per la presentazione.", slides[-1].notes_slide.notes_text_frame.text)
        self.assertTrue(any(shape.shape_type == MSO_SHAPE_TYPE.PICTURE for shape in slides[-2].shapes))

        def jump(slide, label):
            return next(shape.click_action.target_slide for shape in slide.shapes
                        if shape.has_text_frame and shape.text == label)

        self.assertEqual(jump(slides[0], UI["agenda"]), slides[1])
        self.assertEqual(jump(slides[1], "Strumenti"), slides[3])
        self.assertEqual(jump(slides[3], "Flussi di lavoro"), slides[4])
        self.assertEqual(jump(slides[4], UI["next"]), slides[5])
        self.assertEqual(jump(slides[5], UI["previous"]), slides[4])
        self.assertEqual(jump(slides[-1], UI["appendix"]), slides[6])
        for slide in slides:
            rels = list(slide.part.rels.values())
            self.assertTrue(any(rel.reltype == RT.SLIDE for rel in rels))
            for rel in rels:
                if rel.reltype == RT.SLIDE:
                    self.assertIn(rel.target_part, parts)
        timeline_urls = {rel.target_ref for slide in slides[:6] for rel in slide.part.rels.values()
                         if rel.reltype == RT.HYPERLINK}
        self.assertIn(inventory["articles"][SLUGS[5]]["url"], timeline_urls)

        default_path = self.root / "default.pptx"
        self.cli(create_pptx, "--locale", "it", "--label", "copilot", "--output", str(default_path))
        self.assertEqual(len(Presentation(default_path).slides), 2 + 5 * 2)

    def test_invalid_assignments_and_order_rejected(self):
        inventory = self.prepare()
        cases = [
            ("Unaccounted primary", lambda p, rows: p["appendix_only"].clear()),
            ("Duplicate primary", lambda p, rows: p["appendix_only"].update({SLUGS[2]: "Duplicato"})),
            ("publication date order", lambda p, rows: rows.reverse()),
            ("publication date order", lambda p, rows: rows[0]["sources"].reverse()),
            ("unknown source", lambda p, rows: rows[0]["sources"].append("missing")),
            ("unselected supplemental", lambda p, rows: rows[0]["references"].append(SLUGS[6])),
        ]
        for message, change in cases:
            with self.subTest(message=message):
                plan = copy.deepcopy(self.plan)
                change(plan, plan["chapters"][0]["topics"][0]["entries"])
                self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    load_plan(self.plan_path, inventory)

    def test_failed_inventory_cannot_be_reused(self):
        self.fetch()
        manifest = self.root / "briefing-sources.json"
        self.assertTrue(manifest.exists())
        with patch.object(fetch_articles.requests.Session, "get",
                          side_effect=fetch_articles.requests.ConnectionError), \
             contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.cli(fetch_articles, "--briefing", "--labels", "copilot",
                     "--from-date", START, "--to-date", END)
        self.assertFalse(manifest.exists())


if __name__ == "__main__":
    unittest.main()
