"use strict";

// Client Atelier : flux SSE, citations, carte de validation, panneau Coulisses.

const $ = (sel, root = document) => root.querySelector(sel);
const el = (tag, cls) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  return n;
};
const uuid = () =>
  (crypto.randomUUID && crypto.randomUUID()) ||
  "c-" + Math.random().toString(16).slice(2) + Date.now().toString(16);

const SUGGESTIONS = {
  employe: [
    ["Combien de jours de télétravail par semaine ?", "Ce que dit la charte de télétravail."],
    ["Il me reste combien de jours de congés ?", "Votre solde personnel."],
    ["Mon VPN se déconnecte tout le temps", "Le support informatique peut ouvrir un ticket."],
  ],
  sav: [
    ["Où en est la commande 4521 ?", "Statut et date de livraison."],
    ["Quel est le plafond pour un repas de midi ?", "Les règles de notes de frais."],
    ["Comment réinitialiser un mot de passe ?", "La procédure informatique."],
  ],
  it_admin: [
    ["Quelle est la politique de mot de passe ?", "Longueur, renouvellement, double authentification."],
    ["Mon imprimante est en panne", "Préparer un ticket à valider."],
    ["Où en est mon ticket d'audit des accès ?", "Consulter les tickets existants."],
  ],
};

const state = {
  profiles: [],
  current: null,
  conversations: [],
  activeId: null,
  streaming: false,
  controller: null,
  sources: {}, // numero -> source, par conversation active
};

const app = $("#app");
const threadInner = $("#thread-inner");
const input = $("#input");
const sendBtn = $("#send");

// ---------- initialisation ----------
async function init() {
  initTheme();
  wireControls();
  try {
    const res = await fetch("/v1/profiles");
    state.profiles = await res.json();
  } catch {
    showFatal("Impossible de joindre le serveur. Lancez l'application, puis rechargez.");
    return;
  }
  renderProfiles();
  selectProfile(state.profiles[0]);
}

function renderProfiles() {
  const box = $("#profiles");
  box.innerHTML = "";
  const label = { employe: "Employée", sav: "Service client", it_admin: "Administration" };
  for (const p of state.profiles) {
    const b = el("button", "profile");
    b.type = "button";
    b.setAttribute("aria-pressed", "false");
    b.innerHTML = `<span class="avatar">${initials(p.nom)}</span>
      <span class="who"><b>${escapeHtml(p.nom)}</b><span>${label[p.role] || p.role}</span></span>`;
    b.addEventListener("click", () => selectProfile(p));
    b.dataset.key = p.key;
    box.appendChild(b);
  }
}

function selectProfile(p) {
  state.current = p;
  for (const b of document.querySelectorAll(".profile"))
    b.setAttribute("aria-pressed", String(b.dataset.key === p.key));
  $("#role-note").textContent = "Droits appliqués côté serveur";
  newConversation();
}

// ---------- conversations ----------
function newConversation() {
  const conv = { id: uuid(), title: "Nouvelle conversation", turns: [] };
  state.conversations.unshift(conv);
  state.activeId = conv.id;
  state.sources = {};
  renderConvList();
  renderThread();
  closeDrawer();
}

function activeConv() {
  return state.conversations.find((c) => c.id === state.activeId);
}

function renderConvList() {
  const list = $("#conv-list");
  list.innerHTML = "";
  for (const c of state.conversations) {
    const b = el("button", "conv");
    b.type = "button";
    b.textContent = c.title;
    b.setAttribute("aria-current", String(c.id === state.activeId));
    b.addEventListener("click", () => {
      state.activeId = c.id;
      renderConvList();
      renderThread();
      closeDrawer();
    });
    list.appendChild(b);
  }
}

// ---------- rendu du fil ----------
function renderThread() {
  const conv = activeConv();
  threadInner.innerHTML = "";
  if (!conv || conv.turns.length === 0) {
    renderEmpty();
    return;
  }
  for (const t of conv.turns) renderTurn(t);
  scrollDown();
}

function renderEmpty() {
  const wrap = el("div", "empty");
  const sugg = SUGGESTIONS[state.current.role] || [];
  wrap.innerHTML = `<h2>Bonjour ${escapeHtml(firstName(state.current.nom))}.</h2>
    <p>Posez une question sur les ressources humaines, le suivi des commandes ou l'informatique. Les réponses citent leurs sources, et toute action est validée avant d'être exécutée.</p>
    <div class="suggestions"></div>`;
  const box = $(".suggestions", wrap);
  for (const [q, hint] of sugg) {
    const b = el("button", "suggestion");
    b.type = "button";
    b.innerHTML = `<b>${escapeHtml(q)}</b><span>${escapeHtml(hint)}</span>`;
    b.addEventListener("click", () => submitMessage(q));
    box.appendChild(b);
  }
  threadInner.appendChild(wrap);
}

function renderTurn(t) {
  if (t.role === "user") {
    const d = el("div", "turn user");
    const block = el("div", "block");
    block.textContent = t.content;
    d.appendChild(block);
    threadInner.appendChild(d);
    return d;
  }
  const d = el("div", "turn agent");
  const meta = el("div", "meta");
  meta.textContent = t.assistant || "Atelier";
  const prose = el("div", "prose");
  d.appendChild(meta);
  d.appendChild(prose);
  threadInner.appendChild(d);
  d._prose = prose;
  d._meta = meta;
  return d;
}

// ---------- envoi et flux ----------
async function submitMessage(text) {
  const message = (text ?? input.value).trim();
  if (!message || state.streaming) return;
  const conv = activeConv();
  if (conv.turns.length === 0) {
    conv.title = message.length > 40 ? message.slice(0, 40) + "…" : message;
    renderConvList();
  }
  input.value = "";
  autoGrow();
  state.sources = {};
  conv.turns.push({ role: "user", content: message });
  if (threadInner.querySelector(".empty")) threadInner.innerHTML = "";
  renderTurn({ role: "user", content: message });

  const agentTurn = renderTurn({ role: "agent", assistant: "" });
  startStreaming();
  resetCoulisses();

  const ctx = { raw: "", agentTurn, done: false, approvalPending: false };
  const skeleton = showSkeleton(agentTurn._prose);

  try {
    await streamSSE(
      "/v1/chat",
      { conversation_id: conv.id, message },
      (ev) => handleEvent(ev, ctx, skeleton),
    );
  } catch (err) {
    if (err.name !== "AbortError") showError(agentTurn._prose, ctx);
  }
  stopStreaming();
  if (!ctx.done && !ctx.approvalPending) finalizeProse(ctx);
}

function handleEvent(ev, ctx, skeleton) {
  const { type } = ev;
  if (type === "route") {
    setAssistantTag(ev.value);
    ctx.agentTurn._meta.textContent = routeLabel(ev.value);
    addStep(ctx, `Routage vers « ${routeLabel(ev.value)} »`);
  } else if (type === "token") {
    if (skeleton.parentNode) skeleton.remove();
    ctx.raw += ev.value;
    ctx.agentTurn._prose.textContent = ctx.raw;
    ctx.agentTurn._prose.classList.add("caret");
    scrollDown();
  } else if (type === "source") {
    state.sources[ev.value.numero] = ev.value;
    addPassage(ev.value);
  } else if (type === "tool") {
    addStep(ctx, `Outil ${ev.value.nom}`, ev.value.ok);
  } else if (type === "approval_required") {
    if (skeleton.parentNode) skeleton.remove();
    ctx.approvalPending = true;
    renderApproval(ev.value, ctx);
  } else if (type === "paused") {
    // En attente de la décision humaine : rien à faire de plus.
  } else if (type === "done") {
    ctx.done = true;
    if (skeleton.parentNode) skeleton.remove();
    if (ev.assistant) ctx.agentTurn._meta.textContent = ev.assistant;
    finalizeProse(ctx);
    updateMetrics(ev);
    persistAgentTurn(ctx, ev);
  } else if (type === "error") {
    if (skeleton.parentNode) skeleton.remove();
    ctx.agentTurn._prose.classList.remove("caret");
    const n = el("div", "notice");
    n.textContent = ev.message || "Une erreur est survenue, réessayez.";
    ctx.agentTurn._prose.appendChild(n);
  }
}

// Transforme le texte brut en prose avec citations cliquables.
function finalizeProse(ctx) {
  const prose = ctx.agentTurn._prose;
  prose.classList.remove("caret");
  prose.innerHTML = "";
  const p = el("p");
  const parts = ctx.raw.split(/(\[\d+\])/g);
  for (const part of parts) {
    const m = part.match(/^\[(\d+)\]$/);
    if (m && state.sources[m[1]]) {
      const n = m[1];
      const btn = el("button", "cite");
      btn.type = "button";
      btn.textContent = n;
      btn.setAttribute("aria-expanded", "false");
      btn.setAttribute("aria-label", `Source ${n}`);
      btn.addEventListener("click", () => toggleSource(prose, btn, n));
      p.appendChild(btn);
    } else {
      p.appendChild(document.createTextNode(part));
    }
  }
  prose.appendChild(p);
}

function toggleSource(prose, btn, n) {
  const open = btn.getAttribute("aria-expanded") === "true";
  prose.querySelectorAll(".source-card").forEach((c) => c.remove());
  prose.querySelectorAll(".cite").forEach((c) => c.setAttribute("aria-expanded", "false"));
  if (open) return;
  btn.setAttribute("aria-expanded", "true");
  const s = state.sources[n];
  const card = el("div", "source-card");
  card.innerHTML = `<div class="head"><span class="doc">${escapeHtml(s.document)}</span><span>${escapeHtml(s.section)} · p.${s.page}</span></div>
    <div class="excerpt">${escapeHtml(s.extrait)}</div>`;
  prose.appendChild(card);
}

function persistAgentTurn(ctx, ev) {
  activeConv().turns.push({
    role: "agent",
    content: ctx.raw,
    assistant: ev.assistant || "Atelier",
    sources: { ...state.sources },
  });
}

// ---------- carte de validation ----------
function renderApproval(appr, ctx) {
  const card = el("div", "approval");
  card.innerHTML = `
    <div class="head"><svg aria-hidden="true" width="15" height="15"><use href="#i-ticket" /></svg> Création d'un ticket, votre validation est requise</div>
    <div class="body">
      <div class="field"><label>Titre</label><input id="ap-titre" /></div>
      <div class="field"><label>Description</label><textarea id="ap-desc"></textarea></div>
      <div class="field"><label>Priorité</label>
        <select id="ap-prio">
          <option value="basse">Basse</option>
          <option value="normale">Normale</option>
          <option value="haute">Haute</option>
        </select>
      </div>
      <div class="actions">
        <button class="btn ghost" type="button" id="ap-cancel">Annuler</button>
        <button class="btn primary" type="button" id="ap-create">Créer le ticket</button>
      </div>
    </div>`;
  ctx.agentTurn.appendChild(card);
  $("#ap-titre", card).value = appr.titre || "";
  $("#ap-desc", card).value = appr.description || "";
  $("#ap-prio", card).value = appr.priorite || "normale";
  scrollDown();

  const decide = async (approved) => {
    card.classList.add("done");
    const decision = {
      approved,
      titre: $("#ap-titre", card).value,
      description: $("#ap-desc", card).value,
      priorite: $("#ap-prio", card).value,
    };
    const confTurn = renderTurn({ role: "agent", assistant: "Support informatique" });
    const cctx = { raw: "", agentTurn: confTurn, done: false, approvalPending: false };
    startStreaming();
    const sk = showSkeleton(confTurn._prose);
    try {
      await streamSSE("/v1/approvals/" + appr.id, decision, (e) => handleEvent(e, cctx, sk));
    } catch (err) {
      if (err.name !== "AbortError") showError(confTurn._prose, cctx);
    }
    stopStreaming();
    if (!cctx.done) finalizeProse(cctx);
  };
  $("#ap-create", card).addEventListener("click", () => decide(true));
  $("#ap-cancel", card).addEventListener("click", () => decide(false));
}

// ---------- SSE sur fetch ----------
async function streamSSE(url, body, onEvent) {
  state.controller = new AbortController();
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-API-Key": state.current.key },
    body: JSON.stringify(body),
    signal: state.controller.signal,
  });
  if (res.status === 429) {
    onEvent({ type: "error", message: "Trop de requêtes d'affilée, patientez une minute." });
    return;
  }
  if (!res.ok || !res.body) {
    onEvent({ type: "error", message: "Le serveur a renvoyé une erreur, réessayez." });
    return;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split(/\r?\n\r?\n/);
    buffer = frames.pop();
    for (const frame of frames) {
      let data = null;
      for (const line of frame.split(/\r?\n/)) {
        if (line.startsWith("data:")) data = line.slice(5).trim();
      }
      if (data) {
        try {
          onEvent(JSON.parse(data));
        } catch {
          /* trame ignorée */
        }
      }
    }
  }
}

// ---------- Coulisses ----------
function resetCoulisses() {
  const body = $("#coulisses-body");
  body.innerHTML = `
    <div class="metric-grid">
      <div class="metric"><div class="k">Latence</div><div class="v" id="m-lat">—</div></div>
      <div class="metric"><div class="k">Jetons</div><div class="v" id="m-tok">—</div></div>
      <div class="metric"><div class="k">Coût estimé</div><div class="v" id="m-cost">—</div></div>
      <div class="metric"><div class="k">Assistant</div><div class="v" id="m-assist" style="font-size:1rem">—</div></div>
    </div>
    <div class="cou-section"><h4>Déroulé</h4><div class="timeline" id="m-steps"></div></div>
    <div class="cou-section"><h4>Passages utilisés</h4><div id="m-passages"><p class="cou-empty">Aucun passage pour l'instant.</p></div></div>
    <div class="cou-section" id="m-flags-wrap" hidden><h4>Signalements</h4><div id="m-flags"></div></div>`;
}

function addStep(ctx, label, ok) {
  const steps = $("#m-steps");
  if (!steps) return;
  const s = el("div", "step");
  const cls = ok === undefined ? "" : ok ? "ok" : "ko";
  s.innerHTML = `<span class="dot ${cls}"></span><span>${escapeHtml(label)}</span>`;
  steps.appendChild(s);
}

function addPassage(src) {
  const box = $("#m-passages");
  if (!box) return;
  if (box.querySelector(".cou-empty")) box.innerHTML = "";
  const p = el("div", "passage");
  p.innerHTML = `<div class="ref">[${src.numero}] ${escapeHtml(src.document)} · p.${src.page} · score ${src.score}</div>${escapeHtml(truncate(src.extrait, 180))}`;
  box.appendChild(p);
}

function updateMetrics(ev) {
  const u = ev.usage || {};
  setText("#m-lat", ev.latence_ms != null ? ev.latence_ms + " ms" : "—");
  setText("#m-tok", (u.prompt_tokens || 0) + (u.output_tokens || 0));
  setText("#m-cost", formatCost(u.cost_eur || 0));
  setText("#m-assist", ev.assistant || routeLabel(ev.route));
  const flags = (ev.flags || []).filter((f) => f !== "pii" && !f.startsWith("pii:"));
  if (flags.length) {
    $("#m-flags-wrap").hidden = false;
    $("#m-flags").innerHTML = flags
      .map((f) => `<span class="tag-flag">${escapeHtml(f)}</span>`)
      .join("");
  }
}

// ---------- commandes d'interface ----------
function wireControls() {
  $("#composer").addEventListener("submit", (e) => {
    e.preventDefault();
    if (state.streaming) stopGeneration();
    else submitMessage();
  });
  input.addEventListener("input", autoGrow);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitMessage();
    }
  });
  $("#new-conv").addEventListener("click", newConversation);
  $("#menu-btn").addEventListener("click", () => app.dataset.drawer = app.dataset.drawer === "open" ? "closed" : "open");
  $("#scrim").addEventListener("click", () => {
    app.dataset.drawer = "closed";
    app.dataset.coulisses = "closed";
    syncCoulissesBtn();
  });
  $("#coulisses-btn").addEventListener("click", toggleCoulisses);
  $("#coulisses-close").addEventListener("click", toggleCoulisses);
  $("#theme-toggle").addEventListener("click", toggleTheme);
}

function toggleCoulisses() {
  app.dataset.coulisses = app.dataset.coulisses === "open" ? "closed" : "open";
  syncCoulissesBtn();
}
function syncCoulissesBtn() {
  $("#coulisses-btn").setAttribute("aria-pressed", String(app.dataset.coulisses === "open"));
}
function closeDrawer() {
  app.dataset.drawer = "closed";
}

function startStreaming() {
  state.streaming = true;
  sendBtn.innerHTML = '<svg aria-hidden="true"><use href="#i-stop" /></svg>';
  sendBtn.setAttribute("aria-label", "Arrêter la génération");
}
function stopStreaming() {
  state.streaming = false;
  state.controller = null;
  sendBtn.innerHTML = '<svg aria-hidden="true"><use href="#i-send" /></svg>';
  sendBtn.setAttribute("aria-label", "Envoyer");
}
function stopGeneration() {
  if (state.controller) state.controller.abort();
  stopStreaming();
}

// ---------- thème ----------
function initTheme() {
  const saved = localStorage.getItem("atelier-theme");
  const theme = saved || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  document.documentElement.dataset.theme = theme;
  updateThemeIcon(theme);
}
function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  localStorage.setItem("atelier-theme", next);
  updateThemeIcon(next);
}
function updateThemeIcon(theme) {
  $("#theme-icon").setAttribute("href", theme === "dark" ? "#i-sun" : "#i-moon");
}

// ---------- utilitaires ----------
function showSkeleton(prose) {
  const sk = el("div", "skeleton");
  sk.innerHTML = '<div class="sk-line" style="width:90%"></div><div class="sk-line" style="width:70%"></div><div class="sk-line" style="width:80%"></div>';
  prose.after(sk);
  return sk;
}
function showError(prose, ctx) {
  prose.classList.remove("caret");
  const n = el("div", "notice");
  n.textContent = "La connexion a été interrompue. Vérifiez que le serveur tourne, puis réessayez.";
  prose.appendChild(n);
}
function showFatal(msg) {
  threadInner.innerHTML = `<div class="empty"><h2>Service indisponible</h2><p>${escapeHtml(msg)}</p></div>`;
}
function setAssistantTag(route) {
  const tag = $("#assistant-tag");
  if (route === "refus" || route === "accueil") {
    tag.hidden = true;
    return;
  }
  tag.hidden = false;
  $("span", tag).textContent = routeLabel(route);
}
function routeLabel(r) {
  return {
    rh: "Ressources humaines",
    commandes: "Commandes",
    it: "Support informatique",
    accueil: "Accueil",
    refus: "Hors périmètre",
  }[r] || r;
}
function autoGrow() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 144) + "px";
}
function scrollDown() {
  const thread = $("#thread");
  thread.scrollTop = thread.scrollHeight;
}
function setText(sel, v) {
  const n = $(sel);
  if (n) n.textContent = v;
}
function initials(name) {
  return name.split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
}
function firstName(name) {
  return name.split(/\s+/)[0];
}
function truncate(s, n) {
  return s.length > n ? s.slice(0, n) + "…" : s;
}
function formatCost(eur) {
  if (!eur) return "0 €";
  if (eur < 0.01) return "< 0,01 €";
  return eur.toFixed(2).replace(".", ",") + " €";
}
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

init();
