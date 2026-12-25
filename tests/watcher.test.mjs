// Watcher tests with a fake Lichess and GitHub (no network, no tokens):  node --test tests/watcher.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";
import { tick } from "../watcher/worker.js";

const NOW = Date.parse("2026-12-25T12:03:00Z"); // not a multiple of 5 minutes: only challenges are checked
const DAILY_NOW = Date.parse("2026-12-25T12:05:00Z");
const env = { LICHESS_TOKEN: "l", GITHUB_TOKEN: "g" };
const mine = { id: "abc", status: "created", challenger: { id: "kunakunakuna" } };
const run = (title, agoMin, lastedMin, o = {}) => ({
  display_title: title, event: "workflow_dispatch", status: "completed",
  created_at: new Date(DAILY_NOW - agoMin * 6e4).toISOString(),
  run_started_at: new Date(DAILY_NOW - agoMin * 6e4).toISOString(),
  updated_at: new Date(DAILY_NOW - (agoMin - lastedMin) * 6e4).toISOString(), ...o,
});
const played = run("bot-games", 600, 46);

async function go({ challenges = [], runs = [played], now = NOW, lichess = 200, state = "active", e = env }) {
  const started = [];
  let enabled = state === "active", calls = 0;
  globalThis.fetch = async (url, { method = "GET", headers, body } = {}) => {
    calls++;
    assert.equal(headers.Authorization, url.startsWith("https://lichess.org/") ? "Bearer l" : "Bearer g");
    if (url.startsWith("https://lichess.org/")) return Response.json({ in: challenges, out: [] }, { status: lichess });
    if (method === "PUT") { enabled = true; return new Response(null, { status: 204 }); }
    if (url.endsWith("/dispatches")) {
      if (!enabled) return new Response("disabled", { status: 422 });
      started.push(JSON.parse(body).inputs); return new Response(null, { status: 204 });
    }
    if (url.includes("/runs?")) return Response.json({ workflow_runs: runs });
    return Response.json({ state });
  };
  let result; try { result = await tick(e, now); } catch (err) { result = err; }
  return { result, started, calls };
}

test("quiet minute: one Lichess request, nothing started", async () => {
  assert.deepEqual(await go({}), { result: "idle", started: [], calls: 1 });
});
test("owner's challenge wakes the bot", async () => {
  assert.deepEqual((await go({ challenges: [mine] })).started, [{ mode: "available", minutes: "30" }]);
});
test("someone else's or a stale challenge does not", async () => {
  const challenges = [{ ...mine, challenger: { id: "stranger" } }, { ...mine, challenger: null }, { ...mine, status: "offline" }];
  assert.equal((await go({ challenges })).result, "idle");
});
test("no second run while one is running or queued", async () => {
  for (const status of ["in_progress", "queued", "pending"])
    assert.deepEqual((await go({ challenges: [mine], runs: [run("available", 1, 1, { status })] })).started, []);
});
test("gives up after 3 wakes in 15 minutes", async () => {
  const w = [2, 5, 8].map((m) => run("available", m, 1));
  assert.equal((await go({ challenges: [mine], runs: w })).result, "gave up");
  assert.equal((await go({ challenges: [mine], runs: w.slice(1) })).result, "woke");
});
test("daily games: due ~24 h after the last play-through, not before", async () => {
  const at = (ago) => go({ now: DAILY_NOW, runs: [run("bot-games", ago, 46)] });
  assert.equal((await at(23 * 60 + 50)).result, "idle");
  assert.deepEqual((await at(24 * 60)).started, [{ mode: "bot-games", minutes: "180", games: "100", parallel: "8" }]);
  assert.equal((await go({ now: DAILY_NOW, runs: [] })).result, "daily");
});
test("daily games: GitHub's own scheduled runs count, wake runs don't", async () => {
  assert.equal((await go({ now: DAILY_NOW, runs: [run("KunaBot", 600, 46, { event: "schedule" })] })).result, "idle");
  assert.equal((await go({ now: DAILY_NOW, runs: [run("available", 600, 46)] })).result, "daily");
});
test("daily games: waits an hour after a run that found none available", async () => {
  assert.equal((await go({ now: DAILY_NOW, runs: [run("bot-games", 30, 1)] })).result, "idle");
  assert.equal((await go({ now: DAILY_NOW, runs: [run("bot-games", 61, 1)] })).result, "daily");
});
test("daily games still start when Lichess's challenge list fails", async () => {
  assert.equal((await go({ now: DAILY_NOW, runs: [], lichess: 503 })).result, "daily");
});
test("re-enables a workflow GitHub paused for inactivity, never one the owner paused", async () => {
  assert.equal((await go({ challenges: [mine], state: "disabled_inactivity" })).started.length, 1);
  const paused = await go({ challenges: [mine], state: "disabled_manually" });
  assert.equal(paused.started.length, 0);
  assert.match(String(paused.result), /HTTP 422/);
});
test("without its secrets it makes no requests", async () => {
  assert.deepEqual(await go({ e: {} }), { result: "not set up", started: [], calls: 0 });
});
