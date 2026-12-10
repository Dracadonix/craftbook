from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Profile, User, UserHobby


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False


class UserHobbyInline(admin.TabularInline):
    model = UserHobby
    extra = 0
    autocomplete_fields = ["hobby"]


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline, UserHobbyInline]


@admin.register(UserHobby)
class UserHobbyAdmin(admin.ModelAdmin):
    list_display = ["user", "hobby", "experience", "guidance_level", "updated_at"]
    list_filter = ["guidance_level", "experience", "hobby__category"]
    search_fields = ["user__username", "hobby__name"]
    autocomplete_fields = ["user", "hobby"]
