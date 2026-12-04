const ASSETS = __ASSETS__;
const SEED_ACTIVITIES = __SEED__;
const COOKIE = "praca_session";
const SESSION_TTL = 7 * 24 * 60 * 60;
const PASSWORD_ITERATIONS = 210000;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function json(value, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(value), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      ...extraHeaders,
    },
  });
}

function apiError(message, status = 400) {
  throw new ApiError(status, message);
}

async function readJson(request) {
  const text = await request.text();
  if (text.length > 20000) apiError("O envio excede o tamanho permitido.", 413);
  try {
    return JSON.parse(text || "{}");
  } catch {
    apiError("Envie os dados em formato válido.");
  }
}

function checkSameOrigin(request) {
  const origin = request.headers.get("Origin");
  if (!origin) return;
  try {
    if (new URL(origin).origin !== new URL(request.url).origin) {
      apiError("Origem da solicitação inválida.", 403);
    }
  } catch {
    apiError("Origem da solicitação inválida.", 403);
  }
}

async function rateLimit(env, request, route, limit, periodSeconds) {
  const ip = request.headers.get("CF-Connecting-IP") || "unknown";
  const key = route + ":" + ip.slice(0, 100);
  const slot = Math.floor(Date.now() / 1000 / periodSeconds);
  await env.DB.prepare(
    "INSERT INTO rate_limits (rate_key, window_slot, hit_count) VALUES (?, ?, 1) " +
      "ON CONFLICT(rate_key) DO UPDATE SET " +
      "hit_count = CASE WHEN rate_limits.window_slot = excluded.window_slot " +
      "THEN rate_limits.hit_count + 1 ELSE 1 END, window_slot = excluded.window_slot",
  )
    .bind(key, slot)
    .run();
  const row = await env.DB.prepare(
    "SELECT hit_count FROM rate_limits WHERE rate_key = ?",
  )
    .bind(key)
    .first();
  if (Number(row?.hit_count || 0) > limit) {
    apiError("Muitas tentativas. Aguarde um pouco e tente novamente.", 429);
  }
}

function cookieValue(request, name) {
  const cookie = request.headers.get("Cookie") || "";
  for (const part of cookie.split(";")) {
    const separator = part.indexOf("=");
    if (separator < 0) continue;
    if (part.slice(0, separator).trim() === name) {
      return part.slice(separator + 1).trim();
    }
  }
  return "";
}

function base64url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function fromBase64url(value) {
  const padded = value.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((value.length + 3) % 4);
  const binary = atob(padded);
  return Uint8Array.from(binary, (char) => char.charCodeAt(0));
}

function randomToken(size = 32) {
  const bytes = new Uint8Array(size);
  crypto.getRandomValues(bytes);
  return base64url(bytes);
}

async function sha256(value) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function passwordHash(password) {
  const salt = new Uint8Array(16);
  crypto.getRandomValues(salt);
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(password),
    "PBKDF2",
    false,
    ["deriveBits"],
  );
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", salt, iterations: PASSWORD_ITERATIONS, hash: "SHA-256" },
    key,
    256,
  );
  return "pbkdf2$" + PASSWORD_ITERATIONS + "$" + base64url(salt) + "$" +
    base64url(new Uint8Array(bits));
}

async function verifyPassword(password, encoded) {
  const [scheme, rounds, saltText, expected] = String(encoded || "").split("$");
  if (scheme !== "pbkdf2" || Number(rounds) !== PASSWORD_ITERATIONS || !saltText || !expected) {
    return false;
  }
  const salt = fromBase64url(saltText);
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(password),
    "PBKDF2",
    false,
    ["deriveBits"],
  );
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", salt, iterations: PASSWORD_ITERATIONS, hash: "SHA-256" },
    key,
    256,
  );
  return base64url(new Uint8Array(bits)) === expected;
}

async function localUser(request, env) {
  const token = cookieValue(request, COOKIE);
  if (!token) return null;
  const row = await env.DB.prepare(
    "SELECT u.id, u.name, u.email, u.admin FROM sessions s " +
      "JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires > ?",
  )
    .bind(await sha256(token), Math.floor(Date.now() / 1000))
    .first();
  return row
    ? {
        id: Number(row.id),
        name: row.name,
        email: row.email,
        admin: Number(row.admin) === 1,
        external: false,
      }
    : null;
}

function siteAdmin(request, env) {
  const userId = request.headers.get("oai-authenticated-user-id");
  const ownerId = env.SITE_ADMIN_USER_ID;
  if (!userId || !ownerId || userId !== ownerId) return null;

  const email = request.headers.get("oai-authenticated-user-email") || "";
  const encodedName = request.headers.get("oai-authenticated-user-full-name");
  const nameEncoding = request.headers.get("oai-authenticated-user-full-name-encoding");
  let name = email || "Administrador";
  if (encodedName && nameEncoding === "percent-encoded-utf-8") {
    try {
      name = decodeURIComponent(encodedName);
    } catch {
      name = email || "Administrador";
    }
  }
  return { id: null, name, email, admin: true, external: true };
}

async function currentUser(request, env) {
  return (await localUser(request, env)) || siteAdmin(request, env);
}

async function requiredLocalUser(request, env) {
  const user = await localUser(request, env);
  if (!user) apiError("Entre ou crie sua conta para continuar.", 401);
  return user;
}

async function requiredAdmin(request, env) {
  const user = await currentUser(request, env);
  if (!user?.admin) apiError("Acesso exclusivo da administração.", 403);
  return user;
}

function sessionCookie(token, maxAge = SESSION_TTL) {
  return COOKIE + "=" + token +
    "; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=" + maxAge;
}

async function createSession(env, user, status = 200) {
  const token = randomToken();
  const expires = Math.floor(Date.now() / 1000) + SESSION_TTL;
  await env.DB.prepare(
    "INSERT INTO sessions (token_hash, user_id, expires) VALUES (?, ?, ?)",
  )
    .bind(await sha256(token), user.id, expires)
    .run();
  return json(
    { name: user.name, email: user.email, admin: Number(user.admin) === 1 },
    status,
    { "Set-Cookie": sessionCookie(token) },
  );
}

function text(value, max = 1000) {
  return String(value ?? "").trim().slice(0, max);
}

function validTime(value) {
  return /^([01]\d|2[0-3]):[0-5]\d$/.test(String(value || ""));
}

function csvCell(value) {
  const cell = String(value ?? "");
  return '"' + cell.replace(/"/g, '""') + '"';
}

function activityData(activity) {
  const { id, ...data } = activity;
  return data;
}

async function activityRows(env) {
  const byId = new Map(SEED_ACTIVITIES.map((row) => [Number(row.id), row]));
  const stored = await env.DB.prepare("SELECT id, data FROM activities ORDER BY id").all();
  for (const row of stored.results || []) {
    try {
      byId.set(Number(row.id), { id: Number(row.id), ...JSON.parse(row.data) });
    } catch {
      // A malformed row is omitted from public responses and can be repaired in the admin panel.
    }
  }
  return [...byId.values()].sort((a, b) => Number(a.id) - Number(b.id));
}

async function approvedCounts(env) {
  const result = await env.DB.prepare(
    "SELECT activity_id, COUNT(*) AS total FROM entries " +
      "WHERE kind = 'interest' AND status = 'approved' GROUP BY activity_id",
  ).all();
  return new Map((result.results || []).map((row) => [Number(row.activity_id), Number(row.total)]));
}

function viewActivity(activity, counts) {
  const count = counts.get(Number(activity.id)) || 0;
  const capacity = activity.capacity === null || activity.capacity === undefined
    ? null
    : Number(activity.capacity);
  return {
    ...activity,
    available: capacity === null ? null : Math.max(0, capacity - count),
  };
}

async function listedActivities(env, includeInactive = false) {
  const rows = await activityRows(env);
  const counts = await approvedCounts(env);
  return rows
    .filter((row) => includeInactive || row.active)
    .map((row) => viewActivity(row, counts));
}

async function validateActivity(input) {
  const allowed = ["cultura", "esporte", "bem-estar", "animais", "feira", "outra"];
  const days = Array.isArray(input.days) ? input.days.map(Number) : [];
  const start = String(input.start || "");
  const end = String(input.end || "");
  const phone = String(input.phone || "");
  const image = String(input.image || "");
  if (!text(input.title, 120) || text(input.title, 120).length < 2) apiError("Informe o nome da atividade.");
  if (!allowed.includes(input.category)) apiError("Selecione uma categoria válida.");
  if (!text(input.label, 50) || !text(input.icon, 12) || !text(input.contact, 240)) {
    apiError("Preencha a categoria, o ícone e o responsável.");
  }
  if (!/^\d{10,11}$/.test(phone)) apiError("Informe um telefone com DDD.");
  if (!days.length || days.length > 7 || days.some((d) => !Number.isInteger(d) || d < 0 || d > 6) ||
      new Set(days).size !== days.length) {
    apiError("Selecione pelo menos um dia válido.");
  }
  if (!validTime(start) || !validTime(end) || start >= end) apiError("Confira o horário da atividade.");
  if (!text(input.location, 200) || !text(input.status, 100)) apiError("Informe o local e o status.");
  if (image && !/^\/static\/img\/foto-\d+\.webp$/.test(image)) apiError("Imagem inválida.");
  const capacity = input.capacity === null || input.capacity === "" || input.capacity === undefined
    ? null
    : Number(input.capacity);
  if (capacity !== null && (!Number.isInteger(capacity) || capacity < 1 || capacity > 10000)) {
    apiError("Informe uma capacidade válida.");
  }
  return {
    title: text(input.title, 120),
    category: input.category,
    label: text(input.label, 50),
    icon: text(input.icon, 12),
    contact: text(input.contact, 240),
    phone,
    whatsapp: Boolean(input.whatsapp),
    days,
    start,
    end,
    location: text(input.location, 200),
    capacity,
    description: text(input.description, 1500),
    image,
    alt: text(input.alt, 200),
    keywords: text(input.keywords, 400),
    status: text(input.status, 100),
    active: input.active !== false,
  };
}

async function seedActivities(env) {
  const statements = SEED_ACTIVITIES.map((activity) =>
    env.DB.prepare(
      "INSERT OR IGNORE INTO activities (id, data) VALUES (?, ?)",
    )
      .bind(Number(activity.id), JSON.stringify(activityData(activity))),
  );
  if (statements.length) await env.DB.batch(statements);
}

async function ensureSeeded(env) {
  const ids = SEED_ACTIVITIES.map((activity) => Number(activity.id));
  const placeholders = ids.map(() => "?").join(",");
  const row = await env.DB.prepare(
    "SELECT COUNT(*) AS total FROM activities WHERE id IN (" + placeholders + ")",
  )
    .bind(...ids)
    .first();
  if (Number(row?.total || 0) < ids.length) await seedActivities(env);
}

async function publicEntries(env, kind) {
  const result = await env.DB.prepare(
    "SELECT e.id, e.data, e.created, u.name AS author FROM entries e " +
      "LEFT JOIN users u ON u.id = e.user_id " +
      "WHERE e.kind = ? AND e.status = 'approved' ORDER BY e.id DESC LIMIT 200",
  )
    .bind(kind)
    .all();
  return (result.results || []).map((row) => ({
    id: Number(row.id),
    ...JSON.parse(row.data),
    author: row.author || "Comunidade",
    created: row.created,
  }));
}

async function addEntry(env, kind, data, user = null, activityId = null) {
  try {
    const result = await env.DB.prepare(
      "INSERT INTO entries (kind, user_id, activity_id, data, status, created) " +
        "VALUES (?, ?, ?, ?, 'pending', ?)",
    )
      .bind(
        kind,
        user?.id ?? null,
        activityId,
        JSON.stringify(data),
        new Date().toISOString(),
      )
      .run();
    return { id: Number(result.meta?.last_row_id || 0), status: "pending" };
  } catch (error) {
    const message = String(error?.message || "");
    if (message.includes("UNIQUE") || message.includes("unique")) {
      apiError("Você já demonstrou interesse nesta atividade.", 409);
    }
    throw error;
  }
}

async function register(request, env) {
  await rateLimit(env, request, "register", 3, 60);
  const payload = await readJson(request);
  const name = text(payload.name, 80);
  const email = text(payload.email, 254).toLowerCase();
  const password = String(payload.password || "");
  if (name.length < 2) apiError("Informe seu nome.");
  if (!EMAIL_PATTERN.test(email)) apiError("E-mail inválido.");
  if (password.length < 10 || password.length > 128) apiError("A senha precisa ter de 10 a 128 caracteres.");
  const hash = await passwordHash(password);
  try {
    await env.DB.prepare(
      "INSERT INTO users (name, email, password_hash, admin, created_at) VALUES (?, ?, ?, 0, ?)",
    )
      .bind(name, email, hash, new Date().toISOString())
      .run();
  } catch {
    apiError("E-mail indisponível. Tente entrar com sua conta.", 409);
  }
  const user = await env.DB.prepare(
    "SELECT id, name, email, admin FROM users WHERE email = ?",
  )
    .bind(email)
    .first();
  return createSession(env, user, 201);
}

async function login(request, env) {
  await rateLimit(env, request, "login", 8, 60);
  const payload = await readJson(request);
  const email = text(payload.email, 254).toLowerCase();
  const password = String(payload.password || "");
  if (!EMAIL_PATTERN.test(email) || !password || password.length > 128) {
    apiError("E-mail ou senha inválidos.", 401);
  }
  const user = await env.DB.prepare(
    "SELECT id, name, email, password_hash, admin FROM users WHERE email = ?",
  )
    .bind(email)
    .first();
  if (!user || !(await verifyPassword(password, user.password_hash))) {
    apiError("E-mail ou senha inválidos.", 401);
  }
  return createSession(env, user);
}

async function logout(request, env) {
  const token = cookieValue(request, COOKIE);
  if (token) {
    await env.DB.prepare("DELETE FROM sessions WHERE token_hash = ?")
      .bind(await sha256(token))
      .run();
  }
  return json({ ok: true }, 200, {
    "Set-Cookie": sessionCookie("", 0),
  });
}

async function apiRouter(request, env, url) {
  const path = url.pathname;
  const method = request.method.toUpperCase();
  if (!env.DB) apiError("O banco on-line ainda não está conectado.", 503);
  if (method === "POST" || method === "PUT" || method === "PATCH" || method === "DELETE") {
    checkSameOrigin(request);
  }

  if (path === "/api/health" && method === "GET") {
    await env.DB.prepare("SELECT 1 AS ok").first();
    return json({ status: "ok", version: "23", database: "cloudflare-d1" });
  }
  if (path === "/api/config" && method === "GET") {
    return json({ supabase: false, onlineDatabase: true });
  }
  if (path === "/api/register" && method === "POST") return register(request, env);
  if (path === "/api/login" && method === "POST") return login(request, env);
  if (path === "/api/logout" && method === "POST") return logout(request, env);

  if (path === "/api/me" && method === "GET") {
    return json(await currentUser(request, env));
  }
  if (path === "/api/seed" && method === "POST") {
    await ensureSeeded(env);
    return json({ ok: true });
  }
  if (path === "/api/activities" && method === "GET") {
    return json((await listedActivities(env)).filter((activity) => activity.active));
  }
  if (path === "/api/admin/seed" && method === "POST") {
    await requiredAdmin(request, env);
    await seedActivities(env);
    return json({ ok: true });
  }
  if (path === "/api/admin/activities" && method === "GET") {
    await requiredAdmin(request, env);
    return json(await listedActivities(env, true));
  }
  if (path === "/api/admin/activities" && method === "POST") {
    await requiredAdmin(request, env);
    const activity = await validateActivity(await readJson(request));
    const rows = await activityRows(env);
    const id = Math.max(0, ...rows.map((row) => Number(row.id))) + 1;
    await env.DB.prepare("INSERT INTO activities (id, data) VALUES (?, ?)")
      .bind(id, JSON.stringify(activity))
      .run();
    return json(viewActivity({ id, ...activity }, await approvedCounts(env)), 201);
  }
  const editMatch = path.match(/^\/api\/admin\/activities\/(\d+)$/);
  if (editMatch && method === "PUT") {
    await requiredAdmin(request, env);
    const id = Number(editMatch[1]);
    const rows = await activityRows(env);
    if (!rows.some((row) => Number(row.id) === id)) apiError("Atividade não encontrada.", 404);
    const activity = await validateActivity(await readJson(request));
    await env.DB.prepare(
      "INSERT INTO activities (id, data) VALUES (?, ?) " +
        "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
    )
      .bind(id, JSON.stringify(activity))
      .run();
    return json(viewActivity({ id, ...activity }, await approvedCounts(env)));
  }

  if (path === "/api/suggestions" && method === "POST") {
    await rateLimit(env, request, "suggestion", 5, 3600);
    const payload = await readJson(request);
    const data = {
      nome: text(payload.nome, 100),
      contato: text(payload.contato, 120),
      grupo: text(payload.grupo, 120),
      atividade: text(payload.atividade, 120),
      categoria: text(payload.categoria, 50),
      publico: text(payload.publico, 120),
      local: text(payload.local, 200),
      dias: text(payload.dias, 120),
      inicio: String(payload.inicio || ""),
      fim: String(payload.fim || ""),
      custo: text(payload.custo, 50),
      descricao: text(payload.descricao, 600),
      autorizacao: Boolean(payload.autorizacao),
    };
    if (data.nome.length < 2 || data.contato.length < 3 || data.atividade.length < 2 ||
        !data.local || !data.dias || !validTime(data.inicio) || !validTime(data.fim) ||
        data.inicio >= data.fim || !data.autorizacao) {
      apiError("Confira os campos, os horários e a autorização.");
    }
    const user = await localUser(request, env);
    return json(await addEntry(env, "suggestion", data, user), 201);
  }

  if (path === "/api/comments" && method === "POST") {
    await rateLimit(env, request, "comment", 10, 3600);
    const user = await requiredLocalUser(request, env);
    const payload = await readJson(request);
    const body = text(payload.body, 1000);
    if (body.length < 2) apiError("Escreva um comentário.");
    return json(await addEntry(env, "comment", { body }, user), 201);
  }
  if (path === "/api/posts" && method === "POST") {
    await rateLimit(env, request, "post", 5, 3600);
    const user = await requiredLocalUser(request, env);
    const payload = await readJson(request);
    const data = {
      category: text(payload.category, 50),
      title: text(payload.title, 120),
      body: text(payload.body, 1500),
    };
    if (data.title.length < 2 || data.body.length < 2) apiError("Preencha o título e a mensagem.");
    return json(await addEntry(env, "post", data, user), 201);
  }
  const interestMatch = path.match(/^\/api\/activities\/(\d+)\/interest$/);
  if (interestMatch && method === "POST") {
    const user = await requiredLocalUser(request, env);
    const activityId = Number(interestMatch[1]);
    const activity = (await activityRows(env)).find((row) => Number(row.id) === activityId);
    if (!activity || !activity.active) apiError("Atividade indisponível.", 404);
    const payload = await readJson(request);
    if (!payload.consent) apiError("Autorize o contato da organização.");
    const counts = await approvedCounts(env);
    const capacity = activity.capacity === null || activity.capacity === undefined
      ? null
      : Number(activity.capacity);
    if (capacity !== null && (counts.get(activityId) || 0) >= capacity) {
      apiError("Sem vagas disponíveis.", 409);
    }
    return json(await addEntry(env, "interest", { consent: true }, user, activityId), 201);
  }

  if (path === "/api/comments" && method === "GET") return json(await publicEntries(env, "comment"));
  if (path === "/api/posts" && method === "GET") return json(await publicEntries(env, "post"));
  if (path === "/api/my-interests" && method === "GET") {
    const user = await requiredLocalUser(request, env);
    const result = await env.DB.prepare(
      "SELECT id, activity_id, status FROM entries WHERE user_id = ? AND kind = 'interest' ORDER BY id DESC",
    )
      .bind(user.id)
      .all();
    const activities = new Map((await activityRows(env)).map((row) => [Number(row.id), row]));
    return json((result.results || []).map((row) => ({
      id: Number(row.id),
      activity: activities.get(Number(row.activity_id))?.title || "Atividade",
      status: row.status,
    })));
  }

  if (path === "/api/admin/queue" && method === "GET") {
    await requiredAdmin(request, env);
    const result = await env.DB.prepare(
      "SELECT e.id, e.kind, e.user_id, e.activity_id, e.data, e.status, e.created, u.name AS user, u.email " +
        "FROM entries e LEFT JOIN users u ON u.id = e.user_id ORDER BY e.id DESC LIMIT 500",
    ).all();
    const activities = new Map((await activityRows(env)).map((row) => [Number(row.id), row]));
    return json((result.results || []).map((row) => ({
      id: Number(row.id),
      kind: row.kind,
      status: row.status,
      data: JSON.parse(row.data),
      created: row.created,
      user: row.user || null,
      email: row.email || null,
      activity: activities.get(Number(row.activity_id))?.title || null,
    })));
  }
  const queueMatch = path.match(/^\/api\/admin\/queue\/(\d+)$/);
  if (queueMatch && method === "PATCH") {
    await requiredAdmin(request, env);
    const id = Number(queueMatch[1]);
    const payload = await readJson(request);
    const status = String(payload.status || "");
    if (!["approved", "rejected", "pending"].includes(status)) apiError("Status inválido.");
    const entry = await env.DB.prepare(
      "SELECT id, kind, activity_id, status FROM entries WHERE id = ?",
    )
      .bind(id)
      .first();
    if (!entry) apiError("Registro não encontrado.", 404);
    if (entry.kind === "interest" && status === "approved" && entry.status !== "approved") {
      const activity = (await activityRows(env)).find((row) => Number(row.id) === Number(entry.activity_id));
      if (!activity || !activity.active) apiError("Atividade indisponível.", 409);
      const capacity = activity.capacity === null || activity.capacity === undefined
        ? null
        : Number(activity.capacity);
      if (capacity !== null) {
        const count = await env.DB.prepare(
          "SELECT COUNT(*) AS total FROM entries WHERE kind = 'interest' AND activity_id = ? AND status = 'approved'",
        )
          .bind(Number(entry.activity_id))
          .first();
        if (Number(count?.total || 0) >= capacity) apiError("Não há vagas disponíveis.", 409);
      }
    }
    await env.DB.prepare("UPDATE entries SET status = ? WHERE id = ?")
      .bind(status, id)
      .run();
    return json({ ok: true });
  }

  if (path === "/api/admin/analytics.csv" && method === "GET") {
    await requiredAdmin(request, env);
    const activities = await listedActivities(env, true);
    const result = await env.DB.prepare(
      "SELECT activity_id, status, COUNT(*) AS total FROM entries " +
        "WHERE kind = 'interest' GROUP BY activity_id, status",
    ).all();
    const counts = new Map();
    for (const row of result.results || []) {
      const key = Number(row.activity_id) + ":" + row.status;
      counts.set(key, Number(row.total));
    }
    const lines = [
      ["atividade_id", "categoria", "capacidade", "interesses_pendentes", "interesses_aprovados", "interesses_recusados"]
        .map(csvCell).join(","),
    ];
    for (const activity of activities) {
      const prefix = Number(activity.id) + ":";
      lines.push([
        activity.id,
        activity.category,
        activity.capacity,
        counts.get(prefix + "pending") || 0,
        counts.get(prefix + "approved") || 0,
        counts.get(prefix + "rejected") || 0,
      ].map(csvCell).join(","));
    }
    return new Response("\uFEFF" + lines.join("\r\n") + "\r\n", {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": 'attachment; filename="indicadores.csv"',
        "Cache-Control": "no-store",
      },
    });
  }

  return json({ detail: "Rota não encontrada." }, 404);
}

function staticResponse(request, pathname) {
  const path = pathname === "/index.html" ? "/" : pathname;
  const asset = ASSETS[path];
  if (!asset) return new Response("Página não encontrada.", { status: 404 });
  const headers = new Headers({
    "Content-Type": asset.type,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
  });
  if (path.startsWith("/static/")) {
    headers.set("Cache-Control", "public, max-age=3600");
  } else {
    headers.set("Cache-Control", "no-cache");
  }
  if (request.method === "HEAD") return new Response(null, { headers });
  if (asset.base64) {
    const binary = atob(asset.body);
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
    return new Response(bytes, { headers });
  }
  return new Response(asset.body, { headers });
}

export default {
  async fetch(request, env, ctx) {
    void ctx;
    const url = new URL(request.url);
    try {
      if (url.pathname.startsWith("/api/")) return await apiRouter(request, env, url);
      if (request.method !== "GET" && request.method !== "HEAD") {
        return new Response("Método não permitido.", { status: 405 });
      }
      return staticResponse(request, url.pathname);
    } catch (error) {
      if (error instanceof ApiError) return json({ detail: error.message }, error.status);
      return json({ detail: "Ocorreu um erro no servidor. Tente novamente." }, 500);
    }
  },
};
