from django.db import models


class Category(models.Model):
    """A broad group of hobbies, such as "Fiber arts". Managed in the admin."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Hobby(models.Model):
    """A specific craft inside a category, such as "Crochet" (the spec's "subcategory")."""

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="hobbies")
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category__display_order", "display_order", "name"]
        verbose_name_plural = "hobbies"
        constraints = [
            models.UniqueConstraint(fields=["category", "name"], name="unique_hobby_name_per_category"),
        ]

    def __str__(self):
        return self.name
