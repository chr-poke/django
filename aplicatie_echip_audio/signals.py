from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Produs

@receiver(post_save, sender=Produs)
def log_salvare_produs(sender, instance, created, **kwargs):
    if created:
        print(f"S-a adaugat produsul {instance}.")
    else:
        print(f"S-a modificat produsul {instance}.")