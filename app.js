'use strict';

const icons = {
  hanger: '<path d="M9.2 7a2.8 2.8 0 1 1 4.3 2.4L12 10.5v1.3l8.2 4.8a1.4 1.4 0 0 1-.7 2.6h-15a1.4 1.4 0 0 1-.7-2.6l8.2-4.8"/>',
  home: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
  sparkle: '<path d="M10.5 3c.7 5 2.4 6.8 7.5 7.5-5.1.7-6.8 2.5-7.5 7.5-.7-5-2.5-6.8-7.5-7.5 5-.7 6.8-2.5 7.5-7.5ZM19 14v6m-3-3h6M19 3v4m-2-2h4"/>',
  heart: '<path d="M20.8 8.3c0 4.2-8.8 9.5-8.8 9.5s-8.8-5.3-8.8-9.5A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 8.8 1.3Z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  diagonal: '<path d="M6 18 18 6M8 6h10v10"/>',
  calendar: '<rect x="4" y="6" width="16" height="14" rx="2"/><path d="M8 4v4m8-4v4M4 11h16"/>',
  cloud: '<path d="M6.4 18a4.4 4.4 0 0 1-.2-8.8A5.8 5.8 0 0 1 17.5 8a5 5 0 1 1 .5 10Z"/>',
  person: '<circle cx="12" cy="8" r="3"/><path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  photo: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="9" r="1.5"/><path d="m3 17 5-4 4 3 4-6 5 6"/>',
  bolt: '<path d="m13 2-8 12h6l-1 8 9-12h-6l1-8Z"/>',
  edit: '<path d="m4 16-1 5 5-1L20 8l-4-4L4 16Zm10-10 4 4"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3m3 0-1 13H7L6 7m4 4v5m4-5v5"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  up: '<path d="M8 11 12 4a2 2 0 0 1 2 2l-1 4h5a2 2 0 0 1 2 2l-1.3 5.5a2 2 0 0 1-2 1.5H8m0-8h-4v8h4v-8Z"/>',
  down: '<path d="m8 13 4 7a2 2 0 0 0 2-2l-1-4h5a2 2 0 0 0 2-2l-1.3-5.5a2 2 0 0 0-2-1.5H8m0 8H4V5h4v8Z"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>',
  chevron: '<path d="m9 6 6 6-6 6"/>',
};

const pages = {
  overview: ['Обзор', 'home'],
  wardrobe: ['Гардероб', 'hanger'],
  stylist: ['Стилист', 'sparkle'],
  saved: ['Сохранённое', 'heart'],
};

const $ = (selector, root = document) => root.querySelector(selector);
const content = $('#content');
const dialog = $('#dialog');
const locale = new Intl.DateTimeFormat('ru-RU', {day: 'numeric', month: 'long', weekday: 'long'});
const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[char]));
const icon = (name, extra = '') => '<svg class="icon ' + extra + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + icons[name] + '</svg>';
const art = (name) => '<svg class="art" viewBox="0 0 280 240" aria-hidden="true"><use href="/garments.svg#' + escapeHtml(name) + '"></use></svg>';
const button = (label, action, symbol = null, variant = 'primary', attributes = '') => '<button type="button" class="button ' + variant + '" data-action="' + action + '" ' + attributes + '>' + (symbol ? icon(symbol) : '') + '<span>' + label + '</span></button>';
const link = (label, page, symbol = 'arrow', variant = 'text') => '<a class="button ' + variant + '" href="#' + page + '"><span>' + label + '</span>' + icon(symbol) + '</a>';
const miniButton = (label, action, symbol, pressed = false) => '<button type="button" class="icon-button' + (pressed ? ' is-pressed' : '') + '" data-action="' + action + '" aria-label="' + label + '" title="' + label + '" aria-pressed="' + pressed + '">' + icon(symbol) + '</button>';
const badge = (label, cls = '') => '<span class="badge ' + cls + '">' + escapeHtml(label) + '</span>';
const eyebrow = (text) => '<p class="eyebrow"><span></span>' + text + '</p>';

let state;
let authMode = 'login';
let authBusy = false;
let forecast = null;
let weatherError = '';
let weatherBusy = false;
let weatherUpdatedAt = 0;
let weatherRevision = 0;
let cityChoices = [];
let scope;
let filter = 'all';
let results = [];
let resultWarning = '';
let generationError = '';
let generating = false;
let revision = 0;
let stylistMode = 'auto';
const draftIds = new Set();
let draftTitle = '';
let draftOutfit = null;
let draftError = '';
let draftBusy = false;
let outfitBusy = false;
let visualBusy = '';
const visualErrors = new Map();
const visualVersions = new Map();
let selectedPhoto = '';
let photoVersion = 0;
let returnFocus;
let context = {occasion: 'everyday', temperature: 18, weather: 'clear', notes: ''};

function currentPage() {
  const hash = location.hash.slice(1);
  return Object.hasOwn(pages, hash) ? hash : 'overview';
}

function activeScope() {
  return scope || (state.items.length ? 'own' : 'demo');
}

function currentItems() {
  return activeScope() === 'demo' ? state.demo : state.items;
}

function allItems() {
  return new Map([...state.demo, ...state.items].map((item) => [item.id, item]));
}

function selectOptions(options, value) {
  return Object.entries(options).map(([key, label]) => '<option value="' + key + '"' + (value === key ? ' selected' : '') + '>' + escapeHtml(label) + '</option>').join('');
}

function notify(message, isError = false) {
  const node = document.createElement('div');
  node.className = 'toast' + (isError ? ' toast-error' : '');
  node.innerHTML = icon(isError ? 'info' : 'check') + '<span>' + escapeHtml(message) + '</span>';
  $('#toasts').append(node);
  setTimeout(() => node.remove(), 4300);
}

async function request(path, method = 'GET', payload) {
  const options = {method};
  if (payload !== undefined) {
    options.headers = {'Content-Type': 'application/json'};
    options.body = JSON.stringify(payload);
  }
  let response;
  try {
    response = await fetch('/api/' + path, options);
  } catch {
    throw new Error('Нет связи с локальным сервером. Проверьте, что приложение запущено.');
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const error = new Error(data.error || 'Не удалось выполнить запрос.');
    error.rawReply = data.raw_reply;
    error.status = response.status;
    error.service = data.service;
    if (response.status === 401 && state && !path.startsWith('auth/')) location.reload();
    throw error;
  }
  return response;
}

async function api(path, method, payload) {
  const response = await request(path, method, payload);
  return response.json();
}

function renderAuth(email = '') {
  document.body.classList.add('signed-out');
  document.title = 'Вход — StyleOS';
  const registering = authMode === 'register';
  content.innerHTML = '<section class="auth-card"><div class="auth-brand"><span class="brand-mark">' + icon('hanger') +
    '</span><span class="wordmark">Style<span>OS</span><b>.</b></span></div>' +
    '<h1>' + (registering ? 'Создайте аккаунт' : 'Войдите в StyleOS') + '</h1><p class="dialog-detail">Ваш гардероб, образы и настройки хранятся в личном аккаунте на этом компьютере.</p>' +
    '<div class="segmented" role="group" aria-label="Доступ к аккаунту">' +
    button('Вход', 'auth-login', null, 'segment', 'aria-pressed="' + !registering + '"') +
    button('Регистрация', 'auth-register', null, 'segment', 'aria-pressed="' + registering + '"') +
    '</div><form id="auth-form" class="auth-form"><label>Электронная почта<input type="email" name="email" autocomplete="username" maxlength="254" required value="' +
    escapeHtml(email) + '"></label><label>Пароль<input type="password" name="password" autocomplete="' + (registering ? 'new-password' : 'current-password') +
    '" maxlength="128"' + (registering ? ' minlength="8" aria-describedby="password-hint"' : '') + ' required></label>' +
    (registering ? '<p class="form-hint" id="password-hint">Минимум 8 символов. Если шкаф уже был заполнен, его получит первый зарегистрированный аккаунт.</p>' : '') +
    '<p class="form-error" role="alert"></p><button class="button primary" type="submit">' +
    (registering ? 'Зарегистрироваться' : 'Войти') + '</button></form></section>';
}

async function submitAuth(form) {
  if (authBusy) return;
  authBusy = true;
  const submit = $('[type="submit"]', form);
  submit.disabled = true;
  fieldError(form, '');
  try {
    await api('auth/' + authMode, 'POST', Object.fromEntries(new FormData(form)));
    await boot(true);
  } catch (error) {
    fieldError(form, error.message);
  } finally {
    authBusy = false;
    submit.disabled = false;
  }
}

async function logout(form) {
  if (dialog.dataset.busy) return;
  dialog.dataset.busy = 'true';
  try {
    await api('auth/logout', 'POST', {});
    location.reload();
  } catch (error) {
    fieldError(form, error.message);
    delete dialog.dataset.busy;
  }
}

function renderChrome(page) {
  const navigation = Object.entries(pages).map(([key, [label, symbol]]) =>
    '<a href="#' + key + '" class="nav-link' + (key === page ? ' active' : '') + '"' + (key === page ? ' aria-current="page"' : '') + '>' + icon(symbol) + '<span>' + label + '</span></a>'
  ).join('');
  $('#sidebar').innerHTML = '<a class="brand" href="#overview" aria-label="StyleOS — на главную"><span class="brand-mark">' + icon('hanger') + '</span><span class="wordmark">Style<span>OS</span><b>.</b></span></a>' +
    '<p class="side-label">ВАШЕ ПРОСТРАНСТВО</p><nav class="navigation" aria-label="Основное меню">' + navigation + '</nav>' +
    '<div class="sidebar-bottom"><button type="button" class="profile-link" data-action="profile"><span class="avatar">' + icon('person') + '</span><span><strong>Мой стиль</strong><small>Предпочтения</small></span>' + icon('chevron', 'profile-chevron') + '</button>' +
    '<div class="status"><i></i>' + (state.ai ? 'GigaChat настроен' : 'Локальный режим') + '<span>V.01</span></div></div>';
  $('#topbar').innerHTML = '<div class="breadcrumbs"><span>Личное пространство</span>' + icon('chevron') + '<strong>' + pages[page][0] + '</strong></div>' +
    '<button type="button" class="mobile-profile icon-button" data-action="profile" aria-label="Мой стиль">' + icon('person') + '</button>' +
    button('Добавить вещь', 'add', 'plus', 'primary compact');
}

function titleBlock(kicker, title, detail, side = '') {
  return '<div class="page-heading"><div>' + eyebrow(kicker) + '<h1>' + title + '</h1><p>' + detail + '</p></div>' + side + '</div>';
}

function media(item, classes = '') {
  if (!item) return '';
  return '<div class="item-media ' + escapeHtml(item.tone || 'natural') + ' ' + classes + '">' +
    (item.art ? art(item.art) : '<img alt="" loading="lazy" src="' + escapeHtml(item.photo) + '">') + '</div>';
}

function card(item, index) {
  return '<article class="garment-card">' + media(item) + '<span class="item-number">' + String(index + 1).padStart(2, '0') + '</span>' +
    (item.art ? '' : '<button class="icon-button item-edit" data-action="edit" data-id="' + escapeHtml(item.id) + '" type="button" aria-label="Редактировать: ' + escapeHtml(item.name) + '">' + icon('edit') + '</button>') +
    '<div class="garment-meta"><h3>' + escapeHtml(item.name) + '</h3><p>' + escapeHtml(state.options.categories[item.category]) + (item.color ? ' <span>·</span> ' + escapeHtml(item.color) : '') + '</p></div></article>';
}

function empty(symbol, title, detail, action = '') {
  return '<div class="empty"><span class="empty-icon">' + icon(symbol) + '</span><h3>' + title + '</h3><p>' + detail + '</p>' + action + '</div>';
}

function renderOverview() {
  const items = currentItems();
  const isDemo = activeScope() === 'demo';
  const date = '<span class="date-stamp">' + icon('calendar') + ' <span>' + escapeHtml(locale.format(new Date())) + '</span></span>';
  const greeting = state.profile.name ? 'Привет, ' + escapeHtml(state.profile.name) + '!' : 'Заглянем в шкаф?';
  return titleBlock('ВАШ ПЕРСОНАЛЬНЫЙ ГАРДЕРОБ', greeting, 'Одежда, которую вы любите. Сочетания, о которых ещё не думали.', date) +
    '<section class="hero" aria-labelledby="hero-title"><div class="hero-copy"><span class="hero-label">' + icon('sparkle') + ' ИДЕЯ ДЛЯ ОБРАЗА</span>' +
    '<h2 id="hero-title">Больше образов.<br><em>Меньше вещей.</em></h2><p>Подберём, что надеть, с учётом погоды, планов и вещей, которые уже есть у вас.</p>' +
    link('Подобрать образ', 'stylist', 'arrow', 'primary') + '</div>' +
    '<div class="hero-art" aria-hidden="true"><span class="hero-index">01 / THE WARDROBE EDIT</span><div class="arch"></div><div class="hero-garment hero-jeans">' + art('jeans') + '</div><div class="hero-garment hero-blazer">' + art('blazer') + '</div><div class="hero-garment hero-bag">' + art('bag') + '</div><span class="hero-sparkle">' + icon('sparkle') + '</span><span class="hero-caption">Иллюстрация · демоколлекция</span></div></section>' +
    '<section class="collection"><div class="section-heading"><div><h2>Ваш гардероб</h2>' + badge(isDemo ? 'Демо · ' + items.length : items.length + ' / ' + state.limit) + '</div>' + link('Весь гардероб', 'wardrobe') + '</div>' +
    (items.length ? '<div class="garment-grid">' + items.slice(0, 4).map(card).join('') + '</div>' : empty('hanger', 'Здесь будут ваши вещи', 'Начните с вещей, которые носите чаще всего.', button('Добавить вещь', 'add', 'plus'))) + '</section>';
}

function scopeToggle() {
  return '<div class="segmented" role="group" aria-label="Какой гардероб использовать">' +
    button('Мои вещи', 'scope-own', null, 'segment', 'aria-pressed="' + (activeScope() === 'own') + '"') +
    button('Демо', 'scope-demo', null, 'segment', 'aria-pressed="' + (activeScope() === 'demo') + '"') + '</div>';
}

function renderWardrobe() {
  const items = currentItems();
  const counts = items.reduce((total, item) => {
    total[item.category] = (total[item.category] || 0) + 1;
    return total;
  }, {});
  const visible = filter === 'all' ? items : items.filter((item) => item.category === filter);
  const isDemo = activeScope() === 'demo';
  const tabs = [['all', 'Все вещи'], ...Object.entries(state.options.categories).filter(([key]) => counts[key])];
  return titleBlock('01 / МОЯ КОЛЛЕКЦИЯ', 'Гардероб', 'Соберите цифровую копию шкафа и находите новые сочетания.', scopeToggle()) +
    '<div class="info-strip">' + icon('info') + '<p>' + (isDemo
      ? '<strong>Это пример гардероба.</strong> Демо-вещи не попадут в подборки из вашей одежды.'
      : '<strong>' + state.items.length + ' из ' + state.limit + ' вещей.</strong> Для первых образов хватит платья или пары «базовый верх + низ».') + '</p></div>' +
    (items.length ? '<div class="filter-row" role="group" aria-label="Категории">' + tabs.map(([key, label]) =>
      button(label + ' <small>' + (key === 'all' ? items.length : counts[key]) + '</small>', 'filter', null, 'filter', 'data-key="' + key + '" aria-pressed="' + (filter === key) + '"')
    ).join('') + '</div>' : '') +
    (visible.length ? '<div class="garment-grid">' + visible.map(card).join('') + '</div>' : empty('hanger', 'Пока ни одной вещи', 'Добавьте фото вещи или попробуйте стилиста с демоколлекцией.', button('Добавить вещь', 'add', 'plus')));
}

function formatTemperature(degrees) {
  return (degrees > 0 ? '+' : '') + degrees + ' °C';
}

function cityLabel(city) {
  return [...new Set([city.name, city.region, city.country].filter(Boolean))].join(', ');
}

function weatherPanel() {
  const city = state.location;
  const summary = forecast ? formatTemperature(forecast.temperature) + ' · ' + forecast.label : '';
  const detail = weatherBusy ? 'Запрашиваем погоду…' : weatherError ||
    (summary ? summary + ' · Open-Meteo' : 'Выберите город, чтобы автоматически учитывать погоду.');
  return '<span class="form-icon">' + icon('cloud') + '</span><div class="weather-summary"><strong>' +
    escapeHtml(city ? cityLabel(city) : 'Текущая погода') + '</strong><p role="status">' + escapeHtml(detail) + '</p></div>' +
    '<div class="weather-actions">' + (city && !weatherBusy ? button('Обновить', 'refresh-weather', null, 'text compact') : '') +
    button(city ? 'Изменить город' : 'Выбрать город', 'choose-city', null, 'secondary compact') + '</div>';
}

function manualWeatherInputs() {
  if (forecast || weatherBusy) return '';
  return '<p class="form-hint">Пока нет прогноза, можно указать погоду вручную.</p><div class="form-grid weather-fields">' +
    '<label>Температура, °C<input name="temperature" type="number" min="-60" max="60" step="1" required value="' + escapeHtml(context.temperature) + '"></label>' +
    '<label>Погода<select name="weather">' + selectOptions(state.options.weather, context.weather) + '</select></label></div>';
}

function refreshWeatherDisplay() {
  const panel = $('#weather-panel');
  const inputs = $('#weather-inputs');
  if (panel) panel.innerHTML = weatherPanel();
  if (inputs) inputs.innerHTML = manualWeatherInputs();
}

async function refreshWeather() {
  if (!state.location || weatherBusy) return;
  const owner = weatherRevision;
  weatherUpdatedAt = Date.now();
  weatherBusy = true;
  weatherError = '';
  refreshWeatherDisplay();
  try {
    const result = await api('weather/current');
    if (owner === weatherRevision) forecast = result;
  } catch (error) {
    if (owner === weatherRevision) {
      forecast = null;
      weatherError = error.message;
    }
  } finally {
    if (owner === weatherRevision) {
      weatherBusy = false;
      refreshWeatherDisplay();
    }
  }
}

function openCityDialog() {
  cityChoices = [];
  openDialog(dialogHeading('ПОГОДА', 'Выберите город') +
    '<form id="city-form"><p class="dialog-detail">Open-Meteo будет подставлять текущую погоду для автоподбора.</p>' +
    '<div class="city-search"><label>Название города<input name="name" minlength="2" maxlength="100" placeholder="Например, Екатеринбург" required></label>' +
    '<button type="submit" class="button primary">Найти</button></div>' +
    '<p class="form-error" role="alert"></p><div id="city-results" class="city-results" aria-live="polite"></div></form>');
  $('#city-form input', dialog).focus();
}

async function findCities(form) {
  const submit = $('[type="submit"]', form);
  if (submit.disabled) return;
  const results = $('#city-results', form);
  submit.disabled = true;
  fieldError(form, '');
  results.textContent = 'Ищем город…';
  try {
    const data = await api('weather/cities?name=' + encodeURIComponent(form.elements.name.value.trim()));
    if (!dialog.open || !dialog.contains(form)) return;
    cityChoices = data.cities;
    results.innerHTML = cityChoices.length ? cityChoices.map((city, index) =>
      button(escapeHtml(cityLabel(city)), 'select-city', null, 'secondary', 'data-index="' + index + '"')).join('') :
      '<p class="form-hint">Ничего не найдено. Попробуйте другое написание.</p>';
  } catch (error) {
    results.textContent = '';
    fieldError(form, error.message);
  } finally {
    submit.disabled = false;
  }
}

function selectCity(trigger) {
  const city = cityChoices[Number(trigger.dataset.index)];
  if (!city) return;
  commitDialog(trigger.form, async () => {
    state.location = await api('weather/location', 'PUT', city);
    weatherRevision += 1;
    weatherUpdatedAt = 0;
    weatherBusy = false;
    weatherError = '';
    forecast = null;
    invalidateResults();
  });
}

function outfitVisual(outfit, isDemo) {
  const hasVisual = Object.hasOwn(state.visuals, outfit.id);
  let preview = '';
  if (hasVisual) {
    const version = visualVersions.get(outfit.id);
    const url = '/api/visuals/' + escapeHtml(outfit.id) + (version ? '?v=' + version : '');
    preview = '<figure class="mannequin"><a href="' + url + '" target="_blank" rel="noopener" aria-label="Открыть изображение образа на манекене">' +
      '<img src="' + url + '" alt="Образ на манекене: ' + escapeHtml(outfit.title) + '" loading="lazy"></a>' +
      '<figcaption>' + badge('GigaChat') + ' <span>Визуализация по фото вещей. Детали могут отличаться.</span></figcaption></figure>';
  }
  if (isDemo || !state.ai) return preview;
  const loading = visualBusy === outfit.id;
  const error = visualErrors.get(outfit.id);
  const label = loading ? 'Создаём изображение…' : hasVisual ? 'Сгенерировать заново' : 'Показать на манекене';
  return preview + '<div class="mannequin-actions">' + button(label,
    'visualize', 'sparkle', 'secondary', visualBusy ? 'disabled' : '') +
    (loading ? '<p class="form-hint" role="status">GigaChat анализирует фото вещей и рисует образ. Это может занять минуту или дольше.</p>' : '') +
    (error ? '<p class="form-error" role="alert">' + escapeHtml(error) + '</p>' : '') + '</div>';
}

function outfitCard(outfit, index, lookup, draft = false) {
  const items = outfit.item_ids.map((id) => lookup.get(id)).filter(Boolean);
  const saved = state.saved.find((entry) => entry.id === outfit.id);
  const rating = state.ratings[outfit.id] || 0;
  const isDemo = items.every((item) => item.art);
  const isManual = outfit.source === 'manual';
  const draftSaved = saved?.source === 'manual' && saved.title === outfit.title;
  return '<article class="outfit-card" data-outfit="' + escapeHtml(outfit.id) + '"><div class="outfit-visual"><div class="collage collage-' + items.length + '">' +
    items.map((item) => media(item)).join('') + '</div><span class="outfit-index">ОБРАЗ ' + String(index + 1).padStart(2, '0') + '</span>' +
    (draft ? '' : '<div class="outfit-save">' + miniButton(saved ? 'Убрать из сохранённого' : 'Сохранить образ', 'save-outfit', 'heart', Boolean(saved)) + '</div>') + '</div>' +
    '<div class="outfit-copy"><div class="outfit-tags">' + (isManual ? badge('Собран вручную') :
      badge(state.options.occasions[outfit.context.occasion]) + badge(formatTemperature(outfit.context.temperature)) +
      (outfit.context.weather !== 'clear' ? badge(state.options.weather[outfit.context.weather]) : '')) +
    (outfit.source === 'ai' ? badge('GigaChat') : '') + (isDemo ? badge('Демо') : '') + '</div><h3>' + escapeHtml(outfit.title) + '</h3>' +
    (outfit.reason ? '<p class="outfit-reason">' + escapeHtml(outfit.reason) + '</p>' : '') +
    '<ul class="item-list" aria-label="Вещи в образе">' + items.map((item) => '<li>' + escapeHtml(item.name) + '</li>').join('') + '</ul>' +
    (outfit.tip ? '<p class="outfit-tip">' + icon('info') + '<span>' + escapeHtml(outfit.tip) + '</span></p>' : '') +
    outfitVisual(outfit, isDemo) +
    (draft ? '<div class="draft-save">' + button(draftSaved ? 'Образ сохранён' : saved ? 'Обновить сохранённый образ' : 'Сохранить образ',
      'save-draft', draftSaved ? 'check' : 'heart', 'primary', draftSaved ? 'disabled' : '') + '</div>' : '') +
    (isManual ? '' : '<div class="outfit-feedback"><span>Подходит вам?</span>' + miniButton('Нравится', 'like-outfit', 'up', rating === 1) + miniButton('Не подходит', 'dislike-outfit', 'down', rating === -1) + '</div>') +
    '</div></article>';
}

function renderOutfits(collection) {
  const lookup = allItems();
  return '<div class="outfit-grid">' + collection.map((outfit, index) => outfitCard(outfit, index, lookup)).join('') + '</div>';
}

function draftReady() {
  const categories = new Set(state.items.filter((item) => draftIds.has(item.id)).map((item) => item.category));
  return categories.has('dress') || (categories.has('top') && categories.has('bottom'));
}

function renderDraftPreview() {
  if (!draftOutfit) return '';
  return '<div class="section-heading"><div><h2 id="draft-preview-title">Ваш образ</h2></div></div>' +
    outfitCard(draftOutfit, 0, allItems(), true);
}

function draftOption(item) {
  const checked = draftIds.has(item.id);
  return '<label class="draft-item"><input type="checkbox" name="draft-item" value="' + escapeHtml(item.id) + '"' +
    (checked ? ' checked' : draftIds.size >= 5 ? ' disabled' : '') + '>' + media(item) +
    '<span class="draft-item-name">' + escapeHtml(item.name) + '</span></label>';
}

function renderManualStylist() {
  if (!state.items.length) {
    return empty('hanger', 'В гардеробе пока пусто', 'Добавьте фото вещей, чтобы собрать из них образ.', button('Добавить вещь', 'add', 'plus'));
  }
  const groups = Object.entries(state.options.categories).map(([category, label]) => {
    const items = state.items.filter((item) => item.category === category);
    return items.length ? '<fieldset class="draft-group"><legend>' + escapeHtml(label) + '</legend><div class="draft-grid">' +
      items.map(draftOption).join('') + '</div></fieldset>' : '';
  }).join('');
  return '<form id="draft-form" class="stylist-form"><div class="form-intro"><span class="form-icon">' + icon('hanger') +
    '</span><div><h2>Выберите вещи</h2><p>Возьмите платье или пару «базовый верх + низ». Можно добавить верхний слой, обувь и аксессуары — всего до пяти вещей.</p></div></div>' +
    '<label class="draft-title">Название образа <small>(необязательно)</small><input name="draft-title" maxlength="90" placeholder="Например, выходной в городе" value="' +
    escapeHtml(draftTitle) + '"></label><div class="draft-groups">' + groups + '</div>' +
    '<p class="form-hint" id="draft-count" role="status">Выбрано ' + draftIds.size + ' из 5</p><p class="form-error" role="alert">' + escapeHtml(draftError) + '</p>' +
    '<div class="form-actions"><button type="submit" class="button primary"' + (!draftReady() || draftBusy ? ' disabled' : '') + '>' +
    icon('check') + ' Собрать образ</button>' + button('Очистить выбор', 'clear-draft', null, 'secondary', draftIds.size ? '' : 'disabled') + '</div></form>' +
    '<p class="form-hint">' + (state.ai ? 'Сборка и сохранение работают локально. Фото отправятся в GigaChat только по кнопке «Показать на манекене».'
      : 'Сборка и сохранение работают локально. Для манекена подключите GigaChat в .env.') + '</p>' +
    '<section class="collection draft-preview" id="draft-preview">' + renderDraftPreview() + '</section>';
}

function renderStylist() {
  const {occasions} = state.options;
  const isDemo = activeScope() === 'demo';
  const ready = currentItems().some((item) => item.category === 'dress') || ['top', 'bottom'].every((cat) => currentItems().some((item) => item.category === cat));
  const modes = '<div class="segmented stylist-modes" role="group" aria-label="Режим сборки образа">' +
    button('Автоподбор', 'stylist-auto', null, 'segment', 'aria-pressed="' + (stylistMode === 'auto') + '"') +
    button('Собрать вручную', 'stylist-manual', null, 'segment', 'aria-pressed="' + (stylistMode === 'manual') + '"') + '</div>';
  if (stylistMode === 'manual') {
    return titleBlock('02 / ПОДБОР ОБРАЗОВ', 'Стилист', 'Соберите своё сочетание и посмотрите, как оно выглядит на манекене.') + modes + renderManualStylist();
  }
  return titleBlock('02 / ПОДБОР ОБРАЗОВ', 'Стилист', 'Задайте контекст дня — мы соберём сочетания из выбранного гардероба.', scopeToggle()) + modes +
    '<div id="weather-panel" class="weather-panel">' + weatherPanel() + '</div>' +
    '<form id="stylist-form" class="stylist-form"><div class="form-intro"><span class="form-icon">' + icon('sparkle') + '</span><div><h2>Что у вас сегодня?</h2><p>' +
    (isDemo ? 'Подбор идёт по демоколлекции.' : 'Подбор идёт по вашим вещам.') + '</p></div></div>' +
    '<div class="context-fields"><label>Повод<select name="occasion">' + selectOptions(occasions, context.occasion) + '</select></label></div>' +
    '<div id="weather-inputs">' + manualWeatherInputs() + '</div>' +
    '<label>Пожелания <small>необязательно · для ИИ</small><textarea name="notes" rows="2" maxlength="280" placeholder="Например: утром встреча, вечером ужин">' + escapeHtml(context.notes) + '</textarea></label>' +
    '<div class="form-actions"><button type="submit" class="button primary" name="mode" value="full"' + (!ready || generating ? ' disabled' : '') + '>' + icon('sparkle') + ' Подобрать образы</button>' +
    '<button type="submit" class="button secondary" name="mode" value="quick"' + (!ready || generating ? ' disabled' : '') + '>' + icon('bolt') + ' Быстрые сборы</button></div>' +
    (!ready ? '<p class="form-hint">Для подбора добавьте платье или пару «базовый верх + низ».</p>' : '') + '</form>' +
    '<p class="form-hint">' + (isDemo ? 'Визуализация на манекене доступна для образов из ваших фото.' : state.ai
      ? 'По кнопке «Показать на манекене» фото вещей в образе отправятся в GigaChat.' : 'Для визуализации на манекене подключите GigaChat в .env.') + '</p>' +
    (generationError ? '<div class="info-strip is-error" role="alert">' + icon('info') + '<p>' + escapeHtml(generationError) + '</p></div>' : '') +
    (resultWarning ? '<div class="info-strip" role="status">' + icon('info') + '<p>' + escapeHtml(resultWarning) + '</p></div>' : '') +
    '<section class="collection" aria-labelledby="results-title" aria-busy="' + generating + '"><div class="section-heading"><div><h2 id="results-title">Подборка</h2></div></div>' +
    (generating ? '<div class="loading" role="status"><span></span> Собираем сочетания…</div>' : results.length ? renderOutfits(results) :
      empty('sparkle', 'Ваши образы появятся здесь', 'Каждый комплект включает только вещи из выбранного гардероба.') ) + '</section>';
}

function renderSaved() {
  return titleBlock('03 / ВАШИ ИДЕИ', 'Сохранённое', 'Удачные сочетания под рукой — чтобы не собирать их заново.', badge('Образов: ' + state.saved.length)) +
    (state.saved.length ? renderOutfits(state.saved) : empty('heart', 'Пока нет сохранённых образов', 'Нажмите на сердце рядом с понравившимся комплектом, и он появится здесь.', link('Открыть стилиста', 'stylist', 'arrow', 'primary')));
}

function render(focus = false) {
  const page = currentPage();
  renderChrome(page);
  content.innerHTML = {overview: renderOverview, wardrobe: renderWardrobe, stylist: renderStylist, saved: renderSaved}[page]();
  document.title = pages[page][0] + ' — StyleOS';
  if (focus) {
    window.scrollTo(0, 0);
    content.focus({preventScroll: true});
  }
  if (page === 'stylist' && stylistMode === 'auto' && state.location && Date.now() - weatherUpdatedAt >= 5 * 60 * 1000) {
    refreshWeather();
  }
}

function redrawResults() {
  const page = currentPage();
  const focusedButton = document.activeElement.closest('[data-outfit] button');
  const focusedCard = focusedButton?.closest('[data-outfit]');
  if (page === 'stylist' && stylistMode === 'manual') {
    const preview = $('#draft-preview');
    if (preview) preview.innerHTML = renderDraftPreview();
  } else if (page === 'stylist' && results.length) {
    const grid = $('.outfit-grid', content);
    if (grid) grid.outerHTML = renderOutfits(results);
  }
  if (page === 'saved') content.innerHTML = renderSaved();
  if (focusedCard) {
    const target = $('[data-outfit="' + focusedCard.dataset.outfit + '"] [data-action="' + focusedButton.dataset.action + '"]');
    (target || content).focus({preventScroll: true});
  }
}

function invalidateResults() {
  revision += 1;
  results = [];
  resultWarning = '';
  generationError = '';
}

function fieldError(form, message) {
  $('.form-error', form).textContent = message;
}

function showRecognitionReply(form, reply) {
  const panel = $('.recognition-response', form);
  const hasReply = typeof reply === 'string' && reply.length > 0;
  $('pre', panel).textContent = hasReply ? reply : '';
  panel.hidden = !hasReply;
  panel.open = hasReply;
}

function openDialog(inner) {
  returnFocus = document.activeElement;
  dialog.innerHTML = inner;
  dialog.showModal();
}

function dialogHeading(kicker, title) {
  return '<div class="dialog-heading"><div>' + eyebrow(kicker) + '<h2 id="dialog-title">' + title + '</h2></div>' +
    '<button type="button" class="icon-button" data-action="close" aria-label="Закрыть">' + icon('close') + '</button></div>';
}

function openItem(item) {
  selectedPhoto = '';
  photoVersion += 1;
  const {categories, styles, warmth} = state.options;
  openDialog(dialogHeading('ГАРДЕРОБ', item ? 'Изменить вещь' : 'Новая вещь') +
    '<form id="item-form" data-id="' + (item ? escapeHtml(item.id) : '') + '"><label class="upload"><input type="file" id="photo-file" accept="image/jpeg,image/png,image/webp" aria-label="Загрузить фото одежды">' +
    '<span class="upload-inner" id="photo-preview">' + (item ? '<img src="' + escapeHtml(item.photo) + '" alt="Фото вещи">' : icon('photo')) + '</span><span><strong>' +
    (item ? 'Заменить фото' : 'Выбрать фото') + '</strong><small>JPEG, PNG или WebP · до 15 МБ</small></span></label>' +
    '<div class="photo-link"><label for="photo-url">Или вставьте ссылку на фото</label>' +
    '<div class="photo-link-row"><input id="photo-url" type="text" inputmode="url" autocomplete="off" maxlength="4096" placeholder="https://…/photo.jpg" aria-describedby="photo-url-hint">' +
    button('Загрузить', 'import-photo', null, 'secondary compact') +
    '</div><small id="photo-url-hint">Нужна прямая ссылка на изображение, не на страницу товара.</small></div>' +
    (state.ai ? '<div class="analyze-row">' + button('Распознать ИИ', 'analyze', 'sparkle', 'secondary compact', 'disabled') + '<small>Фото отправится в GigaChat только по этой кнопке.</small></div>' :
      '<p class="form-hint">Заполните карточку вручную. Для распознавания подключите GigaChat в .env.</p>') +
    '<details class="recognition-response" hidden><summary>Ответ GigaChat</summary><pre tabindex="0"></pre></details>' +
    '<div class="form-grid item-fields"><label class="span-two">Название<input name="name" required maxlength="70" placeholder="Например, льняная рубашка" value="' + escapeHtml(item?.name) + '"></label>' +
    '<label>Категория<select name="category" aria-describedby="category-hint">' + selectOptions(categories, item?.category || 'top') + '</select></label>' +
    '<label>Цвет<input name="color" maxlength="40" placeholder="Например, белый" value="' + escapeHtml(item?.color) + '"></label>' +
    '<label>Теплота<select name="warmth">' + selectOptions(warmth, item?.warmth || 'medium') + '</select></label>' +
    '<label>Стиль<select name="style">' + selectOptions(styles, item?.style || 'any') + '</select></label>' +
    '<p class="form-hint span-two" id="category-hint"><strong>Базовый верх</strong> — футболка, рубашка или джемпер. <strong>Верхний слой</strong> — то, что обычно надеваете поверх: например, кардиган, жакет или куртка.</p></div>' +
    '<p class="form-error" role="alert"></p><div class="form-actions dialog-actions">' +
    (item ? button('Удалить', 'delete', 'trash', 'danger') : '') +
    '<button class="button primary" type="submit">' + icon('check') + ' Сохранить вещь</button></div></form>');
}

function openProfile() {
  openDialog(dialogHeading('НАСТРОЙКИ', 'Мой стиль') +
    '<form id="profile-form"><p class="dialog-detail">Аккаунт: ' + escapeHtml(state.account.email) + '</p><p class="dialog-detail">Подборки учитывают выбранный стиль и ваши оценки образов. При подключении ИИ можно добавить пожелания.</p>' +
    '<div class="form-grid item-fields"><label>Как к вам обращаться<input name="name" maxlength="36" value="' + escapeHtml(state.profile.name) + '"></label>' +
    '<label>Любимый стиль<select name="style">' + selectOptions(state.options.styles, state.profile.style) + '</select></label></div>' +
    '<label>Пожелания <small>необязательно · для ИИ</small><textarea name="notes" maxlength="280" rows="3" placeholder="Например: свободный силуэт, без каблуков">' + escapeHtml(state.profile.notes) + '</textarea></label>' +
    '<p class="form-error" role="alert"></p><div class="form-actions dialog-actions account-actions">' +
    button('Выйти', 'logout', null, 'text') + '<button class="button primary" type="submit">' + icon('check') + ' Сохранить</button></div></form>');
}

async function photoToJpeg(file) {
  if (file.size > 15 * 1024 * 1024) throw new Error('Выберите фото меньше 15 МБ.');
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) throw new Error('Выберите JPEG, PNG или WebP.');
  const objectUrl = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = objectUrl;
    try {
      await image.decode();
    } catch {
      throw new Error('Не удалось открыть фото.');
    }
    const scale = Math.min(1, 1100 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const drawing = canvas.getContext('2d');
    drawing.fillStyle = '#f5f1eb';
    drawing.fillRect(0, 0, canvas.width, canvas.height);
    drawing.drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', .86);
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

async function replacePhoto(form, loadImage, fromUrl = false) {
  const ownVersion = ++photoVersion;
  const analyzeButton = $('[data-action="analyze"]', form);
  const importButton = $('[data-action="import-photo"]', form);
  const deleteButton = $('[data-action="delete"]', form);
  const submit = $('[type="submit"]', form);
  const label = $('span', importButton);
  if (analyzeButton) analyzeButton.disabled = true;
  if (deleteButton) deleteButton.disabled = true;
  importButton.disabled = true;
  submit.disabled = true;
  label.textContent = fromUrl ? 'Загрузка…' : 'Загрузить';
  fieldError(form, '');
  try {
    const photo = await photoToJpeg(await loadImage());
    if (ownVersion !== photoVersion || !dialog.open || !dialog.contains(form)) return;
    selectedPhoto = photo;
    $('#photo-preview', form).innerHTML = '<img src="' + photo + '" alt="Загруженное фото">';
    showRecognitionReply(form, '');
    if (!fromUrl) $('#photo-url', form).value = '';
  } catch (error) {
    if (ownVersion === photoVersion) fieldError(form, error.message);
  } finally {
    if (ownVersion === photoVersion) {
      if (analyzeButton) analyzeButton.disabled = !selectedPhoto;
      if (deleteButton) deleteButton.disabled = false;
      importButton.disabled = false;
      submit.disabled = false;
      label.textContent = 'Загрузить';
    }
  }
}

function updatePhoto(input) {
  const file = input.files[0];
  if (!file) return;
  input.value = '';
  replacePhoto(input.form, () => file);
}

function importPhoto(trigger) {
  if (trigger.disabled || dialog.dataset.busy) return;
  const form = trigger.form;
  const input = $('#photo-url', form);
  const url = input.value.trim();
  if (!url) {
    fieldError(form, 'Вставьте ссылку на изображение.');
    input.focus();
    return;
  }
  replacePhoto(form, async () => {
    const response = await request('import-photo', 'POST', {url});
    return response.blob();
  }, true);
}

async function analyzePhoto(trigger) {
  if (!selectedPhoto) return;
  const form = trigger.form;
  const ownVersion = photoVersion;
  trigger.disabled = true;
  const label = $('span', trigger);
  label.textContent = 'Распознаём…';
  fieldError(form, '');
  showRecognitionReply(form, '');
  try {
    const {fields, raw_reply: rawReply} = await api('analyze', 'POST', {photo: selectedPhoto});
    if (ownVersion !== photoVersion || !dialog.open || !dialog.contains(form)) return;
    showRecognitionReply(form, rawReply);
    for (const [key, value] of Object.entries(fields)) form.elements.namedItem(key).value = value;
    notify('Данные заполнены. Проверьте карточку перед сохранением.');
  } catch (error) {
    if (ownVersion === photoVersion && dialog.open && dialog.contains(form)) {
      showRecognitionReply(form, error.rawReply);
      fieldError(form, error.message);
    }
  } finally {
    label.textContent = 'Распознать ИИ';
    if (ownVersion === photoVersion && dialog.contains(form)) trigger.disabled = false;
  }
}

async function commitDialog(form, operation) {
  if (dialog.dataset.busy) return;
  dialog.dataset.busy = 'true';
  const controls = [...form.querySelectorAll('button, input, select, textarea'), $('[data-action="close"]', dialog)];
  const enabled = controls.filter((control) => control && !control.disabled);
  enabled.forEach((control) => { control.disabled = true; });
  fieldError(form, '');
  try {
    await operation();
    dialog.close();
    render();
  } catch (error) {
    fieldError(form, error.message);
  } finally {
    delete dialog.dataset.busy;
    enabled.forEach((control) => { control.disabled = false; });
  }
}

async function generate(quick) {
  if (generating) return;
  if (weatherBusy && !forecast) return notify('Дождитесь загрузки погоды.');
  const owner = revision;
  generating = true;
  results = [];
  resultWarning = '';
  generationError = '';
  const payload = {
    ...context,
    temperature: Number(context.temperature),
    use_forecast: Boolean(forecast),
    demo: activeScope() === 'demo',
    quick,
  };
  render();
  try {
    const data = await api('outfits', 'POST', payload);
    if (owner === revision) {
      results = data.outfits;
      resultWarning = data.warning;
    }
  } catch (error) {
    if (error.service === 'weather') {
      forecast = null;
      weatherError = error.message;
      weatherUpdatedAt = Date.now();
    }
    if (owner === revision) generationError = error.message;
  } finally {
    generating = false;
    if (currentPage() === 'stylist' && stylistMode === 'auto') {
      render();
      if (owner === revision && results.length) {
        const target = $('#results-title');
        target.tabIndex = -1;
        target.focus({preventScroll: true});
        target.scrollIntoView({block: 'start'});
      }
    }
  }
}

function visibleOutfit(trigger) {
  const id = trigger.closest('[data-outfit]').dataset.outfit;
  if (currentPage() === 'saved') return state.saved.find((entry) => entry.id === id);
  if (stylistMode === 'manual') return draftOutfit?.id === id ? draftOutfit : null;
  return results.find((entry) => entry.id === id);
}

function updateDraftControls() {
  const form = $('#draft-form');
  if (!form) return;
  for (const input of form.querySelectorAll('[name="draft-item"]')) {
    input.checked = draftIds.has(input.value);
    input.disabled = !input.checked && draftIds.size >= 5;
  }
  $('#draft-count', form).textContent = 'Выбрано ' + draftIds.size + ' из 5';
  $('[type="submit"]', form).disabled = draftBusy || !draftReady();
  $('[data-action="clear-draft"]', form).disabled = !draftIds.size;
  fieldError(form, draftError);
}

function clearDraftPreview() {
  draftOutfit = null;
  draftError = '';
}

function draftName() {
  return draftTitle.trim() || 'Мой образ';
}

async function buildDraft() {
  if (draftBusy || !draftReady()) return;
  const ids = [...draftIds];
  draftBusy = true;
  clearDraftPreview();
  updateDraftControls();
  redrawResults();
  try {
    const outfit = await api('outfits/manual', 'POST', {item_ids: ids, title: draftName()});
    if (ids.length === draftIds.size && ids.every((id) => draftIds.has(id))) {
      draftOutfit = {...outfit, title: draftName()};
    }
  } catch (error) {
    draftError = error.message;
  } finally {
    draftBusy = false;
    updateDraftControls();
    redrawResults();
    const heading = $('#draft-preview-title');
    if (heading) {
      heading.tabIndex = -1;
      heading.focus({preventScroll: true});
      heading.scrollIntoView({block: 'start'});
    }
  }
}

async function actOnOutfit(action, trigger) {
  if (outfitBusy) return;
  const outfit = visibleOutfit(trigger);
  if (!outfit) return;
  const active = trigger.getAttribute('aria-pressed') === 'true';
  const next = action === 'store' ? 'save' : action === 'save' ? (active ? 'unsave' : 'save') : (active ? 'reset' : action);
  outfitBusy = true;
  try {
    const response = await api('outfits/action', 'POST', {...outfit, action: next});
    state.saved = response.saved;
    state.ratings = response.ratings;
    if (['saved', 'stylist'].includes(currentPage())) redrawResults();
    notify({save: 'Образ сохранён.', unsave: 'Образ убран из сохранённого.', like: 'Учтём в следующих подборках.', dislike: 'Учтём оценку при следующем подборе.', reset: 'Оценка снята.'}[next]);
  } catch (error) {
    notify(error.message, true);
  } finally {
    outfitBusy = false;
  }
}

async function showMannequin(trigger) {
  if (visualBusy) return;
  const outfit = visibleOutfit(trigger);
  if (!outfit) return;
  const id = outfit.id;
  const refresh = Object.hasOwn(state.visuals, id);
  const referenceSnapshot = () => JSON.stringify(outfit.item_ids.map((itemId) => state.items.find((item) => item.id === itemId)));
  const before = referenceSnapshot();
  visualBusy = id;
  visualErrors.delete(id);
  redrawResults();
  try {
    const visual = await api('visuals', 'POST', {item_ids: outfit.item_ids, refresh});
    if (before === referenceSnapshot()) {
      state.visuals[visual.id] = outfit.item_ids;
      visualVersions.set(visual.id, (visualVersions.get(visual.id) || 0) + 1);
      notify('Изображение образа готово.');
    }
  } catch (error) {
    visualErrors.set(id, error.message);
  } finally {
    visualBusy = '';
    redrawResults();
  }
}

function setScope(value, action) {
  if (scope === value) return;
  scope = value;
  filter = 'all';
  invalidateResults();
  render();
  $('[data-action="' + action + '"]', content)?.focus({preventScroll: true});
}

function keepContext(form) {
  context = {...context, ...Object.fromEntries(new FormData(form))};
}

document.addEventListener('click', (event) => {
  const trigger = event.target.closest('[data-action]');
  if (!trigger) return;
  const action = trigger.dataset.action;
  if (!state) {
    if (!authBusy && (action === 'auth-login' || action === 'auth-register')) {
      const email = $('#auth-form [name="email"]').value;
      authMode = action === 'auth-register' ? 'register' : 'login';
      renderAuth(email);
      $('#auth-form [name="email"]').focus();
    }
    return;
  }
  if (action === 'add') {
    if (state.items.length >= state.limit) return notify('Достигнут лимит: ' + state.limit + ' вещей.', true);
    openItem();
  } else if (action === 'edit') {
    const item = state.items.find((entry) => entry.id === trigger.dataset.id);
    if (item) openItem(item);
  } else if (action === 'profile') {
    openProfile();
  } else if (action === 'logout') {
    logout(trigger.form);
  } else if (action === 'choose-city') {
    openCityDialog();
  } else if (action === 'refresh-weather') {
    refreshWeather();
  } else if (action === 'select-city') {
    selectCity(trigger);
  } else if (action === 'close') {
    if (!dialog.dataset.busy) dialog.close();
  } else if (action === 'filter') {
    filter = trigger.dataset.key;
    render();
    $('[data-action="filter"][data-key="' + filter + '"]')?.focus({preventScroll: true});
  } else if (action === 'scope-own' || action === 'scope-demo') {
    setScope(action.slice(6), action);
  } else if (action === 'stylist-auto' || action === 'stylist-manual') {
    const mode = action === 'stylist-manual' ? 'manual' : 'auto';
    if (mode !== stylistMode) {
      stylistMode = mode;
      render();
      $('[data-action="' + action + '"]', content)?.focus({preventScroll: true});
    }
  } else if (action === 'clear-draft') {
    draftIds.clear();
    clearDraftPreview();
    updateDraftControls();
    redrawResults();
    $('[name="draft-item"]', content)?.focus({preventScroll: true});
  } else if (action === 'save-draft') {
    actOnOutfit('store', trigger);
  } else if (action === 'analyze') {
    analyzePhoto(trigger);
  } else if (action === 'import-photo') {
    importPhoto(trigger);
  } else if (action === 'visualize') {
    showMannequin(trigger);
  } else if (action.endsWith('-outfit')) {
    actOnOutfit(action.split('-')[0], trigger);
  } else if (action === 'delete') {
    if (!confirm('Удалить вещь и образы, в которые она входит?')) return;
    const form = trigger.form;
    commitDialog(form, async () => {
      state = await api('items/' + form.dataset.id, 'DELETE');
      if (draftIds.delete(form.dataset.id)) clearDraftPreview();
      filter = 'all';
      invalidateResults();
      notify('Вещь удалена.');
    });
  }
});

document.addEventListener('input', (event) => {
  if (event.target.form?.id === 'stylist-form') keepContext(event.target.form);
  if (event.target.name === 'draft-title') {
    draftTitle = event.target.value;
    if (draftOutfit) {
      draftOutfit = {...draftOutfit, title: draftName()};
      redrawResults();
    }
  }
});

document.addEventListener('change', (event) => {
  if (event.target.id === 'photo-file') updatePhoto(event.target);
  if (event.target.form?.id === 'stylist-form') keepContext(event.target.form);
  if (event.target.name === 'draft-item') {
    if (event.target.checked && draftIds.size < 5) draftIds.add(event.target.value);
    else if (!event.target.checked) draftIds.delete(event.target.value);
    clearDraftPreview();
    updateDraftControls();
    redrawResults();
  }
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && event.target.id === 'photo-url') {
    event.preventDefault();
    importPhoto($('[data-action="import-photo"]', event.target.form));
  }
});

document.addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target;
  if (form.id === 'auth-form') {
    submitAuth(form);
  } else if (form.id === 'city-form') {
    findCities(form);
  } else if (form.id === 'stylist-form') {
    keepContext(form);
    generate(event.submitter?.value === 'quick');
  } else if (form.id === 'draft-form') {
    buildDraft();
  } else if (form.id === 'profile-form') {
    const fields = Object.fromEntries(new FormData(form));
    commitDialog(form, async () => {
      state.profile = await api('profile', 'PUT', fields);
      invalidateResults();
      notify('Предпочтения сохранены.');
    });
  } else if (form.id === 'item-form') {
    if ($('[type="submit"]', form).disabled) return;
    const itemId = form.dataset.id;
    if (!selectedPhoto && !itemId) return fieldError(form, 'Сначала добавьте фото вещи.');
    const fields = Object.fromEntries(new FormData(form));
    if (selectedPhoto) fields.photo = selectedPhoto;
    commitDialog(form, async () => {
      const item = await api(itemId ? 'items/' + itemId : 'items', itemId ? 'PUT' : 'POST', fields);
      state.items = itemId ? state.items.map((entry) => entry.id === itemId ? item : entry) : [item, ...state.items];
      if (itemId) {
        if (draftIds.has(itemId)) clearDraftPreview();
        for (const [key, ids] of Object.entries(state.visuals)) {
          if (ids.includes(itemId)) delete state.visuals[key];
        }
      }
      scope = 'own';
      filter = 'all';
      invalidateResults();
      notify(itemId ? 'Карточка обновлена.' : 'Вещь добавлена в гардероб.');
    });
  }
});

dialog.addEventListener('cancel', (event) => {
  if (dialog.dataset.busy) event.preventDefault();
});
dialog.addEventListener('close', () => {
  selectedPhoto = '';
  photoVersion += 1;
  if (returnFocus?.isConnected) returnFocus.focus({preventScroll: true});
  else content.focus({preventScroll: true});
});
$('.skip').addEventListener('click', (event) => {
  event.preventDefault();
  content.focus();
  content.scrollIntoView();
});
window.addEventListener('hashchange', () => {
  if (state && location.hash !== '#content') render(true);
});

async function boot(focus = false) {
  try {
    state = await api('state');
    document.body.classList.remove('signed-out');
    render(focus);
  } catch (error) {
    if (error.status === 401) renderAuth();
    else content.innerHTML = empty('info', 'Не удалось открыть гардероб', escapeHtml(error.message));
  }
}

boot();
