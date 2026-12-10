from django.contrib import admin

from .models import Category, Hobby


class HobbyInline(admin.TabularInline):
    model = Hobby
    extra = 0
    prepopulated_fields = {"slug": ["name"]}
    fields = ["name", "slug", "display_order", "is_active"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "display_order", "is_active"]
    list_editable = ["display_order", "is_active"]
    prepopulated_fields = {"slug": ["name"]}
    search_fields = ["name"]
    inlines = [HobbyInline]


@admin.register(Hobby)
class HobbyAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "display_order", "is_active"]
    list_filter = ["category", "is_active"]
    list_editable = ["display_order", "is_active"]
    prepopulated_fields = {"slug": ["name"]}
    search_fields = ["name", "category__name"]
