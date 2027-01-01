# Factory register (web app)

The phone app that owners and supervisors use. React, TypeScript and Vite; it talks only to the backend in the folder above. For the backend, sign-in details and hosting, see the [main README](../README.md).

## Start

You need Node.js 24 and the backend running on port 8000 ([how to start it](../README.md#5-getting-started)).

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

| Command | What it does |
|---|---|
| `npm run dev` | Runs the app and updates it as you edit |
| `npm run dev -- --host` | The same, and prints an address for phones on the same Wi-Fi |
| `npm test` | Runs the tests once |
| `npm run build` | Checks the types and writes the finished app to `dist/` |
| `npm run preview` | Serves `dist/` on `http://localhost:4173` |

The browser only calls `/api` on its own address, and Vite passes that on to the backend. If the backend is not on port 8000, name it: `API_URL=http://127.0.0.1:9000 npm run dev`.

## Who sees what

| Page | Address | Owner | Supervisor |
|---|---|---|---|
| Aaj (figures of the day) | `#/today` | first page | no |
| Roz ka hisaab (each worker's day) | `#/report` | yes | yes |
| Kaam, Maal, Production, Stock | `#/work`, `#/material`, `#/production`, `#/stock` | yes | yes, starts on Kaam |
| Paisa (wages and payments) | `#/wages` | yes | only if the owner allows it in Account |
| Account | `#/account` | yes | yes |
| Factory setup | `#/setup` | yes | no |

`src/pages.ts` decides this for the app. The server checks every request again, so hiding a page is never the only protection.

## Where things are

| Path in `src/` | What it holds |
|---|---|
| `App.tsx` | Sign-in, the header, the tabs and which page is shown |
| `screens/` | One file for each page; `screens/setup/` is Factory setup |
| `ui.tsx`, `icons.tsx`, `styles.css` | Shared fields, lists, buttons, icons and all styling |
| `hooks.ts` | Loading (`useLoad`), saving (`useSave`) and the shared lists (`useMasters`) |
| `api.ts` | The only place that calls the server |
| `texts.ts`, `language.ts` | All wording in English and Hinglish, and the language switch |
| `serverErrors.ts` | Hinglish for the server's error messages |
| `helpers.ts`, `lists.ts` | Dates, numbers, rupees and list handling |
| `guide.ts`, `guide/` | The user guide PDFs, one for each screen in each language, and their addresses |
| `slip.ts` | The monthly wage slip and its WhatsApp message |
| `update.ts` | Moving an open app to the newest version |
| `charts.tsx`, `screens/Charts.tsx` | Loading the charts, and drawing them |

## Rules to keep

- **Wording goes in `texts.ts`, in both languages.** A missing Hinglish text stops the build.
- **A new server error needs a rule in `serverErrors.ts`.** Its `source` must match the words in the server's code, and a test checks that.
- **Only `screens/Charts.tsx` may import Recharts.** It is a separate download that only the Aaj page asks for. Importing it elsewhere would make every supervisor download it.
- **The page must work without the charts.** The numbers and day buttons are our own, so they stay when the charts file does not arrive.
- **Design for a 320 px wide phone first,** with buttons big enough for a thumb.
- **A failed refresh must not clear a form or the last figures.** `useLoad` keeps them and shows the error above.

## Tests

The tests sit beside the code as `*.test.ts` and `*.test.tsx`. They check rules and the HTML a screen produces, but do not click or measure anything. After changing a screen, also open it at phone width in both languages.

## Going live

There is no separate frontend hosting. The Docker image builds this folder and the backend serves it from the same address. Merging to `main` publishes the image and updates the live site ([details](../README.md#8-automatic-checks-and-free-hosting)).

An app that is already open updates itself (`src/update.ts`): when someone returns to it and a newer version is live, it reloads. If something is typed, being saved, or a message is showing, it waits until they open another page.
