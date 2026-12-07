from django.apps import AppConfig


class TuniSovereignCoreConfig(AppConfig):
    name = "tunisovereign_core"

    def ready(self):
        from . import pharma_webhooks  # noqa: F401  (registers signals)
