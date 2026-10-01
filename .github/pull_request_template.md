## Cosa cambia

<!-- Una frase. Se e' una correzione di un gioco, dimmi l'UID e il campo. -->

## Correzione per-gioco

<!--
Compila questa sezione SOLO se la PR tocca data/modifiche/.
Se la PR e' stata generata automaticamente da una issue, lascia cio' che c'e'.
-->

- **UID:** `nsw1:...`
- **Campo o osservazione:** <!-- es. editore | listino_fisico -->
- **Fonti:** <!-- da dove viene il valore -->
- **Data della lettura:** <!-- AAAA-MM-GG -->

## Checklist

- [ ] Ho letto la scheda di **un solo gioco** (una PR, un uid) o sto cambiando altro (codice, docs).
- [ ] Il file in `data/modifiche/` dichiara `motivo`, `fonte` e `data_lettura`.
- [ ] **Non** ho modificato a mano `db/catalogo.sqlite` ne' `app/index.html`: li rigenera il bot.
- [ ] `python3 scripts/verifica_modifica.py --cartella data/modifiche --db db/catalogo.sqlite` passa.
- [ ] `python3 scripts/verify.py` passa.

## Per chi revisiona

- [ ] Il valore ha una fonte verificabile.
- [ ] L'UID e' corretto e appartiene al gioco giusto.
- [ ] La correzione non introduce un prezzo in valuta diversa senza motivo.
