from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Craftbook's user account. It currently matches Django's built-in user, but
    having our own class from day one means we can add fields later without a
    painful database migration.
    """


class Profile(models.Model):
    """Public-facing details about a person. Created automatically for every user."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    display_name = models.CharField(max_length=80, blank=True)
    bio = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.user.get_username()


class Experience(models.TextChoices):
    NOT_STARTED = "not_started", "Not started yet"
    UNDER_6_MONTHS = "under_6m", "Less than 6 months"
    SIX_MONTHS_TO_2_YEARS = "6m_2y", "6 months to 2 years"
    TWO_TO_5_YEARS = "2y_5y", "2 to 5 years"
    FIVE_TO_10_YEARS = "5y_10y", "5 to 10 years"
    OVER_10_YEARS = "10y_plus", "More than 10 years"


class GuidanceLevel(models.TextChoices):
    YOUNG_PUNK = "young_punk", "Young Punk"
    SPRY_TREE = "spry_tree", "Spry Tree"
    PROFESSIONAL_GRANDMA = "pro_grandma", "Professional Grandma"


class UserHobby(models.Model):
    """
    One hobby a person follows, with their experience and preferred guidance
    for THAT hobby. Experience and guidance are deliberately independent:
    experience never decides guidance.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hobbies")
    hobby = models.ForeignKey("catalog.Hobby", on_delete=models.PROTECT, related_name="followers")
    experience = models.CharField(max_length=20, choices=Experience.choices, default=Experience.NOT_STARTED)
    guidance_level = models.CharField(max_length=20, choices=GuidanceLevel.choices, default=GuidanceLevel.SPRY_TREE)
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["hobby__name"]
        verbose_name_plural = "user hobbies"
        constraints = [
            models.UniqueConstraint(fields=["user", "hobby"], name="unique_hobby_per_user"),
        ]

    def __str__(self):
        return f"{self.user} - {self.hobby} ({self.get_guidance_level_display()})"
