# "Aaj" redesign: cards, charts and tables

**Status:** approved in conversation on 25 December 2026. Extends `2026-12-25-owner-dashboard-design.md`; its rules still hold unless changed here.

## Why

The owner wants to see how the week is going, which products are made, who worked and which material runs out next, without opening other screens.

## Approaches

1. **Extend the one summary request and draw with plain HTML and CSS (chosen at first).** Small on a weak signal, no new packages.
2. **A chart library (now used for the bars, see Recharts below).** Bigger download for two simple bar charts.
3. **One request for each part.** Slower, and parts can fail separately.

## The page, top to bottom

1. **Needs attention**, as before, but low material is one line: "N size ka maal kam hai". The table below names them.
2. **Four cards**, each opening its screen: made (and the day before), still to check (with passed and failed), work of the day (and workers), total to pay.
3. **7-day chart:** pieces made each day with failed pieces in red, the number above every bar. Tapping a day opens it.
4. **Product chart:** pieces of each product in the same 7 days; the top 5, then the rest together.
5. **Workers of the day:** name, earned that day, balance now. Top 5 by earnings, then a link to Wages.
6. **Material:** pieces the stock will make and how many days it lasts. The 5 scarcest sizes, low ones marked in red and in words, and a button for the other low ones. The attention line leads here.

One column on a phone; charts and tables side by side on a computer.

## Rules

- **The 7 days end today.** Older days are shown in fixed blocks of 7 counted back from today, so tapping a bar never moves the chart.
- **Failed** counts pieces made that day, whenever they were checked.
- **Material looks back 30 days instead of 7,** so a size that ran out is not forgotten after a week. One day's work is the average over the days on which the size was made in the 30 days before today.
- **Low sizes made in the last week come before other low ones,** so finished runs do not hide what is running out now.
- **Days are days of work,** not calendar days, and the page says so.
- **The Work card opens Work only when today is shown,** because that screen starts on today.
- **Days left is rounded down,** so material marked low never shows "3 days".
- An advance is shown as an advance, never as money to pay.
- Cards and earnings show whole rupees. A worker's balance shows paise when there are any. Chart labels shorten from 10,000 (12.5K, 1.2L).
- Phones still open on the previous version keep working: no field of the answer is removed.

## Recharts (added on request, 25 December 2026)

- Recharts draws the bars of the two charts. The cards, tables, names, numbers and day buttons stay our own.
- It is a separate file of about 105 KB (compressed), fetched only by the Aaj page, so supervisors never download it.
- If it does not arrive, the numbers and day buttons still work, with a note and "Phir se karo".

## Not included

Choosing other periods, exports, a database change.
