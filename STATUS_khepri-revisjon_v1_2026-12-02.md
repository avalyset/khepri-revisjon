# STATUS khepri-revisjon v1 – 02.12.2026

| Hva | Verdi |
|---|---|
| DOI | [10.5281/zenodo.24754224](https://doi.org/10.5281/zenodo.24754224) |
| Tagg | `prereg-v1`, signert, commit 83a22fe |
| Repo | https://github.com/avalyset/khepri-revisjon |
| Daglig henting | launchd-jobben `no.ecodeco.khepri-revisjon`, hver dag kl. 06:17 |
| Dag 1 | 03.12.2026 |
| Dag 56 (forventet siste dag) | 27.01.2027 |
| Siste mulige dag (med 14 ekstra) | 10.02.2027 |

Prøvehentingen 02.12.2026 regnes ikke med.

## Slik ser du om dagens henting gikk bra
Prøvehentingen tok 85 minutter, så sjekk helst etter kl. 08:00. Taket er 180 minutter.

```bash
tail -1 ~/khepri-revisjon-data/runs.jsonl
```

Bra dag:
- `folder` har dagens dato.
- `timeout` er `false`.
- `counts` har ingen linjer med `error` eller `timeout`.
- `ots` er `stamped`.
- `mirror` er `copied 1` eller mer. Ellers er ikke dagen kopiert til Vault.

Finnes ikke dagens dato, kjørte ikke jobben. Se da i `~/Library/Logs/khepri-revisjon.log`.

## Husk
- Macen må være på kl. 06:17. Sover den, kjøres jobben når den våkner. Er den av, mangler dagen.
- Ikke endre filene i `src/` mens studien går. Jobben bruker dem direkte.
- Ikke sammenlign uttak før innsamlingen er ferdig.
- Jobben stopper ikke av seg selv. Slå den av etter siste dag:

```bash
launchctl bootout gui/$(id -u)/no.ecodeco.khepri-revisjon
```
