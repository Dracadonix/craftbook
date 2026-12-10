from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("style-guide/", views.style_guide, name="style_guide"),
]
