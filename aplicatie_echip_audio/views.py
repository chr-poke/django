from django.shortcuts import render
from django.http import HttpResponse
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from . import middleware as mw
from .models import Categorie, Produs
import re
import random

def index(request):
    # trimite_email()
    return render(request, "aplicatie_echip_audio/index.html")
    
def wip(request):
    messages.warning(request, "Această secțiune este momentan în lucru.")
    return render(request, "aplicatie_echip_audio/in_lucru.html")

def info(request):
    param_data = request.param.get('data')
    messages.debug(request, f'parametru_data = "{param_data}"')
    return render(request, "aplicatie_echip_audio/info.html", {
        "data": mw.Accesare.calculeaza_data(request, param_data)
    })
    
def intro(request):
    return render(request, "aplicatie_echip_audio/intro.html")

def log(request):    
    cereri = mw.Accesare.lista_cereri(request)
    ult = None
    total = mw.Accesare.nr_cereri(request)
    sect = []
    iduri = []
    nr_param = len(mw.Accesare.lista_parametri(request))
    lista_param = ", ".join(list(a for (a, b) in mw.Accesare.lista_parametri(request)))
    table_headers = []
    
    acc_min = None
    acc_max = None
    p_min = None
    p_max = None
    pag_acc = dict((c[1], 0) for c in cereri)
    for c in cereri:
        pag_acc[c[1]] += 1
    for p in pag_acc:
        if acc_min is None or pag_acc[p] < acc_min:
            p_min, acc_min = p, pag_acc[p]
        if acc_max is None or pag_acc[p] > acc_max:
            p_max, acc_max = p, pag_acc[p]
    
    p_ult = None
    p_iduri = None
    for elem in mw.Accesare.lista_parametri(request):
        if elem[0] == "ultimele":
            p_ult = elem
        if elem[0] == "iduri":
            p_iduri = elem
            
    if p_ult is not None:
        ult = re.search(r'\d+', p_ult[1])
        if ult is None:
            sect.append("err_ult")
            messages.error(request, "Parametrul 'ultimele' acceptă doar valori numerice întregi.")
        else:
            ult = int(ult.group())
            if ult > total:
                messages.warning(request, f"Există doar {total} accesări față de {ult} accesări cerute.")
            cereri = [c for c in cereri[(total - ult):total]]
            sect.append("ultimele")
                
    if p_iduri is not None:
        iduri = list(map(int, p_iduri[1].split(',')))
        if ("dubluri", "True") not in mw.Accesare.lista_parametri(request):
            aux = iduri
            iduri = []
            for id in aux:
                if id not in iduri:
                    iduri.append(id)
        aux = []
        cereri_og = mw.Accesare.lista_cereri(request)
        for id in iduri:
            if id <= total and cereri_og[id - 1] in cereri:
                aux.append(cereri_og[id - 1])
        cereri = aux
            
    if ("accesari", "nr") in mw.Accesare.lista_parametri(request):
        sect.append("acc_nr")
    
    data = [c[2].split(",") for c in cereri]
    if ("accesari", "detalii") in mw.Accesare.lista_parametri(request):
        sect.append("acc_detalii")
    
    if ("tabel", "tot") in mw.Accesare.lista_parametri(request):
        sect.append("tabel")
        table_headers = ["url", "pagina", "data", "param", "id", "ip"]
    else:    
        p_tabel = None
        for elem in mw.Accesare.lista_parametri(request):
            if elem[0] == "tabel":
                p_tabel = elem
        if p_tabel is not None:
            sect.append("tabel")
            for th in p_tabel[1].split(","):
                table_headers.append(th)
    
    messages.debug(request, f"{p_min} și {p_max} sunt paginile cu cele mai puține, respectiv cele mai multe accesări.")
    return render(request, "aplicatie_echip_audio/cereri.html", {
        "lista_cereri": cereri,
        "sect": sect,
        "ult": ult,
        "total": total,
        "data": data,
        "nr_param": nr_param,
        "lista_param": lista_param,
        "table_headers": table_headers,
    })

def accesare(request, id):
    cereri = mw.Accesare.lista_cereri(request)
    nr_id = int(id)
    
    if nr_id >= 1 and nr_id <= len(cereri):
        messages.success(request, f"Detaliile accesării {nr_id} au fost încărcate cu succes.")
        return render(request, "aplicatie_echip_audio/accesare.html", {
            "cerere": cereri[nr_id - 1],
            "id": nr_id,
            "err": None
        })
    else:
        messages.error(request, f"Accesarea cu ID-ul {nr_id} nu există.")
        return render(request, "aplicatie_echip_audio/accesare.html", {
            "err": "nu exista"
        })

COLOANE_SORTARE = {
    "pret": ("pret", "Preț"),
    "model": ("model", "Model"),
    "brand": ("brand__nume", "Brand"),
    "stoc": ("stoc", "Stoc"),
    "reducere": ("reducere", "Reducere"),
}

def _construieste_querystring(taguri=None, coloana="", sort="", pagina=None):
    parti = []
    if coloana and sort:
        parti.append(f"coloana={coloana}")
        parti.append(f"sort={sort}")
    if taguri:
        for t in taguri:
            parti.append(f"tag={t}")
    if pagina is not None:
        parti.append(f"pagina={pagina}")
    return "?" + "&".join(parti) if parti else ""


def _pregateste_pagina_produse(request, produse_qs, categorie=None):
    taguri_active = []
    for t in request.GET.getlist("tag"):
        t_clean = t.strip().lower()
        if t_clean and t_clean not in taguri_active:
            taguri_active.append(t_clean)

    if taguri_active:
        produse_qs = produse_qs.filter(taguri__contains=taguri_active)

    coloana = request.GET.get("coloana")
    sort = request.GET.get("sort")
    coloana_activa = ""
    sort_activ = ""
    eroare_sortare = None

    if coloana or sort:
        coloana_candidata = coloana or "pret"
        sort_candidat = sort or "a"

        if coloana_candidata not in COLOANE_SORTARE:
            eroare_sortare = "Coloană de sortare invalidă."
            messages.error(request, eroare_sortare)
        elif sort_candidat not in ("a", "d"):
            eroare_sortare = "Parametrul de sortare trebuie să fie 'a' (ascendent) sau 'd' (descendent)."
            messages.error(request, eroare_sortare)
        else:
            coloana_activa = coloana_candidata
            sort_activ = sort_candidat
            camp_db = COLOANE_SORTARE[coloana_activa][0]
            if sort_activ == "d":
                camp_db = f"-{camp_db}"
            produse_qs = produse_qs.order_by(camp_db)
            directie = "ascendent" if sort_activ == "a" else "descendent"
            messages.success(
                request,
                f"Produsele au fost sortate {directie} după {COLOANE_SORTARE[coloana_activa][1]}."
            )

    linkuri_sortare = []
    for cheie, (_, eticheta) in COLOANE_SORTARE.items():
        linkuri_sortare.append({
            "cheie": cheie,
            "eticheta": eticheta,
            "url_asc": _construieste_querystring(taguri_active, cheie, "a"),
            "url_desc": _construieste_querystring(taguri_active, cheie, "d"),
            "activ_asc": coloana_activa == cheie and sort_activ == "a",
            "activ_desc": coloana_activa == cheie and sort_activ == "d",
        })

    paginator = Paginator(produse_qs, settings.PROD_PER_PAG)
    nr_pagina = request.GET.get("pagina", 1)
    eroare_paginare = None

    if taguri_active:
        if paginator.count > 0:
            messages.success(
                request,
                f"Filtrare aplicată! {paginator.count} produs(e) pentru tagurile: {', '.join(taguri_active)}."
            )
        else:
            messages.warning(request, "Nu există produse care să conțină toate tagurile selectate.")

    try:
        ob_pagina = paginator.page(nr_pagina)
    except PageNotAnInteger:
        ob_pagina = None
        eroare_paginare = "Numărul paginii trebuie să fie un întreg valid."
        messages.error(request, eroare_paginare)
    except EmptyPage:
        ob_pagina = None
        eroare_paginare = "Nu există produse pe această pagină."
        messages.error(request, eroare_paginare)

    butoane_taguri_active = [
        {
            "nume": t,
            "url": _construieste_querystring(
                [x for x in taguri_active if x != t],
                coloana_activa,
                sort_activ,
            ) or request.path,
        }
        for t in taguri_active
    ]

    if ob_pagina is not None:
        for prod in ob_pagina.object_list:
            taguri_linkuri = []
            for t in prod.taguri:
                este_activ = t in taguri_active
                if este_activ:
                    taguri_noi = [x for x in taguri_active if x != t]
                else:
                    taguri_noi = taguri_active + [t]
                url_tag = _construieste_querystring(taguri_noi, coloana_activa, sort_activ) or request.path
                taguri_linkuri.append((t, url_tag, este_activ))
            prod.taguri_linkuri = taguri_linkuri

    url_pagina_anterioara = (
        _construieste_querystring(taguri_active, coloana_activa, sort_activ, ob_pagina.previous_page_number())
        if ob_pagina and ob_pagina.has_previous()
        else ""
    )
    url_pagina_urmatoare = (
        _construieste_querystring(taguri_active, coloana_activa, sort_activ, ob_pagina.next_page_number())
        if ob_pagina and ob_pagina.has_next()
        else ""
    )

    return render(request, "aplicatie_echip_audio/produse.html", {
        "categorie": categorie,
        "pagina": ob_pagina,
        "linkuri_sortare": linkuri_sortare,
        "coloana_activa": coloana_activa,
        "sort_activ": sort_activ,
        "eroare_sortare": eroare_sortare,
        "eroare_paginare": eroare_paginare,
        "taguri_active": taguri_active,
        "butoane_taguri_active": butoane_taguri_active,
        "url_pagina_anterioara": url_pagina_anterioara,
        "url_pagina_urmatoare": url_pagina_urmatoare,
    })


def lista_produse(request):
    produse = Produs.objects.select_related("brand", "categorie").all()
    return _pregateste_pagina_produse(request, produse)


def pagina_categorie(request, nume_categorie):
    try:
        categorie = Categorie.objects.get(nume=nume_categorie)
    except Categorie.DoesNotExist:
        messages.error(request, f"Categoria '{nume_categorie}' nu există.")
        return render(
            request,
            "aplicatie_echip_audio/eroare_categorie.html",
            {"nume_cerut": nume_categorie}
        )

    messages.info(
        request,
        f"Toate aceste produse beneficiază de {categorie.garantie_standard} luni garanție standard."
    )
    produse = Produs.objects.select_related("brand", "categorie").filter(categorie=categorie)
    return _pregateste_pagina_produse(request, produse, categorie=categorie)

def produs(request, id):
    try:
        produs = (
            Produs.objects
            .select_related("brand", "categorie")
            .prefetch_related(
                "servicii",
                "variante_culoare",
                "articole",
            )
            .get(id=id)
        )
    except Produs.DoesNotExist:
        messages.error(request, f"Produsul cu ID-ul {id} nu există.")
        return render(
            request,
            "aplicatie_echip_audio/eroare_produs.html",
            {"id_cerut": id}
        )

    pret_redus = produs.pret_redus
    messages.info(
        request,
        f"Acest produs beneficiază de {produs.categorie.garantie_standard} luni garanție standard."
    )

    iduri_candidate = list(
        Produs.objects
        .filter(categorie=produs.categorie)
        .exclude(id=produs.id)
        .values_list("id", flat=True)
        .distinct()
    )

    k = settings.NR_PRODUSE_SIMILARE
    iduri_selectate = random.sample(iduri_candidate, min(len(iduri_candidate), k))

    produse_similare = list(
        Produs.objects
        .filter(id__in=iduri_selectate)
        .select_related("brand")
    )
    random.shuffle(produse_similare)

    return render(request, "aplicatie_echip_audio/produs.html", {
        "produs": produs,
        "pret_redus": pret_redus,
        "produse_similare": produse_similare,
    })

from django.core.mail import send_mail

def trimite_email():
    send_mail(
        subject='Salutare!',
        message='Salut. Ce mai faci?',
        html_message='<h1>Salut</h1><p>Ce mai faci?</p>',
        from_email='audino.echip.audio@gmail.com',
        recipient_list=['audino.echip.audio@gmail.com'],
        fail_silently=False,
    )

# import os
# os.add_dll_directory(r"C:\Program Files\GTK3-Runtime Win64")
# from weasyprint import HTML
# from django.template.loader import render_to_string
# from django.http import HttpResponse
# 
# def fisier_pdf(vect_ids):
#     try:
#         cod_html = render_to_string("aplicatie_echip_audio/test.html")
#         html = HTML(string=cod_html)
#         print(cod_html)
#         html.write_pdf("temp.pdf")
#     except Exception as e:
#         print(f"Eroare: {e}")
#         
#     return HttpResponse("ceva"