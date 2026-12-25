from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Document


@receiver(post_delete, sender=Document)
def supprimer_fichier(sender, instance, **kwargs):
    """Supprimer un dossier supprime aussi ses fichiers, y compris en suppression groupée."""
    if instance.fichier:
        instance.fichier.delete(save=False)
