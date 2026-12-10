from django.conf import settings
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Craftbook admin"
admin.site.site_title = "Craftbook admin"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
]

if settings.DEBUG:
    from django.conf.urls.static import static

    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
