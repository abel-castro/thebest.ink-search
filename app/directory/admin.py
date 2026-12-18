from django.contrib import admin

from directory.models import Business, Category, Place, Professional, VisibilityStatus


class ProfessionalInline(admin.TabularInline):
    model = Professional
    fields = ["first_name", "last_name", "email", "instagram", "visibility_status"]
    extra = 0
    show_change_link = True


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "business_type",
        "country_code",
        "visibility_status",
        "website",
    ]
    list_filter = ["business_type", "visibility_status", "country_code"]
    search_fields = ["name", "address", "website"]
    readonly_fields = ["provider_type", "provider_id", "created_at", "updated_at"]
    inlines = [ProfessionalInline]
    actions = ["mark_listed", "mark_opted_out"]

    @admin.action(description="Show in the API (listed)")
    def mark_listed(self, request, queryset):
        queryset.update(visibility_status=VisibilityStatus.LISTED)

    @admin.action(description="Remove and never discover again (opted out)")
    def mark_opted_out(self, request, queryset):
        queryset.update(visibility_status=VisibilityStatus.OPTED_OUT)


@admin.register(Professional)
class ProfessionalAdmin(admin.ModelAdmin):
    list_display = ["full_name", "business", "visibility_status", "active_since"]
    list_filter = ["visibility_status", "business__business_type"]
    search_fields = ["first_name", "last_name", "business__name"]
    filter_horizontal = ["categories"]
    autocomplete_fields = ["business"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "business_type", "slug"]
    list_filter = ["business_type"]
    search_fields = ["name"]


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ["name", "country_code", "is_featured"]
    search_fields = ["name"]
