from django.contrib import admin

from .models import Candidature, Evenement


class EvenementInline(admin.TabularInline):
    model = Evenement
    extra = 0
    readonly_fields = ["statut", "note", "auteur", "date"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Candidature)
class CandidatureAdmin(admin.ModelAdmin):
    """Correction et suppression de dossiers ; le traitement courant se fait dans l'espace équipe."""

    list_display = ["numero", "nom", "prenom", "email", "cycle", "statut", "cree_le"]
    list_filter = ["statut", "cycle", "niveau"]
    search_fields = ["numero", "nom", "prenom", "email"]
    readonly_fields = ["numero", "statut", "cree_le"]
    inlines = [EvenementInline]
