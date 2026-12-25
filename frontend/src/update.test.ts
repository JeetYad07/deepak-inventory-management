import { describe, expect, it, vi } from "vitest";
import { appScript, createUpdater } from "./update";

const OLD = "/assets/index-aaa.js";
const NEW = "/assets/index-bbb.js";

function setUp(found: string | null | Error = NEW, { quiet = true, takes = 0 } = {}) {
  const state = { quiet, found, clock: 0 };
  const reload = vi.fn();
  const updater = createUpdater({
    running: OLD,
    latest: async () => {
      state.clock += takes;
      if (state.found instanceof Error) throw state.found;
      return state.found ?? undefined;
    },
    quiet: () => state.quiet,
    reload,
    now: () => state.clock,
  });
  return { updater, reload, state };
}

describe("the version a page belongs to", () => {
  it("is the name of its script", () => {
    expect(appScript(`<script type="module" crossorigin src="${NEW}"></script>`)).toBe(NEW);
  });
  it("is unknown for any other page, such as a Wi-Fi sign-in or a server that is waking up", () => {
    expect(appScript("<html>Please log in</html>")).toBeUndefined();
  });
});

describe("coming back to the app", () => {
  it("reloads when there is a newer version", async () => {
    const { updater, reload } = setUp();
    await updater.returned();
    expect(reload).toHaveBeenCalledExactlyOnceWith(NEW);
  });
  it.each([["the same version", OLD], ["an unknown page", null], ["no signal", new Error("offline")]])(
    "does nothing for %s",
    async (_, found) => {
      const { updater, reload } = setUp(found);
      await updater.returned();
      updater.moved();
      expect(reload).not.toHaveBeenCalled();
    },
  );
  it("keeps what is typed, and updates once the person moves to another page", async () => {
    const { updater, reload } = setUp();
    updater.typed();
    await updater.returned();
    await updater.returned();
    expect(reload).not.toHaveBeenCalled();
    updater.moved();
    expect(reload).toHaveBeenCalledOnce();
  });
  it("waits while something is being saved or a message is showing", async () => {
    const { updater, reload, state } = setUp(NEW, { quiet: false });
    await updater.returned();
    updater.moved();
    expect(reload).not.toHaveBeenCalled();
    state.quiet = true;
    updater.moved();
    expect(reload).toHaveBeenCalledOnce();
  });
  it("does not surprise someone already reading when the answer was slow", async () => {
    const { updater, reload } = setUp(NEW, { takes: 5000 });
    await updater.returned();
    expect(reload).not.toHaveBeenCalled();
    updater.moved();
    expect(reload).toHaveBeenCalledOnce();
  });
});
