import math

GIORNI_CONFRONTO = 7          # confronto con gli ultimi 7 giorni
MIN_GIORNI_STORICO = 3        # sotto questa soglia i confronti non si fanno
SOGLIA_VOLUME_MIN = 0.5       # meno del 50% degli eventi medi: sospetto
SOGLIA_VOLUME_MAX = 2.0       # più del 200%: sospetto
SOGLIA_SENZA_SESSIONE = 0.05  # più del 5% di eventi senza sessione: sospetto
Z_CRITICO = 1.96              # livello di confidenza del 95%


#QUESTA FUNZIONE PRENDE SOLO LE RIGHE DEGLI ULTIMI 7 GIORNI
def ultimi_giorni(storico, data):
    """Le righe dello storico dei 7 giorni precedenti la data."""
    if storico.empty:
        return storico
    prima = storico[storico["data"] < data]
    giorni = sorted(prima["data"].unique())[-GIORNI_CONFRONTO:]
    return prima[prima["data"].isin(giorni)]


def controlla_qualita(kpi, confronto):
    """Restituisce l'elenco dei problemi di qualità (vuoto se i dati sono affidabili)."""
    if kpi.empty or kpi["sessioni"].sum() == 0:
        return ["nessun dato per il giorno"]

    problemi = []

    quota = kpi["eventi_senza_sessione"].sum() / kpi["eventi"].sum()
    if quota > SOGLIA_SENZA_SESSIONE:
        problemi.append(f"eventi senza sessione: {quota:.1%}")

    for passo in ["view_item", "add_to_cart", "purchase"]:
        if kpi[f"sessioni_{passo}"].sum() == 0:
            problemi.append(f"nessuna sessione con {passo}: possibile tag rotto")

    n_giorni = confronto["data"].nunique() if not confronto.empty else 0
    if n_giorni >= MIN_GIORNI_STORICO:
        media = confronto.groupby("data")["eventi"].sum().mean()
        rapporto = kpi["eventi"].sum() / media
        if rapporto < SOGLIA_VOLUME_MIN or rapporto > SOGLIA_VOLUME_MAX:
            problemi.append(f"eventi al {rapporto:.0%} della media degli ultimi {n_giorni} giorni")

    return problemi


def controlla_conversione(kpi, confronto):
    """Test z su due proporzioni: conversione del giorno contro gli ultimi giorni, per dispositivo."""
    if confronto.empty or confronto["data"].nunique() < MIN_GIORNI_STORICO:
        return []

    base = confronto.groupby("dispositivo")[["sessioni", "sessioni_purchase"]].sum()
    cali = []
    for _, riga in kpi.iterrows():
        d = riga["dispositivo"]
        if d not in base.index or riga["sessioni"] == 0:
            continue
        n1, x1 = riga["sessioni"], riga["sessioni_purchase"]
        n0, x0 = base.loc[d, "sessioni"], base.loc[d, "sessioni_purchase"]
        p1, p0 = x1 / n1, x0 / n0
        p = (x1 + x0) / (n1 + n0)
        se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n0))
        if se == 0:
            continue
        z = (p1 - p0) / se
        if z < -Z_CRITICO:
            cali.append(f"{d}: conversione {p1:.2%} contro {p0:.2%} (z = {z:.1f})")
    return cali