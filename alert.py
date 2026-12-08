import os

import requests

TITOLI = {
    "ok": "✅ Tutto ok: KPI aggiornati",
    "calo": "📉 Calo significativo della conversione",
    "dati_sospetti": "⚠️ Dati sospetti: tabella NON aggiornata",
}


def componi_messaggio(giorno, stato, dettagli):
    righe = [f"{TITOLI[stato]} ({giorno})"] + [f"• {d}" for d in dettagli]
    return "\n".join(righe)


def invia_telegram(testo):
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("Telegram non configurato, messaggio non inviato:\n" + testo)
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    risposta = requests.post(url, data={"chat_id": chat_id, "text": testo}, timeout=10)
    if not risposta.ok:
        raise RuntimeError(f"Telegram ha risposto con errore {risposta.status_code}")