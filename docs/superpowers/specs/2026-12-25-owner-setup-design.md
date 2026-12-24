# Factory setup screen for the owner

**Status:** approved in conversation on 25 December 2026. Not built yet.

## Why

A factory owner should be able to set up workers, materials, products and pay rates on a phone, without the `/docs` page and without calling the developer. The app cannot be sold to other factories until this works.

## Approaches

1. **Four separate lists behind one "Factory setup" page (chosen).** Workers and rates change all year, so each needs its own place.
2. **A step-by-step wizard.** Helps on the first day only.
3. **Excel import.** Fast for a long list, but hard on a phone. It can be added later.

## What the owner sees

A **Factory setup** button on the owner's account page opens a page with four lines, each with a count and anything missing. Supervisors do not see the button, and the server refuses their changes. The bottom bar keeps its five tabs.

| Section | Add | Change later |
|---|---|---|
| Workers | Name, optional phone | Name, phone, left / came back |
| Materials | Name, unit | Name, on / off |
| Products and sizes | Product name, sizes, weight of one piece | Names, weight, on / off, materials for one piece |
| Work and rates | Type of work, its normal rate | Name, on / off, new rate, own rate for a product or size |

Each section lists what exists, with "Add" at the top. Tapping a line opens its form below it.

## Rules

- **The owner types no codes.** The server makes them: `W-001`, `M-001`, `P-001`, `K-001`.
- **Nothing is deleted.** Things are switched off. A worker who has left stays under Wages, so what is owed can still be paid.
- **Two workers may share a name.** Their codes are then shown beside the names everywhere. Two materials, two products or two types of work may not share a name, ignoring capitals.
- **A name cannot be blank.**
- **A material's unit cannot be changed**, because the stock numbers would change meaning.
- **A new rate starts on a chosen date**, today at first. The rate used is the newest one that has started: the size's own, else the product's, else the normal one. If two start on the same day, the one saved last counts, which is how a typing mistake is corrected.
- **Saved work keeps its rate**, even if an earlier date is chosen.
- **"Use the normal rate again"** switches off every own rate of that product or size.
- **Materials for one piece** can be copied from another size, then changed before saving.
- **Missing pieces are pointed out:** a size with no materials, and a type of work with no normal rate. Switched-off items are not mentioned.
- **Other phones notice changes.** The app loads its lists again after a setup save and whenever it is reopened, without clearing anything typed.

## Problems found in the present server

- A name of only spaces is saved, and then the whole list fails to load. The app would stop opening for everyone.
- A rate can be saved for one product with another product's size. It would never be used.
- Clearing a phone number has no effect, because empty values are skipped.

The first two are fixed as part of this work. The screen clears a phone number by sending empty text.

## Not included

Excel import, the dashboard, deleting, and a screen for opening stock. Opening stock goes through **Stock > Correct a count**; tested with a new material, it works.

## Assumption to confirm with the first client

Most work has one rate for all sizes. If most sizes have their own rate, the rates section should become a table of sizes.
