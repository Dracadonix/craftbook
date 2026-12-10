import unittest

from scraper import jsonld
from tests.helpers import fixture


class JsonLdTests(unittest.TestCase):
    def test_reads_howto_from_graph_and_ignores_bad_json(self):
        objects = jsonld.find_objects(fixture("jsonld_page.html"))
        project = jsonld.best_project(objects)
        fields = jsonld.fields_from_object(project)
        self.assertEqual(fields["title"], "Granny Square Coaster")
        self.assertEqual(fields["creator"], {"name": "Sam Example", "url": "https://example.com/sam"})
        self.assertEqual(fields["estimated_time"], "1 h 30 min")
        self.assertEqual(fields["materials"], ["Cotton yarn"])
        self.assertEqual(fields["tools"], ["4 mm hook"])
        self.assertEqual(fields["tags"], ["crochet", "coaster", "beginner"])
        self.assertEqual(fields["image_url"], "https://example.com/img/coaster.jpg")
        self.assertEqual(fields["project_type"], "how-to")
        self.assertNotIn("SECRET STEP", str(fields))  # step text is never kept

    def test_page_without_data(self):
        self.assertIsNone(jsonld.best_project(jsonld.find_objects("<html><body>hi</body></html>")))

    def test_durations(self):
        self.assertEqual(jsonld.iso_duration_to_text("PT45M"), "45 min")
        self.assertEqual(jsonld.iso_duration_to_text("P1DT2H"), "26 h")
        self.assertEqual(jsonld.iso_duration_to_text("about an hour"), "about an hour")
