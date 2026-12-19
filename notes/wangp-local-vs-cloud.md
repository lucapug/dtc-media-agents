# WanGP (deepbeepmeep/WanGP) — appunto per un eventuale secondo progetto capstone (track Research): inferenza locale vs servizi cloud

Data: 19 dic 2026 · Status: appunto di esplorazione, NON un piano. Nessuna
verifica empirica ancora fatta; i numeri citati vengono dal README upstream
(19 dic 2026) e vanno ricontrollati prima di qualunque design.

## Cos'è WanGP (fatti dal README)

Fork industriale di Wan-Video/Wan2.1 («A fast AI Video Generator for the GPU
Poor», ~13.3k stelle): un'app browser che fa girare localmente modelli di video,
immagine, TTS, musica, 3D e mondi interattivi su GPU consumer. Punti chiave
dichiarati:

- **VRAM minima**: «as little as 4 GB of VRAM and 8 GB of RAM»; Avatar da 10 GB;
  H3 1080p 15 s con Extreme Chunker «requires now 5.9 GB of VRAM».
- **GPU**: NVIDIA «GTX 10XX, RTX 20XX, and newer» (installazione manuale per
  20xx–50xx e GTX 10xx), AMD RDNA 2/3/3.5/4; **Docker** dichiarato per RTX
  20XX–50XX, GTX 16XX/10XX, Tesla V100, **A100, H100**. SageAttention 1.0.6 su
  RTX 20XX, 2.2.0 su RTX 30XX+.
- **Tecniche low-VRAM**: memory profiles 0–5 (trade RAM/VRAM; Profile 0 =
  automatico sperimentale), quantizzazioni INT8 / FP8 / GGUF / NVFP4 / Nunchaku,
  Q4 KV cache (~4× contesto), Smart Inputs Chunker / Extreme Chunker (slicing),
  Smart Streaming da NVMe (MAGI-2: checkpoint 70 GB «with only 10 GB of RAM»),
  VAE tiling, Infinite Sliding Windows (toglie il limite dei 3.000 frame).
- **Modelli video**: «Wan 2.1/2.2 and derived models», MiniMax H3 (+ varianti),
  LTX-2/2.3/2.5, Hunyuan Video 1/1.5, LongCat, Kandinsky 5/6, MAGI-2 (114B).
- **Tipi di generazione**: t2v, i2v, start/end-frame (stile FLF2V), masking/
  inpainting (VACE documentato), outpainting, audio-driven, upscale, interpolazione
  frame (RIFE, DLSS FG), **headless batch mode, API, accesso MCP**.
- Nota TTS: **Chatterbox è nella lista** dei speech modelli supportati — lo
  stesso TTS della voce capstone potrebbe girare locale.

## Perché tocca NOI specificamente

- Hardware di casa: eGPU **RTX 3090 24 GB** (oggi occupata dal servizio Qwen
  vision) e **RTX 3060 12 GB** idle sul MAKO — esattamente la fascia RTX 30XX
  dichiarata supportata. La regola «niente servizi locali finché la factory 3090
  non è risistemata» resta valida: questo studio è ipotesi, non impegno.
- Il video della capstone corrente nasce da **Wan2.1-FLF2V-14B-720P** via
  container custom su Nebius H100. Un confronto locale-vs-cloud sullo STESSO
  modello sarebbe un esperimento con variabile controllata vera.
- Nebius spot H100 oggi: 2,276 USD/h (volatili!); on-demand 4,50. Il costo
  elettrico locale stimabile (~0,15–0,25 USD/h per una 3090 sotto carico) rende
  il confronto economico non banale: vince il cloud su velocità, forse il
  locale su costo-orario — MA il costo per asset accettato dipende dal tasso di
  fallimento e dal wall time (le metriche M3/M4 decidono).

## Domande di ricerca (ipotesi H1–H5, da trasformare in protocollo)

- **H1 — Qualità**: i clip Wan generati quantizzati (FP8/GGUF) su consumer GPU
  sono giudicati equivalenti (stesso giudice + etichette umane, golden set M4)
  ai full-precision su H100? La quantizzazione è un altro asse di
  «piattaforma» accanto alla GPU (stesso seed su GPU/quant diversa = pixel
  diversi — la sfida riproducibilità della capstone, studiata invece che
  subita).
- **H2 — Costo per asset accettato**: spot H100 (2,276 USD/h, startup+load
  inclusi, tentativi inclusi) vs locale (elettricità + ammortamento + wall
  tempo umano). Metrica identica a M3/M4: costo per asset ACCETTATO, non per
  asset generato.
- **H3 — Latenza e throughput**: batch su H100 vs seriale locale; cold start
  (provisioning + download pesi) vs modello residente in VRAM; where does the
  crossover happen as a function of batch size (il marginale ~1 s/immagine del
  batch vs il fisso F — il modello c=r×t+F della mediafactory).
- **H4 — Curva VRAM**: stesso modello su 12 GB (profile aggressivi + quant) /
  24 GB / 80 GB: il costo in TEMPO del block-swapping è lineare? La qualità
  degrada con quant + swap o solo con quant?
- **H5 — La stessa stack locale su H100**: WanGP in Docker è dichiarato per
  H100 — eseguire lo STACK locale sul cloud isola «hardware» da «software» nel
  confronto (terza cella della matrice).

## Protocollo di misura (bozza — riusa il macchinario M3/M4/HW3)

- Matrice: {H100 full-precision, H100 quantizzato, 3090 24 GB, 3060 12 GB} ×
  {profile 0–5 rilevanti} × {FP8/GGUF} su UN set fisso di prompt (i 200 di HW3
  o un sottoinsieme del golden set capstone), seed fissi.
- Metriche: wall per clip, VRAM peak, costo per clip (o kWh), verdetto giudice
  (stessa costruzione HW3: response_format server-side, brief checklist-only),
  etichette umane su un golden set (l'accordo giudice-umano di M4 diventa la
  bilancia della qualità).
- Harness: il driver HW3 (`hw3/scripts/`) è già l'80% del lato cloud (receipts,
  interrupt/resume, costi per Job, judge con cache); il lato locale è un driver
  nuovo che invoca WanGP headless (modalità batch + API dichiarate) con le
  stesse receipt/state/summary.
- Output: summary.json stesso schema (records/completed/accepted/cost per
  configurazione) → una tabella comparativa unica.

## Punti DA VERIFICARE prima di dire sì (unknowns onesti)

1. **FLF2V esplicito**: il README cita start/end-frame workflows ma NON nomina
   FLF2V; verificare nei documenti VACE/Wan di WanGP se Wan2.1-FLF2V-14B è
   caricabile (è il modello della capstone corrente).
2. **3060 12 GB vs 14B**: i claim low-VRAM riguardano profili aggressivi con
   swap — tempi reali su 12 GB da misurare (potrebbe essere ~10× l'H100).
3. **La 3090 è occupata** (Qwen vision): il presupposto «factory risistemata»
   precede qualunque esperimento locale su 24 GB.
4. **Fit sul rubric Research**: le aree e i punti (Research max 24) stanno in
   `projects/README.md` upstream — verificare che un confronto locale/cloud
   copra le aree research (ipotesi, baselines, misure) prima di candidarlo.
5. **Finestre temporali**: attempt capstone 0 entro 7 gen 2027; un secondo
   progetto ha senso DOPO la consegna del primo.
6. Licenza WanGP: free for local use, repo/dominio ufficiali da citare.

## Collegamenti interni

- `notes/nebius-media-toolkit.md` — il repair-triage e il costo per asset
  accettato valgono identici per entrambe le gambe del confronto.
- M1 `04-serving-vs-batch` (endpoint vs Job), M3 intero, HW3 driver = lato
  cloud dell'harness; `notes/pydantic-ai-mini-course.md` per l'orchestrazione.
