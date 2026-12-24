# Compendio Planare

Cronache audio della campagna. Il master carica l'audio in una cartella Drive;
ogni ora (o a mano) GitHub lo copia qui e aggiorna la pagina.

## Configurazione (una volta sola)
1. **Settings → Pages → Source: GitHub Actions**
2. **Settings → Secrets and variables → Actions**
   - Secret `GDRIVE_API_KEY`: chiave API Google con la sola "Google Drive API"
   - Variable `DRIVE_FOLDER`: link della cartella Drive ("chiunque abbia il link: visualizzatore")
3. **Actions → Aggiorna il Compendio → Run workflow**

Nomi dei file: `01 - Titolo.mp3`, massimo 100 MB.
Testi: stesso numero dell'audio (Documenti Google, .docx, .txt, .md, .pdf).
Un testo senza audio compare come voce a sé.
