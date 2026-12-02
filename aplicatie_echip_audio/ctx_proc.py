from .models import Categorie, Produs


def date_firma(request):
    return {
        "nume_firma": "Audino",
        "an_infiintare": 2016,
        "tel": "0712345678",
        "adresa": "Str. Panseluței 28, Sector 1, București, România",
        "email": "info@audino.ro",
        "facebook": "https://www.facebook.com/"
    }


def categorii_meniu(request):
    """Returnează doar categoriile care au cel puțin un produs asociat."""
    iduri_categorii = Produs.objects.values_list("categorie_id", flat=True).distinct()
    categorii = Categorie.objects.filter(id__in=iduri_categorii).order_by("nume")
    return {"categorii_meniu": categorii}