from django.test import TestCase

from catalog.models import Category, Hobby


class SeedDataTests(TestCase):
    def test_starting_categories_exist_in_order(self):
        self.assertEqual(
            list(Category.objects.values_list("name", flat=True)),
            ["Fiber arts", "Cooking and baking", "Building and making", "Models and construction", "Other crafts"],
        )

    def test_starting_hobbies_exist(self):
        self.assertEqual(Hobby.objects.count(), 26)
        self.assertEqual(Hobby.objects.get(slug="lego-mocs").category.name, "Models and construction")
        self.assertEqual(Hobby.objects.get(slug="cross-stitch").category.name, "Fiber arts")

    def test_admins_can_add_categories_and_hobbies_as_data(self):
        category = Category.objects.create(name="Outdoor crafts", slug="outdoor-crafts")
        Hobby.objects.create(category=category, name="Whittling", slug="whittling")
        self.assertEqual(category.hobbies.count(), 1)
