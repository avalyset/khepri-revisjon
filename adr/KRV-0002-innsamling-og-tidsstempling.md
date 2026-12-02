# KRV-0002: Innsamling og tidsstempling

- **Status:** Vedtatt av Eirik 02.12.2026. Låst sammen med PREREG.md.
- **Dato:** 2026-12-02

## Beslutning
**Når.** launchd starter én jobb hver dag kl. 06:17 lokal tid. Sover Macen, kjøres jobben når den våkner. Er Macen slått av, kjøres den ikke; dagen mangler da, og det rapporteres. Den tas ikke igjen med tilbakedatering.

**Hva.** Et rullerende vindu: fra 60 dager før uttaksdatoen kl. 00:00 UTC til siste hele time før start.

| Kilde | Data | Omfang |
|---|---|---|
| ENTSO-E | A75 faktisk produksjon per type (processType A16) | 12 soner |
| ENTSO-E | A65 faktisk forbruk (processType A16) | 12 soner |
| ENTSO-E | A11 fysisk flyt | 62 retninger: begge retninger på 31 grenser som berører sonene |
| Elhub Energy Data API | produksjon, forbruk, nettap og utveksling per time og prisområde (seriene straumvarsel.no bruker) | NO1–NO5 |
| Elhub fil | consumption_datacenter_per_mba_day | hele fila |

Sonene er NO1–NO5, SE1–SE4, DK1, DK2 og FI.

**Månedsbiter.** Vinduet deles ved månedsskifter i UTC (DOK-01: A75 tar høyst én måned). Vinduet gir to til fire biter, avhengig av dato. Elhub deles på samme datoer. Elhub tolker datoene i norsk tid, så kantene ligger ikke på samme klokkeslett som hos ENTSO-E.

**Tempo.** Én forespørsel om gangen, 5 sekunder mellom hver. Med tre biter er det 271 kall. Prøvehentingen 02.12.2026 tok 85 minutter, fordi ENTSO-E svarte på 11–16 sekunder i snitt. Med fire biter (361 kall) blir det anslagsvis 113 minutter, under taket på 180. Prøvehentingen brukte en eldre utgave av koden, med tak på 110 minutter.

**Nye forsøk (DOK-03).** Ved 500, 502, 503, 504, 599 og nettverksfeil: 20 sekunders pause, høyst 3 nye forsøk. Ved 429: 90 sekunder, høyst 3. 400 regnes som forbigående bare når svaret viser tjenerens eget tidsavbrudd. Andre feil prøves ikke igjen. Samlet tak for kjøringen er 180 minutter. Da avbrytes hentingen, og forespørslene som gjenstår, logges som «timeout».

**Oppløsning.** Svarene lagres som de er. Skiftet fra 60 til 15 minutter har ulik dato per sone (DOK-02).

**Lagring.** Kroppen i hvert svar lagres uendret, gzippet, i `~/khepri-revisjon-data/YYYY-MM-DD/`. Datoen er lokal startdato. Feilsvar lagres også. Finnes mappen fra før, stopper jobben; ingenting overskrives.

**Logg.** `requests.tsv` har fil, kilde, start, slutt, HTTP-status, forsøk, bytes og sha256 av det ukomprimerte svaret. `run.json` har start, slutt på forespørslene og sum. `runs.jsonl` får én linje per kjøring, med stempel og speil. Nøkkelen skrives aldri. URL-er med nøkkel logges aldri.

**Stempel.** `SHA256SUMS` lister sha256 for alle filene i mappen. Den stemples med `ots stamp`. Feiler stempelet, beholdes dataene, og feilen står i `runs.jsonl` i datamappen.

**Speil.** Mappen kopieres til `/Volumes/Vault/khepri-revisjon-data/` når Vault er montert og har minst 1 GB ledig. Mangler tidligere dager der, kopieres de i samme slengen.

**Én om gangen.** En låsefil hindrer to samtidige kjøringer. Prosessen kjøres med lav prioritet.

**Dager.** 56 kalenderdager. Er færre enn 49 vellykkede, legges det til inntil 14 dager, til 49 er nådd.

**Manglende data.** DK1 og DK2 uten A75 for desember i prøvehentingen føres som forventet, på grunn av sen publisering. Manglende data telles og fylles ikke inn.

## Alternativer
- **Sky eller GitHub Actions:** mindre avhengig av Macen, men nøkkelen må da ligge hos en tredjepart.
- **entsoe-py:** enklere, men lagrer tolkede tabeller og ikke råsvaret.
- **Kortere pause:** raskere, men DOK-03 sier 5 sekunder.

## Argumentet mot
- Macen er ett enkelt feilpunkt. Slås den av kl. 06:17, mister vi dagen.
- launchd kan mangle tilgang til Vault på grunn av macOS-vern. Da feiler speilet, ikke innsamlingen.
- Et OTS-stempel viser at lista fantes på et tidspunkt. Det viser ikke at kilden ga riktige tall.
