# IceContextConverter

Converti file dal menu del tasto destro di Windows: immagini, documenti, PDF, audio e video.
Tutto avviene sul tuo computer: i file non vengono caricati in rete.

## Installazione (Windows 10 o 11, 64 bit)

1. Scarica il progetto (**Code → Download ZIP**) ed estrailo in una cartella che non sposterai,
   con un percorso breve, per esempio `C:\IceContextConverter`.
2. Doppio clic su **installa.bat**. Se Windows mostra un avviso per i file scaricati,
   leggi il contenuto del file e, se ti fidi, scegli *Ulteriori informazioni → Esegui comunque*.

Lo script installa, se mancano, Python 3.12, FFmpeg e le librerie Visual C++ (tramite `winget`),
poi le librerie del progetto e il modello per rimuovere lo sfondo.
Occupa circa 1,2 GB, più Python e FFmpeg. Serve Microsoft Edge (già presente in Windows).

Lanciala con un normale doppio clic, non come amministratore. È riuscita solo se termina con **Fatto**.

**Se qualcosa non va**, rilancia `installa.bat` e invia il file `installazione.log` che trovi
nella cartella. Contiene i percorsi del tuo PC, compreso il nome utente di Windows.

Se sposti la cartella, rilancia `installa.bat`.
Per disinstallare: **disinstalla.bat**, poi cancella la cartella.

## Uso

Tasto destro su un file → **Converti in**, **Rimuovi sfondo** o **Riduci dimensione**.
Su Windows 11 le voci sono sotto **Mostra altre opzioni** (o Maiusc + tasto destro).

Il risultato nasce accanto all'originale, che non viene modificato. Se il nome esiste già,
diventa `nome (1)`.

## Conversioni

| Da | A (escluso il formato di partenza) |
|---|---|
| .jpg, .jpeg, .png, .webp, .heic, .heif, .avif, .bmp, .tif, .tiff, .gif | JPG, PNG, WEBP, PDF, ICO |
| .gif | anche MP4 |
| .docx | PDF, MD |
| .pdf | DOCX, MD, JPG, PNG |
| .md, .markdown | DOCX, PDF |
| .mp4, .mov, .mkv, .avi, .webm, .m4v, .wmv | MP4, GIF, MP3 |
| .mp3, .wav, .m4a, .flac, .ogg, .opus, .aac, .wma | MP3, WAV |

### Immagini

- Verso WEBP: senza perdita da PNG, BMP, TIFF, GIF; qualità 90 dagli altri.
- Verso JPG: qualità 92; la trasparenza diventa bianca.
- Le animazioni restano tali in PNG e WEBP; in JPG e PDF resta il primo fotogramma.
- Un TIFF con più pagine dà un PDF di più pagine.

### Icone

In **ICO** i margini trasparenti vengono tagliati e l'immagine resa quadrata senza deformarla.
Per usarla: tasto destro sul collegamento → Proprietà → Cambia icona → Sfoglia.
Per una cartella: Proprietà → Personalizza → Cambia icona.
Non spostare né cancellare il file `.ico` dopo averlo assegnato.

### Documenti

- PDF → JPG/PNG a 200 DPI. Più pagine creano la cartella `nome pagine`.
- PDF → DOCX/MD è una ricostruzione approssimativa dell'impaginazione.
- DOCX → PDF non conserva impaginazione, font, intestazioni e piè di pagina di Word.
- I PDF scansionati non si convertono in DOCX/MD (servirebbe l'OCR).
- Il vecchio formato `.doc` non è supportato.

### Audio e video

Per le conversioni in MP4 e GIF compare una finestra con l'avanzamento e il pulsante Annulla.
GIF solo da video fino a 60 secondi, senza audio. In MP4 resta la prima traccia audio
e si perdono i sottotitoli.

## Riduci dimensione

Crea `nome ridotto`. Se non si guadagna spazio, avvisa.

- Foto (JPG, PNG, WEBP): lato lungo massimo 2560 px; HEIC e AVIF diventano JPG.
  Data e posizione dello scatto possono restare nel file.
- PDF: ricomprime le immagini a 150 DPI.
- Video: MP4 con lato lungo massimo 1280 px.

## Rimuovi sfondo

Sulle immagini: crea `nome senza sfondo.png`. Richiede alcuni secondi a foto e circa 6 GB
di RAM; con più file selezionati li fa uno alla volta.

## Aggiungere un formato

Scrivere una funzione `(sorgente, destinazione)`, inserirla in `CONVERSIONS`
(`converters.py`) e rieseguire `install.py`.

## Licenza

[GNU AGPL-3.0](LICENSE). Usa, tra le altre, PyMuPDF (AGPL-3.0), Pillow, rembg con il modello
BiRefNet (MIT), pandoc (incluso tramite `pypandoc_binary`, GPL) e FFmpeg (installato a parte).
