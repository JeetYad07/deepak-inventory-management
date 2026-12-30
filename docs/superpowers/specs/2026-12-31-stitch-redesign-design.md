# New look from Stitch

**Status:** approved in conversation on 31 December 2026. The designs are in `design/`.

## Why

A cleaner, more modern look, with the app working exactly as it does now.

## Approaches

1. **Restyle the existing screens (chosen).** Keeps the tested behaviour, small download.
2. **Use the HTML from Stitch.** It loads Tailwind and icon fonts from the internet, has no behaviour, and leaves out parts of the app.
3. **Add Tailwind to the app.** Rewrites every screen's markup for the same result.

## What changes

- Colours, corners, cards and spacing as listed in `design/README.md`.
- Phone: crimson header, page on a pale background, content in white cards, white tab bar with the chosen tab in pale red.
- Computer (from 60rem): crimson menu card on the left with the chosen tab in navy, and one white card holding the page, with panels side by side where the design has them.
- Fonts Wix Madefor Display and Instrument Sans, bundled with the app. Mukta stays as the fallback, for names typed in Hindi.
- Drawn icons for arrows, warnings and the sign-in page, in the app's own icon file.
- Batch figures as coloured tiles; low stock, missing setup and waiting counts as tags.

## What stays

- Every feature, both languages, all wording, and the server.
- **Text sizes.** Stitch uses 12 to 14px; supervisors read this on phones in a factory, so ours stay at 15 to 17px.
- The workers table, material table, product chart and guide links, which the dashboard designs leave out.
- Low material as one line under "needs attention", agreed on 25 December.
- Chosen day in the chart: grey background. Stitch paints it the same red as "Fail".
- Chart bars keep today's blue `#3D5A9E`. Next to the new crimson it is easier to tell apart for colour-blind readers than Stitch's navy (measured difference 18.7 against 11.2).
- A visible focus ring on everything.

## In the designs but not in the app

Listed for a later decision, not built:

- Work: each worker's rate beside the name, a "recent" tag, rates in the type-of-work list.
- Stock: a count of waiting corrections on the tab; who sent a correction and when.
- Quality check: pieces left, updated while typing; its own page with a back arrow.
- Material: the worker, number and date on each issue being returned; the material check on the same page.
- Wages: total to pay at the top; earned and paid as table columns on a computer.
- A four-step quick guide inside the app (today the guides are PDFs).

## Known effect

The PDF guides may show the old look and may need new pictures.
