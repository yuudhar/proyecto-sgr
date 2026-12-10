from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import User

from core.admin_mixins import SoftDeleteAdminMixin

from .models import UserProfile, UserRoleDelegation


class UserProfileInline(admin.StackedInline):

    model = UserProfile
    can_delete = False
    fk_name = "user"
    extra = 0
    exclude = ("mfa_secret",)
    readonly_fields = ("mfa_enabled_at",)
    autocomplete_fields = ("officer",)


class UserAdmin(DjangoUserAdmin):
    inlines = (*DjangoUserAdmin.inlines, UserProfileInline)
    list_display = (*DjangoUserAdmin.list_display, "get_delegation")

    @admin.display(description="Delegación")
    def get_delegation(self, obj):
        profile = getattr(obj, "profile", None)
        if profile and profile.officer_id:
            return profile.officer.delegation
        return "—"


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(UserProfile)
class UserProfileAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = ("user", "officer", "status", "mfa_enabled_at")
    exclude = ("mfa_secret",)
    readonly_fields = ("mfa_enabled_at",)
    actions = ("reset_mfa",)

    @admin.action(description="Restablecer la verificación en dos pasos (pedirá configurarla otra vez)")
    def reset_mfa(self, request, queryset):
        from core import mfa
        from core.audit import log_event

        done = 0
        for profile in queryset.select_related("user"):
            if mfa.deactivate(profile.user):
                log_event(request.user, "Verificación en dos pasos restablecida", profile.user, previous="App autenticadora")
                done += 1
        self.message_user(request, f"Verificación en dos pasos restablecida en {done} cuenta(s).")
    search_fields = ("user__username", "officer__name")
    list_filter = ("status",)
    list_select_related = ("user", "officer")
    autocomplete_fields = ("officer",)


@admin.register(UserRoleDelegation)
class UserRoleDelegationAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):

    list_display = ("user", "role", "delegation")
    search_fields = ("user__username", "role__name", "delegation__name")
    list_filter = ("role", "delegation")
    list_select_related = ("user", "role", "delegation")
