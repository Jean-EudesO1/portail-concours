from django.core.management.base import BaseCommand

from candidatures.demo import purger


class Command(BaseCommand):
    help = "Efface les dossiers de démonstration de plus de 24 heures."

    def handle(self, *args, **options):
        total, _ = purger()
        self.stdout.write(f"{total} enregistrement(s) effacé(s).")
