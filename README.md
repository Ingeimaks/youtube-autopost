# YouTube autopost

Condivide in automatico i nuovi video YouTube (lunghi e Shorts) sul canale
Telegram e sulla Pagina Facebook. Sostituisce le due automazioni IFTTT.

Ogni 15 minuti GitHub Actions legge il feed pubblico del canale e pubblica
i video non ancora condivisi. Lo stato è salvato in `state.json`.

## Configurazione

### 1. Bot Telegram

1. Su Telegram apri **@BotFather**, scrivi `/newbot` e segui le domande.
2. Copia il token che ti dà alla fine.
3. Apri il canale, vai su Amministratori e aggiungi il bot come
   amministratore con il permesso "Pubblicare messaggi".

### 2. Repository GitHub

1. Crea un repository **pubblico** e carica questi file, cartella `.github`
   compresa.
2. Vai su Settings → Secrets and variables → Actions.
3. Nella scheda **Variables** crea:
   - `YT_CHANNEL_ID` = `UCjsi-hdm0Tpt57xXyFvvVDw`
   - `TELEGRAM_CHAT_ID` = `@Ingeimaks`
4. Nella scheda **Secrets** crea:
   - `TELEGRAM_BOT_TOKEN` = il token di BotFather

### 3. Primo avvio

1. Vai nel tab Actions, apri "YouTube autopost" e premi **Run workflow**.
2. Il primo avvio non pubblica nulla: segna i video già presenti come
   condivisi. Da quel momento pubblica solo i video nuovi.

### 4. Facebook (da aggiungere dopo)

1. Crea l'app su developers.facebook.com e genera un token della Pagina
   con il permesso `pages_manage_posts`.
2. Aggiungi la variabile `FB_PAGE_ID` e il secret `FB_PAGE_TOKEN`.
3. Anche qui il primo avvio segna i video esistenti senza pubblicarli.

## Prova in locale

```powershell
$env:YT_CHANNEL_ID = "UCjsi-hdm0Tpt57xXyFvvVDw"; $env:DRY_RUN = "1"; python autopost.py
```

Con `DRY_RUN=1` lo script mostra cosa pubblicherebbe senza pubblicare.

## Note

- Per cambiare il testo dei post modifica la funzione `message_for` in
  `autopost.py`.
- GitHub può far partire i controlli con qualche minuto di ritardo.
- GitHub sospende i workflow programmati dopo 60 giorni senza modifiche al
  repository. Ogni video pubblicato aggiorna `state.json`, quindi con
  upload regolari non succede.
