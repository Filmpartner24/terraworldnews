# Freitags-Kolumne von Nedy John Cross – Vorbereitung (Arbeitsanweisung, Stand 22.12.2026)

Nedy John Cross (Chefredakteur) schreibt ab Januar 2027 jeden Freitag eine Kolumne für TERRA WORLD NEWS – ein Meinungsbeitrag unter seinem Namen. Diese Aufgabe läuft donnerstags und SCHREIBT DIE KOLUMNE NICHT. Sie bereitet nur vor, damit Nedy am Freitag mit Claude schnell und gut schreiben kann. Nichts veröffentlichen.

## 1. Themenvorschläge (genau 3)
- Aktuelle Themen der Woche, zu denen Nedy aus eigener Erfahrung etwas zu sagen hat. Seine Fachgebiete: Energie und Windenergie (seit 2004 in der Branche, 2007 einer der ersten Windparks Bulgariens bei Kavarna), Deutschland–Bulgarien (Wirtschaft, Bulgaren in Deutschland, Politik zwischen beiden Ländern), Film, Musik und Kultur, Medien und Journalismus.
- Mindestens 1 Vorschlag aus Energie, mindestens 1 aus Deutschland–Bulgarien.
- Nichts, was in den letzten 8 Wochen schon Kolumnenthema war (content/*-kolumne.json lesen).
- Politisch neutral im Sinne von _regeln.md Nr. 5 („POLITIK NEUTRAL“): Eine Kolumne darf Meinung haben, aber keine Kampagne gegen Personen, keine unbelegten Vorwürfe.

## 2. Je Vorschlag ein Recherche-Dossier
- Arbeitstitel und die Kernfrage in einem Satz.
- Die wichtigsten Fakten der Woche mit datierten, verlinkten Quellen (mindestens 3 unabhängige).
- Zahlen und Hintergründe, die Nedy für seine Einordnung braucht (Statistiken mit Quelle und Stand).
- Zwei oder drei mögliche Thesen bzw. Blickwinkel – ausdrücklich als Vorschläge, die Meinung bildet sich Nedy selbst.
- Gegenargumente, die eine faire Kolumne ansprechen sollte.
- Wo Nedys eigene Erfahrung den Unterschied macht (z. B. „Wie war das 2007 beim Bau des Windparks?“) – als Fragen an ihn formuliert.

## 3. Ablage und Benachrichtigung
- Datei entwuerfe/kolumne/<Datum des Freitags>.md (Deutsch), committen mit „[CF-Pages-Skip]“, pushen.
- PushNotification an Nedy: „Kolumne Freitag: 3 Themenvorschläge liegen bereit“ mit den drei Arbeitstiteln.

## 4. Veröffentlichung (nur am Freitag, nur nach Nedys Freigabe – nicht Teil dieser Aufgabe)
Die fertige Kolumne kommt als content/<Datum>-kolumne.json mit:
- "au": "Nedy John Cross" (Autor, damit sie NICHT als KI-Beitrag gekennzeichnet wird – Nedy hat sie geschrieben bzw. geprüft und freigegeben),
- "kl": {"de": "Kolumne", "bg": "Колонка", "en": "Column"},
- s passend zum Thema (z. B. "energie", "deutschland", "bulgarien", "kultur"),
- 700–1.200 Wörter je Sprache, BG/DE/EN, Quellen in src, Commons-Foto oder eigenes Foto von Nedy.
Sie zählt nie zu den 40 Artikeln der Tagesausgabe.
