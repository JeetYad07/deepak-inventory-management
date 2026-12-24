# Easier supervisor app: design

Approved in conversation on 2026-12-25.

## Why

Supervisors enter data themselves, on a phone, on a busy factory floor. Some read slowly or read little English. The language decides whether they can use the app at all, so it comes first.

## What changes

1. **Language.** Hinglish (Hindi in English letters) by default, with an English switch on the sign-in page and in the header. The phone remembers the choice. Common server errors are translated.
2. **Bottom menu.** An icon above each word.
3. **Work lists.** A search box on long lists, with recently used names first. A row with a number typed in never disappears while searching.
4. **Take back.** An "All used" button for each issue. It fills the boxes and does not save.
5. **Saved message.** A large green panel with a tick, visible without scrolling.
6. **Header.** One slim line with a smaller title.

## Limits

- Names from the database (workers, operations, products, components) and units stay as entered.
- An error with no translation is shown in English, never hidden.
- Switching language must not clear what has been typed.
- No Hindi script now. Adding it later should only need another set of texts.
- No server changes and no new packages.

## Approaches

- **Hinglish with an English switch (chosen).** Suits people who type messages in English letters.
- **Hindi script.** Better for people who read Hindi newspapers or signs. Not chosen.
- **All three.** Suits everyone, but there is more text to check. Not chosen.

## Left to the builder

- "Long" means more than 8 rows. Shorter lists show no search box.
- Recently used names are remembered on the phone, newest first.
- The order does not change while someone is typing; it updates after a save.
- Errors stay next to the form. Only successful saves use the large panel.

## Before going live

One supervisor should read the wording, because factories often have their own words.
