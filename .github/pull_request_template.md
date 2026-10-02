## Cosa cambia

<!-- Una frase. Se e' una correzione di un gioco, dimmi l'UID e il campo. -->

## Correzione del catalogo

<!--
Le modifiche al catalogo sono MANUALI: si edita `data/canonico/` (i domini testuali),
non un database. Se la PR tocca `data/canonico/`, compila questa sezione.
-->

- **UID:** `nsw1:...`
- **Dominio toccato:** <!-- giochi.json | releases.json | prezzi/ | riferimenti.json -->
- **Campo o osservazione:** <!-- es. editore | listino_fisico -->
- **Fonti:** <!-- da dove viene il valore -->
- **Data della lettura:** <!-- AAAA-MM-GG -->

## Checklist

- [ ] Il canonico (`data/canonico/`) resta ordinato per `uid` e la scrittura e' atomica.
- [ ] Ho eseguito `python3 scripts/verify.py` (gate sul catalogo e sui domini).
- [ ] Ho eseguito la suite: `python3 -m unittest discover -s tests -t .`.
- [ ] **Non** ho modificato a mano `app/index.html`: si rigenera con `scripts/build.py`.

## Per chi revisiona

- [ ] Il valore ha una fonte verificabile.
- [ ] L'UID e' corretto e appartiene al gioco giusto.
- [ ] La correzione non introduce un prezzo in valuta diversa senza motivo.
