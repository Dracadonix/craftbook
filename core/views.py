from django.conf import settings
from django.db.models import Prefetch
from django.http import Http404
from django.shortcuts import render

from catalog.models import Category, Hobby


def home(request):
    """Landing page: what Craftbook is, plus the hobbies it covers."""
    categories = Category.objects.filter(is_active=True).prefetch_related(
        Prefetch("hobbies", queryset=Hobby.objects.filter(is_active=True))
    )
    return render(request, "core/home.html", {"categories": categories})


def style_guide(request):
    """A page showing every design-system piece, for building and checking the look.
    Only available while developing locally."""
    if not settings.DEBUG:
        raise Http404
    return render(request, "core/style_guide.html")
