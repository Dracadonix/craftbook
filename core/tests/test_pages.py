from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Hobby


class HomePageTests(TestCase):
    def test_home_page_loads_and_lists_hobbies(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fiber arts")
        self.assertContains(response, "Crochet")

    def test_hidden_hobbies_are_not_listed(self):
        Hobby.objects.filter(slug="crochet").update(is_active=False)
        response = self.client.get(reverse("core:home"))
        self.assertNotContains(response, ">Crochet<")

    def test_page_has_mobile_viewport_and_skip_link(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, 'name="viewport"')
        self.assertContains(response, 'href="#main"')
        self.assertContains(response, 'aria-controls="site-nav"')

    def test_admin_link_only_shown_to_staff(self):
        self.assertNotContains(self.client.get(reverse("core:home")), reverse("admin:index"))
        staff = get_user_model().objects.create_user("staff", password="a-long-test-password", is_staff=True)
        self.client.force_login(staff)
        self.assertContains(self.client.get(reverse("core:home")), reverse("admin:index"))


class StyleGuideTests(TestCase):
    @override_settings(DEBUG=True)
    def test_style_guide_available_while_developing(self):
        self.assertEqual(self.client.get(reverse("core:style_guide")).status_code, 200)

    @override_settings(DEBUG=False)
    def test_style_guide_hidden_in_production(self):
        self.assertEqual(self.client.get(reverse("core:style_guide")).status_code, 404)


class AdminTests(TestCase):
    def test_admin_requires_login(self):
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 302)

    def test_superuser_can_open_category_and_hobby_admin(self):
        admin = get_user_model().objects.create_superuser("admin", "admin@example.com", "a-long-test-password")
        self.client.force_login(admin)
        for name in ["catalog_category_changelist", "catalog_hobby_changelist", "accounts_user_changelist", "accounts_userhobby_changelist"]:
            self.assertEqual(self.client.get(reverse(f"admin:{name}")).status_code, 200, name)
