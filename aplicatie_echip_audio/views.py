from django.shortcuts import render
from django.http import HttpResponse, QueryDict
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from . import middleware as mw
from .forms import FiltruProduseForm
from .models import Categorie, Produs
from datetime import date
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

def _url_din_querydict(qd, cale):
    encoded = qd.urlencode()
    return f"{cale}?{encoded}" if encoded else cale


def _pregateste_pagina_produse(request, produse_qs, categorie=None):
    este_ajax = request.GET.get("ajax") == "1"

    campuri_formular = set(FiltruProduseForm(categorie_fixa=categorie).fields.keys())
    este_formular_trimis = any(k in request.GET for k in campuri_formular)

    if este_formular_trimis:
        form = FiltruProduseForm(request.GET, categorie_fixa=categorie)
    else:
        form = FiltruProduseForm(categorie_fixa=categorie)

    nr_pe_pagina = settings.PROD_PER_PAG
    nr_coloane = "3"

    if este_formular_trimis:
        if form.is_valid():
            cd = form.cleaned_data
            if cd.get("model"):
                produse_qs = produse_qs.filter(model__icontains=cd["model"])
            if cd.get("pret_min") is not None:
                produse_qs = produse_qs.filter(pret__gte=cd["pret_min"])
            if cd.get("pret_max") is not None:
                produse_qs = produse_qs.filter(pret__lte=cd["pret_max"])
            if cd.get("reducere_min") is not None:
                produse_qs = produse_qs.filter(reducere__gte=cd["reducere_min"])
            if cd.get("stoc_min") is not None:
                produse_qs = produse_qs.filter(stoc__gte=cd["stoc_min"])
            if cd.get("data_adaugare") is not None:
                produse_qs = produse_qs.filter(
                    data_adaugare__gte=cd["data_adaugare"],
                    data_adaugare__lte=date.today(),
                )
            if cd.get("in_showroom") == "da":
                produse_qs = produse_qs.filter(in_showroom=True)
            elif cd.get("in_showroom") == "nu":
                produse_qs = produse_qs.filter(in_showroom=False)
            if cd.get("taguri_filtru"):
                taguri_text = [
                    t.strip().lower()
                    for t in cd["taguri_filtru"].split(",")
                    if t.strip()
                ]
                if taguri_text:
                    produse_qs = produse_qs.filter(taguri__contains=taguri_text)
            if cd.get("brand"):
                produse_qs = produse_qs.filter(brand_id=int(cd["brand"]))
            if categorie is None and cd.get("categorie"):
                produse_qs = produse_qs.filter(categorie_id=int(cd["categorie"]))

            if cd.get("nr_pe_pagina"):
                nr_pe_pagina = int(cd["nr_pe_pagina"])
            if cd.get("nr_coloane"):
                nr_coloane = cd["nr_coloane"]

            nr_pe_pagina_prev = request.GET.get("nr_pe_pagina_prev")
            if nr_pe_pagina_prev and nr_pe_pagina_prev != str(nr_pe_pagina):
                messages.warning(
                    request,
                    "Ai modificat numărul de produse pe pagină. În urma repaginării este posibil să fi sărit peste unele produse sau să le revezi pe cele deja vizualizate."
                )
        else:
            messages.error(
                request,
                "Formularul de filtrare conține erori. Verifică valorile introduse."
            )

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

    qd_baza = QueryDict(mutable=True)
    for cheie, valori in request.GET.lists():
        if cheie in ("ajax", "nr_pe_pagina_prev"):
            continue
        valori_nevide = [v for v in valori if v.strip() != ""]
        if valori_nevide:
            qd_baza.setlist(cheie, valori_nevide)

    linkuri_sortare = []
    for cheie, (_, eticheta) in COLOANE_SORTARE.items():
        qd_asc = qd_baza.copy()
        qd_asc["coloana"] = cheie
        qd_asc["sort"] = "a"
        qd_asc.pop("pagina", None)

        qd_desc = qd_baza.copy()
        qd_desc["coloana"] = cheie
        qd_desc["sort"] = "d"
        qd_desc.pop("pagina", None)

        linkuri_sortare.append({
            "cheie": cheie,
            "eticheta": eticheta,
            "url_asc": _url_din_querydict(qd_asc, request.path),
            "url_desc": _url_din_querydict(qd_desc, request.path),
            "activ_asc": coloana_activa == cheie and sort_activ == "a",
            "activ_desc": coloana_activa == cheie and sort_activ == "d",
        })

    paginator = Paginator(produse_qs, nr_pe_pagina)
    nr_pagina = request.GET.get("pagina", 1)
    eroare_paginare = None

    if paginator.count == 0 and (taguri_active or (este_formular_trimis and form.is_valid())):
        messages.warning(request, "Nu există produse care să corespundă criteriilor selectate.")
    elif taguri_active and paginator.count > 0:
        messages.success(
            request,
            f"Filtrare aplicată! {paginator.count} produs(e) pentru tagurile: {', '.join(taguri_active)}."
        )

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

    butoane_taguri_active = []
    for t in taguri_active:
        qd_tag = qd_baza.copy()
        qd_tag.setlist("tag", [x for x in taguri_active if x != t])
        qd_tag.pop("pagina", None)
        butoane_taguri_active.append({
            "nume": t,
            "url": _url_din_querydict(qd_tag, request.path),
        })

    if ob_pagina is not None:
        for prod in ob_pagina.object_list:
            taguri_linkuri = []
            for t in prod.taguri:
                este_activ = t in taguri_active
                if este_activ:
                    taguri_noi = [x for x in taguri_active if x != t]
                else:
                    taguri_noi = taguri_active + [t]
                qd_t = qd_baza.copy()
                if taguri_noi:
                    qd_t.setlist("tag", taguri_noi)
                else:
                    qd_t.pop("tag", None)
                qd_t.pop("pagina", None)
                taguri_linkuri.append((t, _url_din_querydict(qd_t, request.path), este_activ))
            prod.taguri_linkuri = taguri_linkuri

    url_pagina_anterioara = ""
    if ob_pagina and ob_pagina.has_previous():
        qd_ant = qd_baza.copy()
        qd_ant["pagina"] = str(ob_pagina.previous_page_number())
        url_pagina_anterioara = _url_din_querydict(qd_ant, request.path)

    url_pagina_urmatoare = ""
    if ob_pagina and ob_pagina.has_next():
        qd_urm = qd_baza.copy()
        qd_urm["pagina"] = str(ob_pagina.next_page_number())
        url_pagina_urmatoare = _url_din_querydict(qd_urm, request.path)

    campuri_principale = (
        "model",
        "pret_min",
        "pret_max",
        "brand",
        "categorie",
        "in_showroom",
    )
    campuri_avansate = (
        "reducere_min",
        "stoc_min",
        "data_adaugare",
        "taguri_filtru",
        "nr_pe_pagina",
        "nr_coloane",
    )
    valori_implicite_avansate = {
        "nr_pe_pagina": str(settings.PROD_PER_PAG),
        "nr_coloane": "3",
    }
    are_filtre_avansate_active = este_formular_trimis and any(
        c in form.errors
        or (
            request.GET.get(c) not in (None, "", valori_implicite_avansate[c])
            if c in valori_implicite_avansate
            else bool(request.GET.get(c))
        )
        for c in campuri_avansate
    )

    context = {
        "categorie": categorie,
        "form": form,
        "campuri_principale": campuri_principale,
        "campuri_avansate": campuri_avansate,
        "are_filtre_avansate_active": are_filtre_avansate_active,
        "nr_pe_pagina": nr_pe_pagina,
        "nr_coloane": nr_coloane,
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
        "url_curent": _url_din_querydict(qd_baza, request.path),
        "este_ajax": este_ajax,
    }

    if este_ajax:
        return render(request, "aplicatie_echip_audio/zona_produse.html", context)
    return render(request, "aplicatie_echip_audio/produse.html", context)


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
# from django.http import HttpResponse, QueryDict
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