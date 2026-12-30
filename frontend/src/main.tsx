import "@fontsource/instrument-sans/latin-400.css";
import "@fontsource/instrument-sans/latin-600.css";
import "@fontsource/instrument-sans/latin-700.css";
import "@fontsource/wix-madefor-display/latin-600.css";
import "@fontsource/wix-madefor-display/latin-700.css";
// For what the others cannot write, such as Hindi
import "@fontsource/mukta/400.css";
import "@fontsource/mukta/600.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
