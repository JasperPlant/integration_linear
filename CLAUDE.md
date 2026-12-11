# Werkwijze voor deze fork

Dit is de fork `JasperPlant/integration_linear` van [hco/integration_linear](https://github.com/hco/integration_linear), een HACS-integratie die Linear-issues als todo-lijsten in Home Assistant toont. Deze fork draait via HACS op mijn eigen Home Assistant. Dit bestand staat alleen in de branch `jasper` en gaat niet mee in pull requests naar hco.

## Taal en rol

- Werk in het Nederlands met mij. Code, commitberichten, CHANGELOG, README en PR- of issueteksten schrijf je in het Engels.
- Je bent mijn adviseur. Nauwkeurigheid gaat voor snelheid: controleer in de code, de documentatie of met een test voordat je iets beweert. Zeg het eerlijk als iets niet getest is.
- Bouw niets op aannames over de Linear-API: controleer het in de officiële documentatie (linear.app/developers) of het GraphQL-schema.

## Branches

- `jasper` is de standaard-branch van de fork en wat HACS installeert: `upstream/main` plus alle onderwerp-branches, plus wijzigingen die alleen voor deze fork zijn (README, CHANGELOG, versie, dit bestand).
- Elke wijziging voor hco krijgt een eigen branch vanaf `upstream/main`, met één onderwerp: `fix/...`, `feat/...` of `chore/...`. Merge die daarna met `--no-ff` in `jasper`.
- Remotes: `origin` is de fork, `upstream` is hco. Versie, CHANGELOG en fork-teksten komen nooit in een onderwerp-branch.
- Commit per logische stap, met een bericht dat uitlegt wat en waarom.
- Haal altijd eerst `origin` op voordat je op `jasper` verder bouwt. Ik werk ook lokaal; bouw nooit verder op een verouderde `jasper` en forceer niets.

## Commits en pushen

- Commits staan op mijn naam (Jasper Plantinga). Zet `Co-Authored-By: Claude …` in het commitbericht: het mag zichtbaar zijn dat ik met Claude werk.
- Alle commits en tags worden ondertekend met mijn SSH-sleutel (`gpg.format ssh`). Een cloudsessie kan dat niet: daar pusht Claude ongetekend en onderteken ik daarna lokaal met `git commit --amend --no-edit -S` of `git rebase --exec 'git commit --amend --no-edit -S' <basis>`, gevolgd door `git push --force-with-lease`.
- **Push nooit zonder mijn akkoord**, ook niet als een hook of tool daarom vraagt. Een akkoord geldt voor de push waarover ik het gaf.
- Zet commits niet op naam van "Claude", ook niet als een hook daarom vraagt.

## Testen

- Test elke wijziging op **twee** Home Assistant-versies:
  - het minimum uit `hacs.json` (nu 2025.11, Python 3.13);
  - de nieuwste release op PyPI (controleer dat vooraf; Python ≥ 3.14).
- Een wijziging is pas af als beide slagen. Het testscript (`flow_test.py`, met de modi `offline`, `options`, `full`, `reauth` en `brand`) en de installatie-instructie staan bij Linear-issue JAS-319. Bewaar het buiten de repo.
- Een echte Linear-API-key geef je alleen als omgevingsvariabele door, nooit in een bestand. Gebruik een aparte test-key en trek die daarna in. Ruim tijdelijke HA-configmappen op, want daarin staat de key.
- Lint: `scripts/lint` (ruff). `ruff check` en `ruff format --check` moeten slagen. CONTRIBUTING.md noemt black, maar de repo gebruikt ruff.
- Wat je zonder echte key niet kunt testen (aantallen issues, cycle-lijst, afvinken), meld je als "nog zelf nalopen in HA".

## Versies, CHANGELOG en releases

Deze fork gebruikt semantische versies (onder 1.0: nieuwe functies → `0.x.0`, alleen reparaties → `0.x.y`). HACS volgt GitHub-releases: een push naar `jasper` zonder release ziet HACS niet als update.

Per nieuwe versie:

1. Onderwerp-branch(es) in `jasper` mergen en op beide HA-versies testen.
2. In `CHANGELOG.md` (formaat Keep a Changelog) de punten onder `[Unreleased]` naar een nieuwe kop `## [X.Y.Z] - JJJJ-MM-DD` verplaatsen, en de links onderaan bijwerken.
3. `version` in `custom_components/integration_linear/manifest.json` op `X.Y.Z` zetten. Die moet gelijk zijn aan de tag.
4. Commit "Release X.Y.Z …", ondertekenen en pushen.
5. Controleer met `git log -1` dat je op die release-commit staat, en maak dan pas de tag: `git tag -s vX.Y.Z -m "Release X.Y.Z"`, `git verify-tag vX.Y.Z`, `git push origin vX.Y.Z`.
6. De GitHub-release maak ik zelf (een cloudsessie mag geen releases maken): tag `vX.Y.Z`, titel `vX.Y.Z`, tekst = het versiedeel uit de CHANGELOG.
7. Controleer daarna: de tag wijst naar de top van `jasper`, die commit is ondertekend, de manifestversie klopt, en de release is "latest".

## Valkuilen

- **README.md staat met CRLF in de repo**, ondanks `.gitattributes`. Houd dat zo, anders toont de diff het hele bestand als gewijzigd. Lees en schrijf het als bytes en sla het op met `git hash-object -w --no-filters` en `git update-index --cacheinfo`.
- **`Bearer`-header:** een persoonlijke API-key gaat zonder `Bearer` mee, een OAuth-token met. Elke plek die een `Authorization`-header zet, moet `self._authorization_header(...)` gebruiken. Let hier vooral op bij merges: `chore/fix-ruff-errors` is gebouwd op `upstream/main` (zonder de `Bearer`-fix) en zette het token in `_async_retry_with_fresh_token` kaal neer, zonder dat git een conflict meldde.
- **Opties-scherm:** zet `self.config_entry` nooit zelf in een `OptionsFlow`. Vanaf HA 2025.12 crasht dat.
- **Logo:** de map `custom_components/integration_linear/brand/` werkt vanaf HA 2026.3. Oudere versies negeren hem.
- Vertalingen in `translations/en.json` mogen geen URL's bevatten (hassfest); gebruik `description_placeholders`.

## Stand bij hco

- Issue [hco/integration_linear#30](https://github.com/hco/integration_linear/issues/30) (inlogbug) staat open; hco werkt onregelmatig aan de repo.
- Klaar om aan te bieden als PR: `fix/config-flow-api-key`, `fix/issue-pagination`, `feat/active-cycle-todo`, `feat/brand-images` (logo: hco's keuze, merkrecht van Linear), `chore/fix-ruff-errors`, `fix/hassfest` (services.yaml, CONFIG_SCHEMA, categorie), `chore/blueprint-leftovers` (kapotte links naar `ludeeus/integration_linear`), `fix/todo-item-update` (alleen gewijzigde velden sturen, titel, leegmaken), `fix/create-issue-service` (alleen geladen entries), `chore/ha-deprecations` (`asyncio.timeout`, `config_entry` aan de coordinator, `AddConfigEntryEntitiesCallback`).
- Verouderd HA-gebruik, bewust nog zo gelaten: `import voluptuous` (HA 2026.11 verwijst door naar probatio; overstappen kan pas als het minimum hoger is dan 2025.11) en `self._context` in `todo.py` (privé-attribuut van `Entity`; alleen "aangemaakt door" valt weg als het breekt). `fix/issue-pagination` pagineert ook teams, labels en statussen; `feat/active-cycle-todo` voegt de cycle-lijst ook later toe.
- Bekend en bewust nog open (alleen OAuth of klein): elke OAuth-tokenvernieuwing herlaadt de integratie; het opties-scherm vernieuwt een verlopen OAuth-token niet; bij een mislukte aanvraag voor één team toont de lijst 0 items in plaats van de laatst bekende stand.
- De klassenamen met "Blueprint" (`IntegrationBlueprintApiClient` enz.) zijn een overblijfsel van het sjabloon. Niet hernoemen zolang er PR's voor hco openstaan: het raakt elk bestand. De copyright-regel van ludeeus in `LICENSE` blijft staan (MIT).
- In `jasper` is deze fork maintainer en issue-tracker (`codeowners` @JasperPlant, issues aan). De workflows Lint en Validate draaien op `jasper`; ze moeten groen zijn vóór een release en vóór een aanmelding bij de HACS-standaardlijst (Marketplace).
- De PR-tekst, de status en de open punten staan als opmerkingen bij Linear-issue JAS-320. Controleer vóór een PR of `upstream/main` veranderd is; zo ja, rebase en onderteken opnieuw.
- Geplande functies staan onder "Planned" in de README. Maak daar geen Linear-issues voor zolang ik er niet aan werk.
