from django.core.management.base import BaseCommand
from catalog.tasks import sync_catalog_from_z9pay


class Command(BaseCommand):
    help = "Fetches available networks and data plans from Z9Pay API"

    def add_arguments(self, parser):
        parser.add_argument(
            "--markup",
            type=str,
            default="30.00",
            help="Default Naira markup added to new plans (default: 30.00)",
        )

    def handle(self, *args, **options):
        markup = options["markup"]
        self.stdout.write(f"Syncing networks and data plans from Z9Pay (default markup: ₦{markup})...")
        sync_catalog_from_z9pay(default_markup_naira=markup)
        self.stdout.write(self.style.SUCCESS("Z9Pay catalog sync completed!"))