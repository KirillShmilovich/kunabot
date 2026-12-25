// KunaBot watcher: a Cloudflare Worker that runs every minute and starts the KunaBot GitHub workflow
//   1. when the owner has a challenge to KunaBot waiting (the bot then connects, sees it and answers it);
//   2. when KunaBot's daily 100 bot games are due (GitHub starts its own scheduled runs hours late).
// It never plays, accepts or declines anything itself.
//
// Secrets (Cloudflare dashboard -> kunabot-watcher -> Settings -> Variables and Secrets):
//   LICHESS_TOKEN  KunaBot's Lichess token with only challenge:read
//   GITHUB_TOKEN   fine-grained token for the kunabot repo only, Actions: read and write

const OWNER = "kunakunakuna"; // Lichess id (lowercase) whose challenges wake the bot
const REPO = "KirillShmilovich/kunabot";
const WORKFLOW = "kunabot.yml";
const WAKE = { mode: "available", minutes: "30" };
const DAILY = { mode: "bot-games", minutes: "180", games: "100", parallel: "8" };

const MIN = 60_000;
const DUE_AFTER = 23 * 60 * MIN + 10 * MIN; // since the last play-through ended (it lasts ~45 min): ~24 h in all
const DAILY_RETRY = 60 * MIN; // after a bot-games run that didn't play
const MAX_WAKES = 3; // per 15 minutes, in case runs start but fail

export default {
  async scheduled(event, env) {
    await tick(env, event.scheduledTime);
  },
};

export async function tick(env, now) {
  if (!env.LICHESS_TOKEN || !env.GITHUB_TOKEN) {
    console.log("not set up: add the secrets LICHESS_TOKEN and GITHUB_TOKEN");
    return "not set up";
  }
  // A Lichess problem must not stop the daily games, so note it and carry on.
  let waiting = [];
  try {
    waiting = await ownerChallenges(env);
  } catch (e) {
    console.error(String(e));
  }
  const checkDaily = new Date(now).getUTCMinutes() % 5 === 0;
  if (!waiting.length && !checkDaily) return "idle";

  const runs = await recentRuns(env, now);
  if (runs.some((r) => r.status !== "completed")) return "already running"; // online: it answers challenges itself

  if (waiting.length) {
    const wakes = runs.filter((r) => modeOf(r) === WAKE.mode && now - Date.parse(r.created_at) < 15 * MIN);
    if (wakes.length >= MAX_WAKES) {
      console.error(`challenge ${waiting[0].id} still waiting after ${wakes.length} runs; not starting more for now`);
      return "gave up";
    }
    await dispatch(env, WAKE);
    console.log(`started KunaBot for challenge ${waiting[0].id}`);
    return "woke";
  }
  if (dailyDue(runs, now)) {
    await dispatch(env, DAILY);
    console.log("started the daily bot games");
    return "daily";
  }
  return "idle";
}

/** Live challenges from the owner. The bot itself accepts or declines them (config/config.template.yml). */
async function ownerChallenges(env) {
  const r = await fetch("https://lichess.org/api/challenge", {
    headers: { Authorization: `Bearer ${env.LICHESS_TOKEN}`, Accept: "application/json", "User-Agent": "kunabot-watcher" },
    signal: AbortSignal.timeout(15_000),
  });
  if (!r.ok) throw new Error(`Lichess challenge list: HTTP ${r.status}`);
  const list = (await r.json()).in ?? [];
  return list.filter((c) => c.challenger?.id === OWNER && c.status === "created");
}

/** The workflow's runs of the last 25 hours, newest first. */
async function recentRuns(env, now) {
  const since = new Date(now - 25 * 60 * MIN).toISOString().slice(0, 19) + "Z";
  const r = await github(env, "GET", `/actions/workflows/${WORKFLOW}/runs?per_page=30&created=${encodeURIComponent(">=" + since)}`);
  if (!r.ok) throw new Error(`GitHub run list: HTTP ${r.status}`);
  return (await r.json()).workflow_runs;
}

/** The workflow's run-name is its mode; GitHub's own scheduled runs are always bot-games. */
function modeOf(run) {
  return run.event === "schedule" ? DAILY.mode : run.display_title;
}

export function dailyDue(runs, now) {
  const games = runs.filter((r) => modeOf(r) === DAILY.mode);
  // A run that finds no games available ends in about a minute; one that plays takes much longer.
  const played = games.filter((r) => Date.parse(r.updated_at) - Date.parse(r.run_started_at) > 10 * MIN);
  if (played.some((r) => now - Date.parse(r.updated_at) < DUE_AFTER)) return false;
  return !games.some((r) => now - Date.parse(r.created_at) < DAILY_RETRY);
}

async function dispatch(env, inputs) {
  const start = () => github(env, "POST", `/actions/workflows/${WORKFLOW}/dispatches`, { ref: "main", inputs });
  let r = await start();
  if (!r.ok) {
    // GitHub disables the workflow after 60 days without commits. Undo that, but not a pause by the owner.
    const w = await github(env, "GET", `/actions/workflows/${WORKFLOW}`);
    if (w.ok && (await w.json()).state === "disabled_inactivity") {
      await github(env, "PUT", `/actions/workflows/${WORKFLOW}/enable`);
      r = await start();
    }
  }
  if (!r.ok) throw new Error(`GitHub workflow start: HTTP ${r.status} ${(await r.text()).slice(0, 200)}`);
}

function github(env, method, path, body) {
  return fetch(`https://api.github.com/repos/${REPO}${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "kunabot-watcher",
    },
    body: body && JSON.stringify(body),
    signal: AbortSignal.timeout(15_000),
  });
}
