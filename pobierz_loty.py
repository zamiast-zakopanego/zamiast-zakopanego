"""Pobiera ceny lotów z Travelpayouts (Aviasales Data API) i zapisuje je do loty.json.
Token jest czytany wyłącznie ze zmiennej środowiskowej TRAVELPAYOUTS_TOKEN."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timezone

API = os.environ.get("TP_API", "https://api.travelpayouts.com") + "/aviasales/v3/prices_for_dates"
SKAD = "WAW KRK KTW GDN WRO POZ RZE LCJ SZZ LUZ".split()
DOKAD = ("BRI NAP ROM MIL BLQ PSA CTA PMO BCN VLC ALC AGP PMI OPO LIS ATH SKG CFU CHQ RHO MLA PFO "
         "TIA TGD SKP SOF BOJ BUH BEG SPU ZAD BUD VIE MRS PAR LON EDI CPH OSL IST").split()
PRZERWA = float(os.environ.get("TP_PRZERWA", "0.35"))


def pobierz(skad, dokad, token):
    q = urllib.parse.urlencode({"origin": skad, "destination": dokad, "one_way": "false", "direct": "false",
                                "currency": "pln", "market": "pl", "sorting": "price", "limit": 1000})
    req = urllib.request.Request(f"{API}?{q}", headers={"X-Access-Token": token})
    for proba in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            if not d.get("success", True):
                raise RuntimeError(d.get("error"))
            return d.get("data") or []
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit("Travelpayouts odrzucił token. Sprawdź sekret TRAVELPAYOUTS_TOKEN.")
            if e.code != 429 and e.code < 500:
                raise
            time.sleep(15 * (proba + 1))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (proba + 1))
    raise RuntimeError("brak odpowiedzi")


def wybierz(dane, dzis):
    """Najtańszy bilet dla każdej pary dat, pobyt od 1 do 14 nocy."""
    naj = {}
    for x in dane:
        try:
            tam, wroc, cena = x["departure_at"][:10], x["return_at"][:10], float(x["price"])
            noce = (date.fromisoformat(wroc) - date.fromisoformat(tam)).days
        except (KeyError, TypeError, ValueError):
            continue
        if tam < dzis or not 1 <= noce <= 14 or cena <= 0:
            continue
        w = [tam, wroc, round(cena), x.get("airline") or "", max(x.get("transfers") or 0, x.get("return_transfers") or 0)]
        if (tam, wroc) not in naj or w[2] < naj[tam, wroc][2]:
            naj[tam, wroc] = w
    return sorted(naj.values())


def main():
    token = os.environ.get("TRAVELPAYOUTS_TOKEN", "").strip()
    if not token:
        sys.exit("Brak sekretu TRAVELPAYOUTS_TOKEN.")
    dzis, trasy, bledy, linie = date.today().isoformat(), {}, 0, {}
    for s in SKAD:
        for d in DOKAD:
            try:
                w = wybierz(pobierz(s, d, token), dzis)
            except Exception as e:
                bledy += 1
                print(f"{s}-{d}: pominięto ({type(e).__name__})")
                w = []
            if w:
                trasy[f"{s}-{d}"] = w
                for l in {x[3] for x in w}:
                    linie[l] = linie.get(l, 0) + 1
            time.sleep(PRZERWA)
    wszystkie = len(SKAD) * len(DOKAD)
    print(f"Trasy z cenami: {len(trasy)} z {wszystkie}. Błędy: {bledy}.")
    print("Linie (liczba tras):", dict(sorted(linie.items(), key=lambda x: -x[1])))
    if not trasy or bledy > wszystkie / 4:
        sys.exit("Za mało danych. Zostawiam poprzedni plik.")
    with open("loty.json", "w", encoding="utf-8") as f:
        json.dump({"pobrano": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "trasy": trasy}, f, separators=(",", ":"))


if __name__ == "__main__":
    main()
