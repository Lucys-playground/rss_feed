# RSS feedy

Tento repozitář umí publikovat více samostatných RSS feedů z jednoho místa.

Zatím je připravený jeden kanál:

- `spanish-grammar` → `data/spanish-grammar/posts.json`

Po publikaci bude RSS feed dostupný na adrese:

```text
https://<uzivatel>.github.io/<repozitar>/spanish-grammar/feed.xml
```

## Jak přidat článek

Článek se přidává do příslušného souboru `posts.json`, například:

```text
data/spanish-grammar/posts.json
```

Každý článek má tvar:

```json
{
  "slug": "ser-nebo-estar",
  "title": "Ser nebo estar?",
  "summary": "Krátké vysvětlení rozdílu mezi slovesy ser a estar.",
  "published": "2026-05-30T04:15:00+02:00",
  "language": "es",
  "level": "A1",
  "html": "<p>Text článku.</p>"
}
```

Script publikuje článek v den, který je uvedený v poli `published`.
Už publikované články se ukládají do `published.json`, aby se znovu nepřidávaly duplicitně.

## Jak přidat další feed

1. Vytvoř novou složku v `data`, například:

```text
data/spanish-vocabulary/
  posts.json
  published.json
```

2. Do `published.json` dej prázdné pole:

```json
[]
```

3. Do `data/channels.json` přidej další záznam:

```json
{
  "id": "spanish-vocabulary",
  "title": "Vocabulario español",
  "description": "Slovní zásoba a krátké příklady ve španělštině.",
  "language": "cs"
}
```

Výsledný feed bude:

```text
https://<uzivatel>.github.io/<repozitar>/spanish-vocabulary/feed.xml
```

## Ruční spuštění publikace

Workflow jde spustit ručně v záložce **Actions**.
Volitelné pole `publish_date` umožňuje zadat datum ve formátu `YYYY-MM-DD`.
To je užitečné pro testování nebo zpětné publikování.

## GitHub Pages

V nastavení repozitáře nastav GitHub Pages na publikování přes **GitHub Actions**.
Workflow vygeneruje složku `docs` a nasadí ji jako Pages artifact.
