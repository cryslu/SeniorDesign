import json
from html.parser import HTMLParser
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.current_link = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.current_link = [dict(attrs).get("href"), ""]

    def handle_data(self, data):
        if self.current_link is not None:
            self.current_link[1] += data

    def handle_endtag(self, tag):
        if tag == "a" and self.current_link is not None:
            self.links.append(tuple(self.current_link))
            self.current_link = None


class TechnicalListTests(unittest.TestCase):
    def test_technical_links_point_to_category_list(self):
        for filename in ("index.html", "questions-list.html", "practice.html", "technical-list.html"):
            with self.subTest(page=filename):
                parser = LinkParser()
                parser.feed((ROOT / "frontend" / filename).read_text())
                links = [href for href, text in parser.links if "Technical Questions" in text]
                self.assertEqual(len(links), 2 if filename == "index.html" else 1)
                self.assertTrue(all(href == "/technical-list.html" for href in links))

    def test_technical_categories_are_present(self):
        page = (ROOT / "frontend" / "technical-list.html").read_text()
        for category in (
            "Orchard/culinary program",
            "Composting/pesticide certifications",
            "Welding",
            "Manufacturing",
            "Trades",
        ):
            with self.subTest(category=category):
                self.assertIn(category, page)

    def test_category_links_match_valid_question_bank(self):
        categories = json.loads((ROOT / "questions" / "technical-questions.json").read_text())
        parser = LinkParser()
        parser.feed((ROOT / "frontend" / "technical-list.html").read_text())
        category_links = {
            href.removeprefix("/technical-questions.html?category=")
            for href, _ in parser.links
            if href and href.startswith("/technical-questions.html?category=")
        }
        self.assertEqual(category_links, {category["id"] for category in categories})
        self.assertEqual(len(categories), len(category_links))
        for category in categories:
            with self.subTest(category=category["id"]):
                self.assertTrue(category["name"])
                self.assertTrue(category["questions"])
                for question in category["questions"]:
                    self.assertTrue(question["question"])
                    self.assertEqual(len(question["choices"]), 4)
                    self.assertTrue(all(question["choices"]))
                    self.assertIn(question["correct_answer"], range(4))


class BehavioralQuestionsStructureTests(unittest.TestCase):
    def test_behavioral_questions_structure(self):
        questions = json.loads(
            (ROOT / "questions" / "questions.json").read_text()
        )

        self.assertTrue(questions)
        self.assertEqual(len(questions), len({question["id"] for question in questions}))

        for question in questions:
            with self.subTest(question_id=question["id"]):
                self.assertIsInstance(question["id"], int)
                self.assertTrue(question["category"])
                self.assertTrue(question["competency"])
                self.assertTrue(question["question"])
                self.assertIn(question["difficulty"], {"easy", "medium", "hard"})
                self.assertTrue(question["follow_ups"])
                self.assertTrue(question["evaluation_criteria"])
                self.assertTrue(
                    (ROOT / "questions" / question["audio_file"]).is_file()
                )
