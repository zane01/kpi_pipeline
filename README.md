# Monitoraggio giornaliero di un funnel di acquisto

Un piccolo progetto in cui ho costruito, dall'inizio alla fine, un sistema che ogni giorno prende i dati di un sito, calcola gli indicatori del funnel di acquisto, controlla che i dati siano affidabili, aggiorna una dashboard e mi manda un resoconto su Telegram. Non conoscevo i dati di navigazione dei siti web: ho costruito questo progetto per capirli, preparandomi a un colloquio.

👉 **[Apri la dashboard](https://datastudio.google.com/s/sszeybfix7A)**

![Dashboard](img/dashboard.png)

Il README è diviso in due parti: nella prima racconto che cosa fa il sistema e che cosa emerge dai dati, nella seconda come l'ho costruito.

---

## Parte 1 · Che cosa fa

### La domanda di partenza

Chi gestisce un sito, ogni mattina, vuole sapere due cose: **ieri è andato tutto bene?** E se un numero è calato, **è cambiato il comportamento delle persone o si è rotto qualcosa nei dati?**

Sono due situazioni molto diverse. Nel primo caso c'è un problema di business da capire; nel secondo c'è un problema tecnico da sistemare, e la dashboard sta mostrando numeri sbagliati. Il sistema serve a distinguerle subito.

### Come funziona, in breve

Con un solo comando:

1. **prendo i dati del giorno** del sito (eventi di Google Analytics 4);
2. **calcolo i numeri del funnel** per dispositivo: quante sessioni, quante guardano un prodotto, quante arrivano al carrello, al checkout e all'acquisto;
3. **controllo che i dati siano affidabili**, per esempio che non manchi un evento perché il tracciamento si è rotto;
4. se i dati sono buoni, **li aggiungo allo storico**, e la dashboard li mostra; se sono sospetti, **non li pubblico**, così la dashboard non mostra numeri sbagliati;
5. **ricevo un messaggio su Telegram**: «tutto ok» con i numeri del giorno, «calo significativo» se la conversione è scesa davvero, oppure «dati sospetti».

```mermaid
flowchart LR
    A["Dati GA4<br/>su BigQuery"] --> B["Calcolo dei KPI<br/>del giorno"]
    B --> C{"I dati sono<br/>affidabili?"}
    C -- "sì" --> D[("Storico dei KPI")]
    C -- "no" --> E["Non li pubblico"]
    D --> F["Dashboard"]
    C --> G["Messaggio<br/>su Telegram"]
```

La dashboard legge sempre lo storico, quindi si aggiorna da sola ogni volta che la pipeline aggiunge un giorno. La pipeline oggi la lancio io con un comando; in un'azienda partirebbe da sola ogni mattina.

| Tutto ok | Dati sospetti |
| --- | --- |
| ![Resoconto ok](img/telegram_ok.png) | ![Dati sospetti](img/telegram_sospetti.png) |

### I dati

Ho usato il dataset pubblico di Google con i dati GA4 del Google Merchandise Store, il negozio online di Google, dal 1° novembre 2020 al 31 gennaio 2021. Visto che sono dati storici, li uso «in replay»: la pipeline elabora un giorno alla volta, come se fosse ieri.

### Che cosa ho trovato nei dati

**Un buco nei dati di novembre.** Al primo caricamento i controlli hanno bloccato quasi tutto novembre. Andando a guardare, l'evento «aggiunta al carrello» dal 2 al 24 novembre era assente o quasi, mentre tutti gli altri eventi erano normali: è quello che succede quando un tag smette di funzionare. Torna regolare solo dal 26 novembre. Senza i controlli la dashboard avrebbe mostrato un crollo del carrello mai avvenuto. Per questo lo storico parte dal 26 novembre.

**Il funnel è uguale su tutti i dispositivi.** Desktop, mobile e tablet hanno quasi le stesse percentuali a ogni passaggio. La perdita più grande è all'inizio: solo circa 20 sessioni su 100 aprono la scheda di un prodotto.

**La stagionalità si vede.** Dopo metà dicembre la conversione scende su tutti i dispositivi: finiti gli acquisti di Natale, si compra meno.

---

## Parte 2 · Come l'ho costruito

### 1. I dati su BigQuery

I dati GA4 sono già su BigQuery, il data warehouse di Google, in una tabella per ogni giorno. Ho creato un mio progetto Google Cloud con un dataset che contiene la tabella dei risultati.

### 2. Un accesso sicuro con un account di servizio

Lo script non usa il mio account Google personale. Ho creato un **account di servizio**, cioè un utente tecnico pensato per i programmi, con solo i permessi che servono:
- eseguire query nel progetto (*BigQuery Job User*);
- leggere e scrivere solo nel dataset dei risultati (*BigQuery Data Editor*).

La sua chiave e il token di Telegram stanno in un file `.env` sul mio computer, che Git ignora: nel codice non c'è nessuna password. Se la chiave uscisse per sbaglio, la revocherei in un minuto senza toccare il mio account.

### 3. Il calcolo dei KPI

La query (`query_kpi.sql`) legge solo la tabella del giorno richiesto e calcola, per ogni dispositivo:
- le sessioni (una sessione = `user_pseudo_id` + `ga_session_id`);
- le sessioni che arrivano a ogni passaggio del funnel (`view_item`, `add_to_cart`, `begin_checkout`, `purchase`);
- il tasso di conversione;
- due misure di qualità: il numero totale di eventi, che crolla se il tracciamento si interrompe, e quanti eventi arrivano senza l'identificativo della sessione (`ga_session_id`). Questi eventi non si possono attribuire a nessuna sessione, quindi restano fuori dal funnel: se sono tanti, i numeri del funnel sono sottostimati.

La data è passata alla query come parametro, non incollata nel testo.

### 4. I controlli

Prima di scrivere qualsiasi cosa, `controlli.py` verifica:
- che non ci siano troppi eventi senza sessione (più del 5%);
- che nessun passaggio del funnel manchi del tutto (possibile tag rotto);
- che il volume di eventi non sia meno della metà o più del doppio della media degli ultimi 7 giorni.

Se i dati passano, un **test z su due proporzioni** confronta la conversione di ogni dispositivo con quella dei 7 giorni precedenti e segnala solo i cali statisticamente significativi, non le normali oscillazioni.

### 5. Lo storico

Se i dati sono affidabili, `pipeline.py` aggiunge il giorno alla tabella `kpi_giornalieri`. Se quel giorno c'era già, le sue righe vengono sostituite: rilanciare lo stesso giorno non crea doppioni.

### 6. Il bot di Telegram

Ho creato un bot con BotFather, il bot ufficiale di Telegram per crearne di nuovi. `alert.py` manda i messaggi tramite l'API di Telegram. Arriva un messaggio ogni giorno, con un resoconto sui nuovi dati del giorno.

### 7. La dashboard

In Data Studio ho collegato la dashboard alla tabella `kpi_giornalieri`. Ogni volta che la pipeline aggiunge giorni, la dashboard li mostra. Contiene:
- quattro schede con sessioni, acquisti, tasso di conversione e quota di sessioni che arrivano al carrello, ognuna con l'andamento nel tempo;
- la conversione giorno per giorno, per dispositivo;
- il funnel per dispositivo: su 100 sessioni, quante arrivano a ogni passaggio.

Un dettaglio importante: i tassi di un periodo li calcolo come somma degli acquisti diviso somma delle sessioni, non come media delle percentuali giornaliere, che darebbe lo stesso peso a giorni con poche e con tante sessioni.

### Come si lancia

Prima di tutto si installano le librerie e si prepara il file delle impostazioni:

```bash
pip install -r requirements.txt   # installa le librerie elencate in requirements.txt
cp .env.example .env              # crea il file .env copiando il modello
```

Poi si apre il file `.env` e si inseriscono i propri valori: il percorso della chiave dell'account di servizio e, se si vuole ricevere i messaggi, il token e il chat ID del bot Telegram. Senza Telegram configurato, i messaggi vengono stampati a schermo.

A quel punto la pipeline si lancia così:

```bash
python pipeline.py 20210111                    # elabora un giorno
python pipeline.py 20210111 --giorni 10        # elabora 10 giorni di fila
python pipeline.py 20201126 --giorni 46 --da-zero --senza-telegram   # ricostruisce lo storico
```

### Che cosa migliorerei

- **Farla partire da sola** ogni mattina con uno scheduler, come GitHub Actions o, in un ambiente Microsoft, Azure Data Factory o Power Automate.
- **Riconoscere i tag rotti a metà.** Il controllo vede un evento che sparisce, ma non uno che viene registrato solo in parte. Aggiungerei una soglia sul rapporto tra due passaggi: nei giorni sani circa il 23% delle sessioni con vista prodotto arriva al carrello, quindi sotto il 10% il giorno è sospetto.
- **Ricalcolare anche i giorni precedenti.** In GA4 la tabella di un giorno può ricevere eventi arrivati in ritardo fino a tre giorni dopo. Visto che rilanciare un giorno non crea doppioni, a ogni esecuzione rielaborerei anche gli ultimi tre giorni, così lo storico recepisce questi aggiustamenti.
- **Meno falsi allarmi.** Su 46 giorni il test ha segnalato 9 cali, troppi. Confronterei ogni giorno con lo stesso giorno della settimana precedente e terrei conto delle festività.
- **Gli stessi concetti in un ambiente Microsoft:** Power BI al posto di Data Studio e Teams al posto di Telegram.

Nota: il progetto usa la versione gratuita di BigQuery, la sandbox, dove le tabelle si cancellano dopo 60 giorni.

### I file

```
├── pipeline.py        # il flusso completo: calcola, controlla, scrive, avvisa
├── query_kpi.sql      # la query dei KPI
├── controlli.py       # i controlli sui dati
├── alert.py           # i messaggi su Telegram
├── requirements.txt   # le librerie da installare
├── .env.example       # modello delle impostazioni locali (senza valori)
└── img/               # gli screenshot di questo README
```
