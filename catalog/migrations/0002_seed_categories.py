"""
Adds the starting categories and hobbies from the project spec.
Administrators can add, rename, hide or reorder them later in the admin.
"""
from django.db import migrations
from django.utils.text import slugify

STARTING_CATEGORIES = [
    ("Fiber arts", ["Crochet", "Knitting", "Embroidery", "Cross-stitch", "Sewing", "Weaving"]),
    ("Cooking and baking", ["Cooking", "Baking", "Breadmaking", "Cake decorating", "Food preservation"]),
    ("Building and making", ["Woodworking", "DIY", "Electronics", "Miniatures", "Jewelry"]),
    ("Models and construction", ["LEGO", "LEGO MOCs", "Scale models", "Model kits", "Dioramas"]),
    ("Other crafts", ["Pottery", "Ceramics", "Painting", "Drawing", "Paper crafts"]),
]


def seed(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    Hobby = apps.get_model("catalog", "Hobby")
    for cat_order, (cat_name, hobbies) in enumerate(STARTING_CATEGORIES):
        category, _ = Category.objects.get_or_create(
            slug=slugify(cat_name), defaults={"name": cat_name, "display_order": cat_order}
        )
        for hobby_order, hobby_name in enumerate(hobbies):
            Hobby.objects.get_or_create(
                slug=slugify(hobby_name),
                defaults={"name": hobby_name, "category": category, "display_order": hobby_order},
            )


def unseed(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    Hobby = apps.get_model("catalog", "Hobby")
    names = [name for _, hobbies in STARTING_CATEGORIES for name in hobbies]
    Hobby.objects.filter(slug__in=[slugify(n) for n in names]).delete()
    Category.objects.filter(slug__in=[slugify(c) for c, _ in STARTING_CATEGORIES]).delete()


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
