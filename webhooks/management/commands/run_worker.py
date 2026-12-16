import time

from django.core.management.base import BaseCommand

from webhooks.worker import process_one


class Command(BaseCommand):
    help = "Deliver pending webhook events, retrying failures with backoff."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Process due events, then stop.")

    def handle(self, *args, **options):
        while True:
            event = process_one()
            if event is not None:
                self.stdout.write(f"{event.event_id}: {event.status} (attempt {event.attempts})")
            elif options["once"]:
                return
            else:
                time.sleep(1)