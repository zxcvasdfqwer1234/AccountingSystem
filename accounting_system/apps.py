from django.apps import AppConfig

class AccountingSystemConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounting_system'

    def ready(self):
        import accounting_system.signals
        import accounting_system.models