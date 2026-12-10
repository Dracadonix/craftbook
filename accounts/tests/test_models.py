from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase

from accounts.models import Experience, GuidanceLevel, Profile, UserHobby
from catalog.models import Hobby


class UserAndProfileTests(TestCase):
    def test_custom_user_model_is_used(self):
        self.assertEqual(get_user_model()._meta.label, "accounts.User")

    def test_profile_is_created_for_new_user(self):
        user = get_user_model().objects.create_user("maker", password="a-long-test-password")
        self.assertTrue(Profile.objects.filter(user=user).exists())

    def test_password_is_hashed(self):
        user = get_user_model().objects.create_user("maker", password="a-long-test-password")
        self.assertNotEqual(user.password, "a-long-test-password")
        self.assertTrue(user.check_password("a-long-test-password"))


class UserHobbyTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("maker", password="a-long-test-password")
        self.knitting = Hobby.objects.get(slug="knitting")
        self.woodworking = Hobby.objects.get(slug="woodworking")

    def test_guidance_and_experience_are_stored_separately_per_hobby(self):
        """Someone can be a Professional Grandma at knitting and a Young Punk at woodworking."""
        UserHobby.objects.create(
            user=self.user,
            hobby=self.knitting,
            experience=Experience.OVER_10_YEARS,
            guidance_level=GuidanceLevel.PROFESSIONAL_GRANDMA,
        )
        UserHobby.objects.create(
            user=self.user,
            hobby=self.woodworking,
            experience=Experience.NOT_STARTED,
            guidance_level=GuidanceLevel.YOUNG_PUNK,
        )
        levels = dict(self.user.hobbies.values_list("hobby__slug", "guidance_level"))
        self.assertEqual(levels, {"knitting": "pro_grandma", "woodworking": "young_punk"})

    def test_experience_does_not_decide_guidance(self):
        """A decade of experience with beginner-style guidance is allowed."""
        hobby = UserHobby.objects.create(
            user=self.user,
            hobby=self.knitting,
            experience=Experience.OVER_10_YEARS,
            guidance_level=GuidanceLevel.YOUNG_PUNK,
        )
        hobby.full_clean()
        self.assertEqual(hobby.guidance_level, GuidanceLevel.YOUNG_PUNK)

    def test_a_hobby_can_only_be_added_once_per_user(self):
        UserHobby.objects.create(user=self.user, hobby=self.knitting)
        with self.assertRaises(IntegrityError):
            UserHobby.objects.create(user=self.user, hobby=self.knitting)

    def test_two_users_can_follow_the_same_hobby(self):
        other = get_user_model().objects.create_user("other", password="a-long-test-password")
        UserHobby.objects.create(user=self.user, hobby=self.knitting)
        UserHobby.objects.create(user=other, hobby=self.knitting)
        self.assertEqual(self.knitting.followers.count(), 2)
