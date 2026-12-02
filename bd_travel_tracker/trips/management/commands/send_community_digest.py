from django.core.management.base import BaseCommand

from trips.community_extras import send_weekly_digest


class Command(BaseCommand):
    help = "Email this week's top community posts to members who opted in."

    def add_arguments(self, parser):
        parser.add_argument("--base-url", required=True, help="Site URL used in email links, e.g. https://example.com")
        parser.add_argument("--dry-run", action="store_true", help="Count recipients without sending.")

    def handle(self, *args, **options):
        sent = send_weekly_digest(options["base_url"], dry_run=options["dry_run"])
        self.stdout.write(self.style.SUCCESS(f"Digest {'would go' if options['dry_run'] else 'sent'} to {sent} member(s)."))
