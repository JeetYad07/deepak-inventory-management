import poster from "./guide/video/poster.jpg";
import video from "./guide/video/factory-register.mp4";
import pagesPoster from "./guide/video/kaunsa-page-kab.jpg";
import pagesVideo from "./guide/video/kaunsa-page-kab.mp4";
import type { Language } from "./language";
import { TAB_IDS } from "./pages";

/** One guide for each screen, and one with everything. Made by factory-guide/make.sh, outside this repository. */
export const GUIDES = ["login", "today", ...TAB_IDS, "account", "setup", "full-guide"] as const;
export type Guide = (typeof GUIDES)[number];

// Only the addresses are part of the app. A PDF is downloaded when someone opens it
export const FILES = import.meta.glob<string>("./guide/*/*.pdf", { eager: true, query: "?url", import: "default" });

export const guideUrl = (guide: Guide, language: Language) => FILES[`./guide/${language}/${guide}.pdf`];

/** The whole app in one Hindi video, for both languages. Nothing but the picture is fetched until someone presses play. */
export const VIDEO = { url: video, poster, fileName: "factory-register.mp4" };

/** Why and when to use each page, told with one order. Made by factory-guide/tabs-video/make.sh, outside this repository. */
export const PAGES_VIDEO = { url: pagesVideo, poster: pagesPoster, fileName: "kaunsa-page-kab.mp4" };
