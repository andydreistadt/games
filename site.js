// Fills in the front page and each game's page, from the files each game publishes.
// Everything from those files goes in as text, never as HTML.

const ROOT = new URL("/games/", location.href);
const GOOD_NAME = /^[a-z0-9-]+$/;

const byId = (id) => document.getElementById(id);

async function read(url) {
  const reply = await fetch(url, { cache: "no-cache" });
  if (!reply.ok) throw new Error(`${url} answered ${reply.status}`);
  return reply.json();
}

function make(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}

// A link from a game's file, as a full address. Only web addresses are allowed.
function address(link, folder) {
  const url = new URL(link, folder);
  if (url.protocol !== "https:" && url.protocol !== "http:") throw new Error(`Bad link: ${link}`);
  return url.href;
}

function button(text, href, isMain) {
  const link = make("a", text, isMain ? "button main" : "button");
  link.href = href;
  return link;
}

function day(date) {
  const parsed = new Date(`${date}T12:00:00`);
  if (isNaN(parsed)) return String(date);
  return parsed.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
}

function versionLine(game) {
  if (!game.version) return "";
  return game.date ? `Version ${game.version}, ${day(game.date)}` : `Version ${game.version}`;
}

async function card(name) {
  const folder = new URL(`${name}/`, ROOT);
  const game = await read(new URL("game.json", folder));
  const all = make("article", "", "card");
  if (game.picture) {
    const picture = make("img");
    picture.src = address(game.picture, folder);
    picture.alt = "";
    all.append(picture);
  }
  const words = make("div", "", "words");
  words.append(make("h2", game.name), make("p", game.line));
  const version = versionLine(game);
  if (version) {
    const line = make("p", version, "quiet");
    if (game.changelog) {
      const changes = make("a", "What's changed");
      changes.href = new URL("#changes", folder).href;
      line.append(". ", changes);
    }
    words.append(line);
  }
  const buttons = make("p", "", "buttons");
  const play = button("Play", address(game.play, folder), true);
  play.setAttribute("aria-label", `Play ${game.name}`);
  buttons.append(play);
  if (game.app) buttons.append(button("Get the Android app", new URL("#android", folder).href));
  words.append(buttons);
  all.append(words);
  return all;
}

async function front() {
  const names = (await read(new URL("games.json", ROOT))).filter((name) => GOOD_NAME.test(name));
  // A game that can't be read is left out, and the rest still show.
  const cards = await Promise.allSettled(names.map(card));
  for (const result of cards) {
    if (result.status === "fulfilled") byId("games").append(result.value);
    else console.warn(result.reason);
  }
  if (!byId("games").children.length) throw new Error("No game could be read");
}

function showChanges(versions) {
  for (const version of versions) {
    byId("versions").append(make("h3", version.title));
    byId("versions").append(make("p", versionLine(version), "quiet"));
    const list = make("ul");
    for (const change of version.changes) list.append(make("li", change));
    byId("versions").append(list);
  }
  byId("changes").hidden = false;
}

async function showSize(app) {
  const reply = await fetch(app, { method: "HEAD" });
  const bytes = Number(reply.headers.get("content-length"));
  if (reply.ok && bytes) byId("size").textContent = `${Math.round(bytes / 1e6)} MB`;
}

async function gamePage() {
  const folder = new URL("./", location.href);
  const game = await read(new URL("game.json", folder));
  document.title = game.name;
  byId("name").textContent = game.name;
  byId("line").textContent = game.line;
  byId("version").textContent = versionLine(game);
  byId("play").href = address(game.play, folder);
  if (game.picture) byId("picture").src = address(game.picture, folder);
  else byId("picture").remove();
  if (game.app) {
    const app = address(game.app, folder);
    byId("app").href = app;
    byId("file").textContent = app.split("/").pop();
    byId("to-app").hidden = false;
    byId("android").hidden = false;
    showSize(app).catch(() => {});
  }
  byId("game").hidden = false;
  if (game.changelog) {
    try {
      showChanges((await read(new URL(game.changelog, folder))).versions);
    } catch (error) {
      console.warn(error);
    }
  }
  // The part of the page the link asked for wasn't there yet when the browser looked.
  if (location.hash.length > 1) byId(location.hash.slice(1))?.scrollIntoView();
}

const page = document.body.dataset.page === "front" ? front : gamePage;
page()
  .catch((error) => {
    console.error(error);
    byId("trouble").hidden = false;
  })
  .finally(() => document.body.setAttribute("data-ready", ""));
