import { afterEach, describe, expect, it, vi } from "vitest";
import { useAuth } from "./auth";

const reply = (status: number, body: unknown) =>
  vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status })));

afterEach(() => vi.unstubAllGlobals());

describe("login state", () => {
  it("asks for the password when the server requires it", async () => {
    vi.stubGlobal("fetch", reply(200, { required: true, authenticated: false }));
    await useAuth.getState().check();
    expect(useAuth.getState().state).toBe("login");
    expect(useAuth.getState().required).toBe(true);
  });

  it("shows the server's reason on a refused login, and opens the app on success", async () => {
    vi.stubGlobal("fetch", reply(429, { detail: "Too many failed logins: wait a minute" }));
    expect(await useAuth.getState().login("x")).toBe("Too many failed logins: wait a minute");
    vi.stubGlobal("fetch", reply(200, { detail: "ok" }));
    expect(await useAuth.getState().login("right")).toBeNull();
    expect(useAuth.getState().state).toBe("ok");
  });

  it("goes straight in when the server runs without a password", async () => {
    vi.stubGlobal("fetch", reply(200, { required: false, authenticated: true }));
    await useAuth.getState().check();
    expect(useAuth.getState().state).toBe("ok");
  });
});
