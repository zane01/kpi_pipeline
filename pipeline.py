import argparse
from datetime import timedelta
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

# IMPORTIAMO GLI ALERT, CIOE IL MODO IN CUI LA PIPELINE UTILIZZA TELEGRAM PER MANDARE UN MESSAGGIO
# CON UN RESOCONTO SULLA QUALITA DEI DATI
from alert import componi_messaggio, invia_telegram
from controlli import controlla_conversione, controlla_qualita, ultimi_giorni

# QUESTO LEGGE IL FILE .env, CHE CONTIENE IL PERCORSO DELLA CHIAVE DELL'ACCOUNT DI SERVIZIO
load_dotenv()

PROGETTO = "progettino-humanitas"
TABELLA = f"{PROGETTO}.kpi_humanitas.kpi_giornalieri"

# QUESTO LEGGE LA CHIAVE E LA USA PER ENTRARE NEL PROGETTO
client = bigquery.Client(project=PROGETTO)


def calcola_kpi(giorno):
    """Esegue la query dei KPI per un giorno (formato AAAAMMGG)."""
    sql = Path("query_kpi.sql").read_text()
    config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("giorno", "STRING", giorno)]
    )
    return client.query(sql, job_config=config).to_dataframe(create_bqstorage_client=False)


def leggi_storico():
    """Legge la tabella storica; se non esiste ancora, restituisce una tabella vuota."""
    try:
        return client.list_rows(TABELLA).to_dataframe(create_bqstorage_client=False)
    except NotFound:
        return pd.DataFrame()


def scrivi(kpi_giorno, storico):
    """Sostituisce le righe del giorno nello storico e riscrive la tabella intera."""
    data = kpi_giorno["data"].iloc[0]
    if storico.empty:
        nuova = kpi_giorno
    else:
        storico = storico[storico["data"] != data]
        nuova = pd.concat([storico, kpi_giorno], ignore_index=True)
    nuova = nuova.sort_values(["data", "dispositivo"]).reset_index(drop=True)

    config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    client.load_table_from_dataframe(nuova, TABELLA, job_config=config).result()
    return len(nuova)


def esegui(giorno):
    """Un giro completo: calcola, controlla, e scrive solo se i dati sono affidabili."""
    kpi = calcola_kpi(giorno)
    storico = leggi_storico()
    data = pd.to_datetime(giorno).date()
    confronto = ultimi_giorni(storico, data)

    problemi = controlla_qualita(kpi, confronto)
    if problemi:
        return "dati_sospetti", problemi

    cali = controlla_conversione(kpi, confronto)
    scrivi(kpi, storico)
    riassunto = [
        f"{r.dispositivo}: {r.sessioni} sessioni, {r.sessioni_purchase} acquisti, conversione {r.conversione:.2%}"
        for r in kpi.itertuples()
    ]
    if cali:
        return "calo", cali + riassunto
    return "ok", riassunto


def main():
    parser = argparse.ArgumentParser(description="Pipeline dei KPI giornalieri (dati GA4, 1/11/2020 - 31/1/2021)")
    parser.add_argument("giorno", help="primo giorno da elaborare, formato AAAAMMGG")
    parser.add_argument("--giorni", type=int, default=1, help="quanti giorni elaborare (predefinito: 1)")
    parser.add_argument("--da-zero", action="store_true", help="cancella lo storico prima di iniziare")
    parser.add_argument("--senza-telegram", action="store_true", help="non invia messaggi (utile per caricare molti giorni)")
    args = parser.parse_args()

    if args.da_zero:
        client.delete_table(TABELLA, not_found_ok=True)
        print("Storico cancellato: si riparte da zero")

    conteggio = {"ok": 0, "calo": 0, "dati_sospetti": 0}
    primo = pd.to_datetime(args.giorno).date()

    for i in range(args.giorni):
        giorno = (primo + timedelta(days=i)).strftime("%Y%m%d")
        try:
            stato, dettagli = esegui(giorno)
        except Exception as errore:
            invia_telegram(f"❌ Pipeline fallita ({giorno})\n{type(errore).__name__}: {str(errore)[:200]}")
            raise

        conteggio[stato] += 1
        print(f"{giorno}: {stato}")
        for d in dettagli:
            print("   -", d)
        if not args.senza_telegram:
            invia_telegram(componi_messaggio(giorno, stato, dettagli))

    riepilogo = (
        f"📊 Pipeline completata: {args.giorni} giorni dal {args.giorno}\n"
        f"✅ ok: {conteggio['ok']}   📉 calo: {conteggio['calo']}   ⚠️ dati sospetti: {conteggio['dati_sospetti']}"
    )
    print(riepilogo)
    if args.giorni > 1 and not args.senza_telegram:
        invia_telegram(riepilogo)


if __name__ == "__main__":
    main()