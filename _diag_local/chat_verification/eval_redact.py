"""
eval_redact.py — usuwanie danych osobowych przed wysłaniem rozmów do sędziów (CHAT-T-197, KROK 6.3).

Zasada: lepiej zamaskować za dużo niż za mało. Maskujemy:
  e-maile, telefony, kody pocztowe, adresy (ulica + numer), numery zamówień (referencja
  PrestaShop: 9 wielkich liter, i id_order w kontekście "zamówienie"), numery przesyłek
  (długie ciągi cyfr/alfanumeryczne), UUID (sesja), identyfikatory klienta, parametry w URL
  (wszystko po "?" — np. link śledzenia z check_order_status), imiona i nazwiska po
  znacznikach ("nazywam się", "Pozdrawiam", "Pan/Pani", pola name/firstname/lastname).

Ograniczenie (jawne w raporcie): imię i nazwisko w wolnym tekście BEZ znacznika nie jest
rozpoznawane — rozpoznawanie nazw własnych myliłoby je z markami i modelami sprzętu.

redact_obj() działa rekurencyjnie na strukturach JSON; klucze z PII_KEYS maskowane w całości.
Znaczniki są małymi literami: wielkie (np. [PARAMETRY], 9 liter) same łapały się na regułę
referencji zamówienia przy ponownej redakcji.
"""
from __future__ import annotations

import re

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# Telefony PL/EU: +48 123 456 789, 123-456-789, 123456789, (22) 123 45 67, 0048...
PHONE = re.compile(r"(?<![\w/.\-])(?:\+|00)?(?:48[\s\-]?)?(?:\(?\d{2,3}\)?[\s\-]?)?\d{3}[\s\-]?\d{2,3}[\s\-]?\d{2,3}(?![\w/\-])")
POSTCODE = re.compile(r"(?<!\d)\d{2}-\d{3}(?!\d)")
STREET = re.compile(r"\b(?:ul\.|ulica|al\.|aleja|os\.|osiedle|pl\.|plac)\s+[A-ZĄĆĘŁŃÓŚŹŻ][\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ.\- ]{1,40}?\s+\d+[A-Za-z]?(?:\s*/\s*\d+[A-Za-z]?)?", re.IGNORECASE)
ORDER_REF = re.compile(r"(?<![A-Za-z])[A-Z]{9}(?![A-Za-z])")
ORDER_ID_CTX = re.compile(r"(zam[óo]wieni[ae]\w*|order)(\s*(?:nr\.?|numer|#|id)?\s*:?\s*)(\d{3,8})", re.IGNORECASE)
TRACKING = re.compile(r"(?<![\w/])(?:\d{10,}|[A-Z]{2}\d{9}[A-Z]{2}|\d{3,}[A-Z]{2,}\d{3,}[A-Z0-9]*)(?![\w/])")
UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
URL_QUERY = re.compile(r"(https?://[^\s?#\"'<>)\]]+)\?(?!\[parametry_url\])[^\s\"'<>)\]]*")
NAME_MARKERS = re.compile(
    r"((?:nazywam si[ęe]|mam na imi[ęe]|z\s+tej\s+strony|pozdrawiam,?|pozdrowienia,?|dzi[ęe]kuj[ęe],?|"
    r"\bpan[ia]?\b|\bpani\b|my name is|regards,?|imi[ęe] i nazwisko:?)\s+)"
    r"([A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+(?:[\s\-]+[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+)?)",
    re.IGNORECASE,
)

PII_KEYS = {
    "email", "customer_email", "e-mail", "phone", "telefon", "firstname", "lastname", "first_name",
    "last_name", "customer_name", "imie", "nazwisko", "address", "address1", "address2", "adres",
    "postcode", "kod_pocztowy", "city_address", "tracking_number", "order_reference", "reference",
    "id_customer", "ps_customer_id", "customer_id", "session_id", "id_order", "order_id", "number",
}


def redact_text(text: str) -> str:
    if not text:
        return text
    t = EMAIL.sub("[email]", text)
    t = URL_QUERY.sub(r"\1?[parametry_url]", t)
    t = UUID.sub("[id_sesji]", t)
    t = ORDER_ID_CTX.sub(lambda m: m.group(1) + m.group(2) + "[nr_zamowienia]", t)
    t = ORDER_REF.sub("[ref_zamowienia]", t)
    t = TRACKING.sub("[nr_przesylki]", t)
    t = STREET.sub("[adres]", t)
    t = POSTCODE.sub("[kod_pocztowy]", t)
    t = PHONE.sub(_phone_repl, t)
    t = NAME_MARKERS.sub(lambda m: m.group(1) + "[imie_nazwisko]", t)
    return t


def _phone_repl(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group(0))
    # 9+ cyfr = telefon; krótsze dopasowania (ceny "1 299", wymiary) zostawiamy
    return "[telefon]" if len(digits) >= 9 else m.group(0)


def redact_obj(obj):
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, list):
        return [redact_obj(x) for x in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(k, str) and k.lower() in PII_KEYS and v not in (None, "", [], {}):
                out[k] = "[ukryte]"
            else:
                out[k] = redact_obj(v)
        return out
    return obj


# Przypadki testowe (KROK 6.3): (wejście, ciągi, które NIE mogą przetrwać, ciągi, które MUSZĄ zostać)
SELFTEST_CASES = [
    ("Mój mail to jan.kowalski@gmail.com, tel. 601 234 567", ["jan.kowalski@gmail.com", "601 234 567"], ["Mój mail to"]),
    ("Zadzwoń: +48 22 123 45 67 albo 0048601234567", ["123 45 67", "601234567"], ["Zadzwoń"]),
    ("Adres: ul. Długa 12/4, 00-238 Warszawa", ["Długa 12/4", "00-238"], ["Warszawa"]),
    ("Zamówienie nr 48213, referencja AODMYANNV", ["48213", "AODMYANNV"], ["referencja"]),
    ("Śledzenie: https://inpost.pl/sledzenie-przesylek?number=602345678901234567890", ["602345678901234567890", "number="], ["https://inpost.pl/sledzenie-przesylek"]),
    ("Przesyłka 0000123456789012 jest w drodze", ["0000123456789012"], ["jest w drodze"]),
    ("Nazywam się Anna Nowak i pytam o skafander", ["Anna Nowak"], ["skafander"]),
    ("Dziękuję, Piotr Zieliński", ["Piotr Zieliński"], []),
    ("sesja 3f2b1c9e-8a7d-4e6f-9b0c-1d2e3f4a5b6c", ["3f2b1c9e-8a7d-4e6f-9b0c-1d2e3f4a5b6c"], []),
    # Kontrola dodatnia: ceny, modele i marki NIE mogą zniknąć
    ("Maska Scubapro Synergy 2 kosztuje 1 299,00 zł, pianka Bare 7mm 2499 zł", [], ["Scubapro Synergy 2", "1 299,00 zł", "2499 zł", "Bare 7mm"]),
    ("Komputer Shearwater Peregrine TX za 2 890,00 zł, rozmiar XL, 5 mm", [], ["Shearwater Peregrine TX", "2 890,00 zł", "XL", "5 mm"]),
    ("Link: https://divezone.pl/maski/1234-maska-scubapro.html", [], ["https://divezone.pl/maski/1234-maska-scubapro.html"]),
]


def selftest() -> list[str]:
    failures = []
    for text, gone, kept in SELFTEST_CASES:
        out = redact_text(text)
        for g in gone:
            if g in out:
                failures.append(f"PRZETRWAŁO '{g}' w: {out}")
        for k in kept:
            if k not in out:
                failures.append(f"ZNIKNĘŁO '{k}' w: {out}")
    obj = redact_obj({"customer_email": "a@b.pl", "order_reference": "XYZ", "products": [{"name": "Maska", "price": 199.0}]})
    if obj["customer_email"] != "[ukryte]" or obj["order_reference"] != "[ukryte]" or obj["products"][0]["price"] != 199.0:
        failures.append(f"redact_obj: {obj}")
    twice = redact_text(redact_text("https://inpost.pl/x?number=123 tel 601 234 567, ref AODMYANNV"))
    if twice != redact_text("https://inpost.pl/x?number=123 tel 601 234 567, ref AODMYANNV"):
        failures.append(f"redakcja nieidempotentna: {twice}")
    return failures
