from datetime import date
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from .models import Brand, Categorie


class FiltruProduseForm(forms.Form):
    model = forms.CharField(
        required=False,
        label="Model",
        widget=forms.TextInput(attrs={"placeholder": "Caută după model..."}),
    )
    pret_min = forms.DecimalField(
        required=False,
        label="Preț minim (lei)",
        decimal_places=2,
        error_messages={"invalid": "Introduceți un preț minim numeric valid."},
        widget=forms.NumberInput(attrs={"step": "1", "placeholder": "Min"}),
    )
    pret_max = forms.DecimalField(
        required=False,
        label="Preț maxim (lei)",
        decimal_places=2,
        error_messages={"invalid": "Introduceți un preț maxim numeric valid."},
        widget=forms.NumberInput(attrs={"step": "1", "placeholder": "Max"}),
    )
    reducere_min = forms.IntegerField(
        required=False,
        label="Reducere minimă (%)",
        error_messages={"invalid": "Reducerea minimă trebuie să fie un număr întreg."},
        widget=forms.NumberInput(attrs={"placeholder": "0"}),
    )
    stoc_min = forms.IntegerField(
        required=False,
        label="Stoc minim",
        error_messages={"invalid": "Stocul minim trebuie să fie un număr întreg."},
        widget=forms.NumberInput(attrs={"placeholder": "0"}),
    )
    data_adaugare = forms.DateField(
        required=False,
        label="Adăugate începând cu",
        error_messages={"invalid": "Selectați o dată validă."},
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    in_showroom = forms.ChoiceField(
        required=False,
        label="Disponibilitate showroom",
        choices=[
            ("", "Toate"),
            ("da", "În showroom"),
            ("nu", "Doar online"),
        ],
    )
    taguri_filtru = forms.CharField(
        required=False,
        label="Taguri (separate prin virgulă)",
        widget=forms.TextInput(attrs={"placeholder": "Ex: wireless, anc"}),
    )
    brand = forms.ChoiceField(
        required=False,
        label="Brand",
        choices=[],
    )
    categorie = forms.ChoiceField(
        required=False,
        label="Categorie",
        choices=[],
    )
    nr_pe_pagina = forms.ChoiceField(
        required=False,
        label="Produse pe pagină",
        initial=str(settings.PROD_PER_PAG),
        choices=[("6", "6"), ("12", "12"), ("18", "18")],
    )
    nr_coloane = forms.ChoiceField(
        required=False,
        label="Coloane afișare",
        initial="3",
        choices=[("1", "1 coloană"), ("2", "2 coloane"), ("3", "3 coloane")],
    )

    def __init__(self, *args, categorie_fixa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.categorie_fixa = categorie_fixa

        self.fields["brand"].choices = [("", "Toate brandurile")] + [
            (str(b.id), b.nume) for b in Brand.objects.order_by("nume")
        ]
        self.fields["categorie"].choices = [("", "Toate categoriile")] + [
            (str(c.id), c.nume) for c in Categorie.objects.order_by("nume")
        ]
        self.fields["data_adaugare"].widget.attrs["max"] = date.today().isoformat()

        if categorie_fixa is not None:
            self.fields["categorie"].initial = str(categorie_fixa.id)
            self.fields["categorie"].widget = forms.HiddenInput(
                attrs={"readonly": "readonly"}
            )
            self.fields["categorie"].error_messages["invalid_choice"] = (
                "Nu aveți voie să modificați categoria pe pagina acestei categorii!"
            )

    def clean_model(self):
        val = (self.cleaned_data.get("model") or "").strip()
        if val and len(val) < 2:
            raise ValidationError("Introduceți cel puțin 2 caractere pentru căutarea după model.")
        return val

    def clean_pret_min(self):
        val = self.cleaned_data.get("pret_min")
        if val is not None and val < 0:
            raise ValidationError("Prețul minim nu poate fi negativ.")
        return val

    def clean_pret_max(self):
        val = self.cleaned_data.get("pret_max")
        if val is not None and val < 0:
            raise ValidationError("Prețul maxim nu poate fi negativ.")
        return val

    def clean_reducere_min(self):
        val = self.cleaned_data.get("reducere_min")
        if val is not None and (val < 0 or val > 100):
            raise ValidationError("Reducerea minimă trebuie să fie între 0 și 100%.")
        return val

    def clean_stoc_min(self):
        val = self.cleaned_data.get("stoc_min")
        if val is not None and val < 0:
            raise ValidationError("Stocul minim nu poate fi negativ.")
        return val

    def clean_data_adaugare(self):
        val = self.cleaned_data.get("data_adaugare")
        if val is not None and val > date.today():
            raise ValidationError("Data selectată nu poate fi în viitor.")
        return val

    def clean_categorie(self):
        val = self.cleaned_data.get("categorie")
        if self.categorie_fixa is not None:
            if val not in ("", None, str(self.categorie_fixa.id)):
                raise ValidationError("Nu aveți voie să modificați categoria pe pagina acestei categorii!")
            return str(self.categorie_fixa.id)
        return val

    def clean(self):
        cleaned_data = super().clean()
        pret_min = cleaned_data.get("pret_min")
        pret_max = cleaned_data.get("pret_max")

        if pret_min is not None and pret_max is not None and pret_min > pret_max:
            raise ValidationError("Prețul minim nu poate fi mai mare decât prețul maxim.")

        return cleaned_data
