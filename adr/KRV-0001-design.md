# KRV-0001: Design av revisjonsmålingen

- **Status:** Vedtatt av Eirik 02.12.2026. Låst sammen med PREREG.md.
- **Dato:** 2026-12-02

## Problem
Kraftdata rettes etter at de er publisert. Den som regner karbontall av dem, kan få et annet svar senere. Vi vil måle hvor ofte, hvor mye og hvor sent nordiske timeverdier endres, og hva det gjør med karbonintensiteten.

## Landskap (DQ-L1 og DQ-L2, 02.12.2026)
- Hirth, Mühlenpfordt og Bulkeley (Applied Energy 225, 2018, 1054–1067) vurderte kvaliteten i ENTSO-E Transparency Platform.
- Alfalah (arXiv 2610.25389) tok to uttak av britiske data. Produksjon og forbruk var endret inntil 32 dager tilbake. Karbontall inngår ikke i den delen vi har lest; slutten av artikkelen er ikke lest.
- Kim m.fl. (arXiv 2609.29096) sammenligner foreløpig og endelig forbruk fra to produkter. Vi har lest avsnittene om datautgaver, ikke hele artikkelen.
- ENTSO-E viser historikk per verdi til innloggede brukere (transparencyplatform.zendesk.com, artikkel 33729752039441). Vi påstår ikke at gamle tall går tapt.
- Vi fant ingen som har tatt gjentatte uttak av nordiske timeserier og målt endringene. Søket var begrenset, så dette er ikke bevis på at ingen har gjort det.

## Beslutning
1. **Bekreftende del:** daglige uttak framover i 8 uker. Metoden låses før første uttak.
2. **Utforskende pilot:** uttakene fra 29.06.2026 og 09.09.2026 for leveringsåret 2025. Ingen hypoteser. Kjøres først etter at PREREG.md er deponert.

3. **Sammenligning:** hver driftstime mot seg selv, første mot siste observerte verdi, over alle timer sett i minst to uttak med ulik dato. Alder er uttaksdato minus driftstime, i dager.
4. **Terskler:** endret over 0,001 MW (vist også for 1 MW og 1 %), relativ endring fra 5 MW, karbon 0,05 g, 0,60 g og 15 %.
5. **Hypoteser:** H1 gjelder A75-timer eldre enn 32 dager. H2 gjelder karbonintensiteten i de ni Khepri-sonene. Alt annet er beskrivende.

## Alternativer
- **Bare to gamle uttak:** raskt, men svaret kan være delvis kjent, og endringer de første seks månedene synes ikke. Valgt bort som bekreftende del.
- **Lese ENTSO-Es egen historikk:** kan gi flere versjoner, men finnes verdi for verdi bak innlogging. Om A75, A65 og A11 alle har den, er ikke avklart. Kan brukes som kontroll senere.
- **Uttak hver time:** finere tidsbilde, men unødig last på kilden.
- **Ett år:** fanger flere sene rettelser, men forsinker svaret.

## Argumentet mot
- Åtte uker på vinteren sier lite om resten av året.
- Sene rettelser, etter 60 dager, ser vi ikke.
- En rettelse som gjøres og oppheves mellom to uttak, ser vi ikke.
- ENTSO-E viser selv historikk. Bidraget er målingen og koblingen til karbontall, ikke at dataene er reddet.
- Resultatet kan bli at nesten ingenting skjer. Det rapporteres også.
