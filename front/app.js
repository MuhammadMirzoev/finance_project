/* Mini Mail — без backend, только localStorage.
   Ключевые сущности:
   users: [{email, password}]
   messages: [{
     id, from, to, subject, body, dateISO,
     readBy: [email],
     deletedFor: [email]
   }]
*/

(function () {
  "use strict";

  // ====== Storage Keys ======
  const LS_USERS = "miniMail_users";
  const LS_MESSAGES = "miniMail_messages";
  const LS_CURRENT = "miniMail_currentUser";
  const LS_INIT = "miniMail_initialized";

  // ====== App State (в памяти) ======
  const state = {
    view: "inbox",          // inbox | sent | compose | view | login
    activeMessageId: null,  // для view
  };

  // ====== DOM ======
  const appEl = document.getElementById("app");
  const toastsEl = document.getElementById("toasts");

  // ====== Utilities ======
  function nowISO() {
    return new Date().toISOString();
  }

  function formatDate(iso) {
    try {
      const d = new Date(iso);
      // Локально, без библиотек
      return d.toLocaleString(undefined, {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return iso;
    }
  }

  function uid() {
    // Простая генерация id без библиотек
    return "m_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 8);
  }

  function escapeHtml(str) {
    // Для безопасного вывода в innerHTML (тема/почты)
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  function toast(type, title, message, ms = 2600) {
    const el = document.createElement("div");
    el.className = `toast ${type === "ok" ? "ok" : type === "err" ? "err" : ""}`;
    el.innerHTML = `
      <p class="t">${escapeHtml(title)}</p>
      <p class="m">${escapeHtml(message)}</p>
    `;
    toastsEl.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      el.style.transition = "opacity .2s ease, transform .2s ease";
      setTimeout(() => el.remove(), 220);
    }, ms);
  }

  function loadUsers() {
    return JSON.parse(localStorage.getItem(LS_USERS) || "[]");
  }

  function saveUsers(users) {
    localStorage.setItem(LS_USERS, JSON.stringify(users));
  }

  function loadMessages() {
    return JSON.parse(localStorage.getItem(LS_MESSAGES) || "[]");
  }

  function saveMessages(messages) {
    localStorage.setItem(LS_MESSAGES, JSON.stringify(messages));
  }

  function getCurrentUserEmail() {
    return localStorage.getItem(LS_CURRENT) || "";
  }

  function setCurrentUserEmail(email) {
    if (!email) localStorage.removeItem(LS_CURRENT);
    else localStorage.setItem(LS_CURRENT, email);
  }

  function isLoggedIn() {
    return Boolean(getCurrentUserEmail());
  }

  function getUserByEmail(email) {
    const users = loadUsers();
    return users.find(u => u.email.toLowerCase() === String(email).toLowerCase()) || null;
  }

  function messageVisibleForUser(msg, email) {
    // Сообщение относится к пользователю, если он отправитель или получатель,
    // и не удалено для него
    const isParticipant = msg.from === email || msg.to === email;
    const isDeleted = Array.isArray(msg.deletedFor) && msg.deletedFor.includes(email);
    return isParticipant && !isDeleted;
  }

  function isReadBy(msg, email) {
    return Array.isArray(msg.readBy) && msg.readBy.includes(email);
  }

  function ensureArrays(msg) {
    if (!Array.isArray(msg.readBy)) msg.readBy = [];
    if (!Array.isArray(msg.deletedFor)) msg.deletedFor = [];
    return msg;
  }

  // ====== Init Data ======
  function initData() {
    // Инициализация должна выполняться один раз и не перетирать данные
    const already = localStorage.getItem(LS_INIT) === "1";
    if (already) return;

    const users = [
      { email: "user1@mail.local", password: "1111" },
      { email: "user2@mail.local", password: "2222" },
    ];

    // Стартовые письма (опционально) — сделаем 1 приветственное
    const messages = [
      {
        id: uid(),
        from: "user2@mail.local",
        to: "user1@mail.local",
        subject: "Добро пожаловать в Mini Mail",
        body: "Привет! Это тестовое письмо.\n\nПопробуй ответить мне через «Написать».",
        dateISO: nowISO(),
        readBy: [], // никто не читал
        deletedFor: [],
      },
    ];

    saveUsers(users);
    saveMessages(messages);
    localStorage.setItem(LS_INIT, "1");
  }

  // ====== Auth ======
  function login(email, password) {
    email = String(email || "").trim();
    password = String(password || "");

    if (!email || !password) {
      toast("err", "Ошибка", "Заполните email и пароль");
      return false;
    }

    const user = getUserByEmail(email);
    if (!user) {
      toast("err", "Ошибка", "Пользователь не найден");
      return false;
    }
    if (user.password !== password) {
      toast("err", "Ошибка", "Неверный пароль");
      return false;
    }

    setCurrentUserEmail(user.email);
    toast("ok", "Успешно", "Вы вошли в систему");
    state.view = "inbox";
    state.activeMessageId = null;
    renderApp();
    return true;
  }

  function logout() {
    setCurrentUserEmail("");
    state.view = "login";
    state.activeMessageId = null;
    toast("ok", "Выход", "Вы вышли из аккаунта");
    renderApp();
  }

  // ====== Data Mutations ======
  function markAsRead(messageId) {
    const email = getCurrentUserEmail();
    if (!email) return;

    const messages = loadMessages().map(ensureArrays);
    const msg = messages.find(m => m.id === messageId);
    if (!msg) return;

    if (!msg.readBy.includes(email)) {
      msg.readBy.push(email);
      saveMessages(messages);
    }
  }

  function sendMessage({ to, subject, body }) {
    const from = getCurrentUserEmail();
    if (!from) {
      toast("err", "Ошибка", "Вы не авторизованы");
      return false;
    }

    to = String(to || "").trim();
    subject = String(subject || "").trim();
    body = String(body || "").trim();

    if (!to || !subject || !body) {
      toast("err", "Ошибка", "Заполните To, Subject и Body");
      return false;
    }

    const recipient = getUserByEmail(to);
    if (!recipient) {
      toast("err", "Ошибка", "Получатель не существует среди доступных аккаунтов");
      return false;
    }

    const msg = {
      id: uid(),
      from,
      to: recipient.email,
      subject,
      body,
      dateISO: nowISO(),
      readBy: [from], // отправитель "прочитал" (видит в Sent)
      deletedFor: [],
    };

    const messages = loadMessages().map(ensureArrays);
    messages.push(msg);
    saveMessages(messages);

    toast("ok", "Отправлено", "Письмо успешно отправлено");
    // после отправки — в Отправленные
    state.view = "sent";
    state.activeMessageId = null;
    renderApp();
    return true;
  }

  function deleteMessage(messageId) {
    const email = getCurrentUserEmail();
    if (!email) return;

    const messages = loadMessages().map(ensureArrays);
    const msg = messages.find(m => m.id === messageId);
    if (!msg) {
      toast("err", "Ошибка", "Письмо не найдено");
      return;
    }

    // удаляем только "из коробки" текущего пользователя
    if (!msg.deletedFor.includes(email)) {
      msg.deletedFor.push(email);
      saveMessages(messages);
      toast("ok", "Удалено", "Письмо удалено из вашей коробки");
    }

    // назад в соответствующий список
    if (state.view === "view") {
      // Если это входящее/исходящее — логично вернуть в inbox по умолчанию
      // но попробуем умнее: если письмо было отправлено текущим — sent, иначе inbox
      state.view = (msg.from === email) ? "sent" : "inbox";
      state.activeMessageId = null;
      renderApp();
    } else {
      renderApp();
    }
  }

  // ====== Rendering ======
  function renderApp() {
    if (!isLoggedIn()) {
      state.view = "login";
      renderLogin();
      return;
    }

    renderShell();
    // после shell — контент
    if (state.view === "inbox") renderInbox();
    else if (state.view === "sent") renderSent();
    else if (state.view === "compose") renderCompose();
    else if (state.view === "view") renderMessageView(state.activeMessageId);
    else renderInbox();
  }

  function renderLogin() {
    appEl.innerHTML = `
      <div class="container">
        <div class="topbar">
          <div class="brand">
            <span>📨 Mini Mail</span>
            <span class="badge">localStorage</span>
          </div>
          <div class="userline">Войдите, чтобы продолжить</div>
        </div>

        <div class="content">
          <div class="card login-wrap">
            <h1 class="login-title">Вход</h1>
            <p class="login-hint">Тестовые аккаунты: <span class="badge">user1@mail.local / 1111</span> и <span class="badge">user2@mail.local / 2222</span></p>

            <form id="loginForm" class="form" autocomplete="on">
              <label class="label">
                Email
                <input class="input" name="email" type="email" placeholder="user1@mail.local" />
              </label>
              <label class="label">
                Пароль
                <input class="input" name="password" type="password" placeholder="••••" />
              </label>
              <div class="row">
                <button class="btn primary" type="submit">Войти</button>
                <button class="btn" type="button" id="resetDataBtn" title="Очистить storage и переинициализировать демо-данные">
                  Сбросить демо-данные
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    `;

    // События
    const form = document.getElementById("loginForm");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      login(fd.get("email"), fd.get("password"));
    });

    document.getElementById("resetDataBtn").addEventListener("click", () => {
      // Удобно для тестов: сбросить только ключи приложения
      localStorage.removeItem(LS_USERS);
      localStorage.removeItem(LS_MESSAGES);
      localStorage.removeItem(LS_CURRENT);
      localStorage.removeItem(LS_INIT);
      initData();
      toast("ok", "Сброс", "Демо-данные пересозданы");
      renderLogin();
    });
  }

  function renderShell() {
    const email = getCurrentUserEmail();

    appEl.innerHTML = `
      <div class="container">
        <div class="topbar">
          <div class="brand">
            <span>📨 Mini Mail</span>
            <span class="badge">offline</span>
          </div>
          <div class="userline">Вы вошли как: <strong>${escapeHtml(email)}</strong></div>
        </div>

        <div class="main">
          <aside class="sidebar">
            <div class="badge">Меню</div>
            <nav class="nav" id="nav">
              <button class="nav-btn ${state.view === "inbox" ? "active" : ""}" data-nav="inbox">Входящие</button>
              <button class="nav-btn ${state.view === "sent" ? "active" : ""}" data-nav="sent">Отправленные</button>
              <button class="nav-btn ${state.view === "compose" ? "active" : ""}" data-nav="compose">Написать</button>
              <div class="nav-sep"></div>
              <button class="nav-btn" data-nav="logout">Выйти</button>
            </nav>
          </aside>

          <section class="content">
            <div id="contentHost"></div>
          </section>
        </div>
      </div>
    `;
  }

  function setContent(html) {
    const host = document.getElementById("contentHost");
    if (!host) return;
    host.innerHTML = html;
  }

  function renderInbox() {
    const email = getCurrentUserEmail();
    const messages = loadMessages().map(ensureArrays)
      .filter(m => m.to === email)
      .filter(m => messageVisibleForUser(m, email))
      .sort((a, b) => String(b.dateISO).localeCompare(String(a.dateISO)));

    setContent(`
      <div class="card">
        <h2 class="h1">Входящие</h2>
        <p class="sub">Письма, где <span class="badge">to == ${escapeHtml(email)}</span></p>

        ${renderMessagesTable(messages, "from")}
      </div>
    `);
  }

  function renderSent() {
    const email = getCurrentUserEmail();
    const messages = loadMessages().map(ensureArrays)
      .filter(m => m.from === email)
      .filter(m => messageVisibleForUser(m, email))
      .sort((a, b) => String(b.dateISO).localeCompare(String(a.dateISO)));

    setContent(`
      <div class="card">
        <h2 class="h1">Отправленные</h2>
        <p class="sub">Письма, где <span class="badge">from == ${escapeHtml(email)}</span></p>

        ${renderMessagesTable(messages, "to")}
      </div>
    `);
  }

  function renderMessagesTable(messages, peerField /* "from" | "to" */) {
    const email = getCurrentUserEmail();
    if (!messages.length) {
      return `<div class="sub">Писем пока нет.</div>`;
    }

    const rows = messages.map(m => {
      const unread = !isReadBy(m, email);
      const peer = peerField === "from" ? m.from : m.to;
      const status = unread ? `<span class="pill">непрочитано</span>` : `<span class="pill">прочитано</span>`;
      return `
        <tr class="msg-row ${unread ? "unread" : ""}" data-msg-id="${escapeHtml(m.id)}">
          <td>${escapeHtml(peer)}</td>
          <td>${escapeHtml(m.subject || "(без темы)")}</td>
          <td>${escapeHtml(formatDate(m.dateISO))}</td>
          <td>${status}</td>
        </tr>
      `;
    }).join("");

    const headPeer = peerField === "from" ? "От" : "Кому";

    return `
      <table class="table" id="messagesTable">
        <thead>
          <tr>
            <th style="width: 28%">${headPeer}</th>
            <th>Тема</th>
            <th style="width: 18%">Дата</th>
            <th style="width: 16%">Статус</th>
          </tr>
        </thead>
        <tbody>
          ${rows}
        </tbody>
      </table>
    `;
  }

  function renderMessageView(id) {
    const email = getCurrentUserEmail();
    const messages = loadMessages().map(ensureArrays);
    const msg = messages.find(m => m.id === id);

    if (!msg || !messageVisibleForUser(msg, email)) {
      setContent(`
        <div class="card">
          <h2 class="h1">Письмо не найдено</h2>
          <p class="sub">Возможно, оно было удалено из вашей коробки.</p>
          <button class="btn" data-action="back">Назад</button>
        </div>
      `);
      return;
    }

    // Пометить как прочитанное при открытии
    markAsRead(msg.id);

    setContent(`
      <div class="card">
        <div class="row" style="justify-content: space-between; margin-bottom: 8px;">
          <h2 class="h1" style="margin:0;">Просмотр</h2>
          <span class="badge">${escapeHtml(msg.from === email ? "Отправленное" : "Входящее")}</span>
        </div>

        <div class="kv">
          <div class="item"><div class="k">From</div><div class="v">${escapeHtml(msg.from)}</div></div>
          <div class="item"><div class="k">To</div><div class="v">${escapeHtml(msg.to)}</div></div>
          <div class="item"><div class="k">Subject</div><div class="v">${escapeHtml(msg.subject)}</div></div>
          <div class="item"><div class="k">Date</div><div class="v">${escapeHtml(formatDate(msg.dateISO))}</div></div>
        </div>

        <div class="body">${escapeHtml(msg.body)}</div>

        <div class="row" style="margin-top: 12px;">
          <button class="btn" data-action="back">Назад</button>
          <button class="btn danger" data-action="delete" data-msg-id="${escapeHtml(msg.id)}">Удалить</button>
        </div>
      </div>
    `);
  }

  function renderCompose() {
    const email = getCurrentUserEmail();
    setContent(`
      <div class="card">
        <h2 class="h1">Написать письмо</h2>
        <p class="sub">Отправитель: <span class="badge">${escapeHtml(email)}</span></p>

        <form id="composeForm" class="form" autocomplete="off">
          <label class="label">
            To (существующий email)
            <input class="input" name="to" type="email" placeholder="user2@mail.local" />
          </label>

          <label class="label">
            Subject
            <input class="input" name="subject" type="text" placeholder="Тема письма" />
          </label>

          <label class="label">
            Body
            <textarea class="textarea" name="body" placeholder="Текст письма..."></textarea>
          </label>

          <div class="row">
            <button class="btn primary" type="submit">Отправить</button>
            <button class="btn" type="button" data-action="go" data-target="inbox">Отмена</button>
          </div>
        </form>
      </div>
    `);

    const form = document.getElementById("composeForm");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      sendMessage({
        to: fd.get("to"),
        subject: fd.get("subject"),
        body: fd.get("body"),
      });
    });
  }

  // ====== Navigation + Event Delegation ======
  function handleGlobalClick(e) {
    const t = e.target;

    // Навигация слева
    const navBtn = t.closest && t.closest("[data-nav]");
    if (navBtn) {
      const dest = navBtn.getAttribute("data-nav");
      if (dest === "logout") return logout();
      state.view = dest; // inbox/sent/compose
      state.activeMessageId = null;
      renderApp();
      return;
    }

    // Клик по строке письма (делегирование)
    const row = t.closest && t.closest(".msg-row[data-msg-id]");
    if (row) {
      const id = row.getAttribute("data-msg-id");
      state.view = "view";
      state.activeMessageId = id;
      renderApp();
      return;
    }

    // Действия внутри контента
    const actionBtn = t.closest && t.closest("[data-action]");
    if (!actionBtn) return;

    const action = actionBtn.getAttribute("data-action");

    if (action === "back") {
      // Если открыто письмо — вернёмся в подходящую коробку
      if (state.view === "view" && state.activeMessageId) {
        const email = getCurrentUserEmail();
        const msg = loadMessages().map(ensureArrays).find(m => m.id === state.activeMessageId);
        state.view = (msg && msg.from === email) ? "sent" : "inbox";
        state.activeMessageId = null;
        renderApp();
      } else {
        state.view = "inbox";
        state.activeMessageId = null;
        renderApp();
      }
      return;
    }

    if (action === "delete") {
      const id = actionBtn.getAttribute("data-msg-id");
      deleteMessage(id);
      return;
    }

    if (action === "go") {
      const target = actionBtn.getAttribute("data-target") || "inbox";
      state.view = target;
      state.activeMessageId = null;
      renderApp();
      return;
    }
  }

  // ====== Boot ======
  function boot() {
    initData();

    // Делегирование событий — единый обработчик кликов
    document.addEventListener("click", handleGlobalClick);

    // Если пользователь уже залогинен — сразу в почту
    renderApp();
  }

  boot();
})();
