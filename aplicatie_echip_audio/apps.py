from django.apps import AppConfig


class AplicatieEchipAudioConfig(AppConfig):
    name = 'aplicatie_echip_audio'

    def ready(self):
        from . import signals
        return super().ready()