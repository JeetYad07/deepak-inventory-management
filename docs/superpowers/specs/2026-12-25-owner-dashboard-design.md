# "Aaj" dashboard for the owner

**Status:** approved in conversation on 25 December 2026. Not built yet.

## Why

The owner should see in ten seconds how the factory is doing and what needs an answer, also when away from it.

## Approaches

1. **One owner-only summary from the server (chosen).** One small request, which suits a weak signal.
2. **Combine the existing reports on the phone.** Five or more requests, and whole lists sent for a few totals.
3. **Charts.** Slower to read than a number on a small screen.

## What the owner sees

The dashboard opens first for the owner. A home icon in the header leads back to it from anywhere. Supervisors see neither, still start on Work, and are refused by the server.

1. **Needs attention.** Only lines that need action; each opens the right screen. With none: "Sab theek hai".
   - a factory setup with a part still empty
   - stock corrections waiting for an answer
   - sizes whose material is running low
   - sizes without materials, and types of work without a normal rate
2. **Production of the day:** made, passed, failed, still to check, and what was made the day before.
3. **Work of the day:** wages earned that day, how many workers worked, and the total still to pay.

Buttons go to the day before and after, never past today.

## Rules

- **Day figures** belong to the chosen day. **Attention and the total to pay** are always as of now.
- **Passed and failed** count the pieces made that day, even if checked later. Still to check = made − passed − failed.
- **Total to pay** adds only workers who are owed money. An advance to one worker does not reduce what another is owed.
- **Material counts as in "Is there enough?":** stock plus what workers hold for that size. The scarcest material decides how many pieces can be made.
- **Running low** means less than 3 days of work. One day's work is the average over the days on which that size was made, in the 7 days before today.
- No warning for a size that was not made in those 7 days, has no materials set, or is switched off.
- The scarcest sizes come first, at most five, then "and N more".
- "Today" is the phone's date.
- The page loads again whenever the app is reopened. If that fails, the old figures stay, with a note and, after midnight, the date they belong to.

## Not included

Monthly reports, Excel or PDF, profit, charts, WhatsApp messages, and a minimum typed for each material. No database change.
