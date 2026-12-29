// 朝夕 · 日历日记 —— 界面与交互
import { api } from "./api.js";
import { icon, LOGO_MARK, hydrateIcons, weatherIcon } from "./icons.js";
import {
  addDaysISO,
  addMonthsISO,
  clamp,
  debounce,
  diffDays,
  escapeHtml,
  formatBytes,
  formatClock,
  formatEditedLabel,
  formatMD,
  formatMinute,
  formatYMD,
  getFileExt,
  isEditableDate,
  monthGrid,
  pad2,
  parseISO,
  relativeDayLabel,
  toISO,
  truncate,
  uid,
  weekDays,
  weekdayCN,
  wordCount,
  WEEKDAYS_SHORT,
} from "./utils.js";
import { getBuiltinQuote, getEmptySubMessage } from "./quotes.js";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const NOTE_COLORS = ["amber", "mint", "peach", "sky", "lavender"];
const WEATHERS = [
  { key: "sunny", label: "晴" },
  { key: "partly", label: "多云" },
  { key: "overcast", label: "阴" },
  { key: "light-rain", label: "小雨" },
  { key: "heavy-rain", label: "大雨" },
  { key: "thunder", label: "雷阵雨" },
  { key: "snow", label: "雪" },
  { key: "fog", label: "雾" },
  { key: "wind", label: "风" },
];

const els = {
  app: $("#app"),
  splashLoader: $("#splashLoader"),
  splashError: $("#splashError"),
  topbar: $("#topbar"),
  profileBtn: $("#profileBtn"),
  profileAvatar: $("#profileAvatar"),
  profileName: $("#profileName"),
  profileGear: $("#profileGear"),
  quickThemeBtn: $("#quickThemeBtn"),
  windowControls: $("#windowControls"),
  winMinBtn: $("#winMinBtn"),
  winMaxBtn: $("#winMaxBtn"),
  winCloseBtn: $("#winCloseBtn"),
  winMaxIcon: $("#winMaxIcon"),
  globalSearch: $("#globalSearch"),
  globalSearchInput: $("#globalSearchInput"),
  globalSearchClear: $("#globalSearchClear"),
  globalSearchPanel: $("#globalSearchPanel"),
  globalSearchSummary: $("#globalSearchSummary"),
  globalSearchResults: $("#globalSearchResults"),
  globalSearchFoot: $("#globalSearchFoot"),
  todayBtn: $("#todayBtn"),
  prevBtn: $("#prevBtn"),
  nextBtn: $("#nextBtn"),
  calTitle: $("#calTitle"),
  calSubtitle: $("#calSubtitle"),
  viewToggle: $("#viewToggle"),
  addEventBtn: $("#addEventBtn"),
  calMenuAnchor: $("#calMenuAnchor"),
  calMenuBtn: $("#calMenuBtn"),
  calMenuPopover: $("#calMenuPopover"),
  calendarCard: $("#calendarCard"),
  calBody: $("#calBody"),
  diaryFrame: $("#diaryFrame"),
  diaryDateChip: $("#diaryDateChip"),
  diaryRelative: $("#diaryRelative"),
  saveState: $("#saveState"),
  editDiaryBtn: $("#editDiaryBtn"),
  weatherBtn: $("#weatherBtn"),
  weatherMenu: $("#weatherMenu"),
  moodBar: $("#moodBar"),
  moodCaption: $("#moodCaption"),
  diaryLastEdited: $("#diaryLastEdited"),
  diaryWordCount: $("#diaryWordCount"),
  diaryBodyWrap: $("#diaryBodyWrap"),
  diaryBody: $("#diaryBody"),
  diaryState: $("#diaryState"),
  diaryPlaceholder: $("#diaryPlaceholder"),
  quoteArea: $("#quoteArea"),
  quoteText: $("#quoteText"),
  quoteSource: $("#quoteSource"),
  editQuoteBtn: $("#editQuoteBtn"),
  quoteEditor: $("#quoteEditor"),
  quoteInput: $("#quoteInput"),
  quoteSaveBtn: $("#quoteSaveBtn"),
  quoteCancelBtn: $("#quoteCancelBtn"),
  insertTools: $("#insertTools"),
  diaryDropHint: $("#diaryDropHint"),
  notesBoards: $("#notesBoards"),
  notesDateHeading: $("#notesDateHeading"),
  notesClock: $("#notesClock"),
  notesRelative: $("#notesRelative"),
  addNoteBtn: $("#addNoteBtn"),
  addSectionBtn: $("#addSectionBtn"),
  settingsOverlay: $("#settingsOverlay"),
  settingsDrawer: $("#settingsDrawer"),
  closeSettingsBtn: $("#closeSettingsBtn"),
  settingsAvatar: $("#settingsAvatar"),
  usernameInput: $("#usernameInput"),
  saveNameBtn: $("#saveNameBtn"),
  usernameHint: $("#usernameHint"),
  usernameCount: $("#usernameCount"),
  uploadAvatarBtn: $("#uploadAvatarBtn"),
  resetAvatarBtn: $("#resetAvatarBtn"),
  avatarInput: $("#avatarInput"),
  themeOptions: $("#themeOptions"),
  customBgTile: $("#customBgTile"),
  customBgThumb: $("#customBgThumb"),
  customBgLabel: $("#customBgLabel"),
  customBgHint: $("#customBgHint"),
  customBgActions: $("#customBgActions"),
  changeBgBtn: $("#changeBgBtn"),
  removeBgBtn: $("#removeBgBtn"),
  bgInput: $("#bgInput"),
  exportCount: $("#exportCount"),
  exportStartInput: $("#exportStartInput"),
  exportEndInput: $("#exportEndInput"),
  exportPresets: $("#exportPresets"),
  exportRangeSummary: $("#exportRangeSummary"),
  exportAudioToggle: $("#exportAudioToggle"),
  exportWordBtn: $("#exportWordBtn"),
  exportWordBtnLabel: $("#exportWordBtnLabel"),
  exportWordHint: $("#exportWordHint"),
  traySwitch: $("#traySwitch"),
  autoStartSwitch: $("#autoStartSwitch"),
  traySettingDesc: $("#traySettingDesc"),
  autoStartDesc: $("#autoStartDesc"),
  systemSupportNote: $("#systemSupportNote"),
  systemDesktopActions: $("#systemDesktopActions"),
  quitAppBtn: $("#quitAppBtn"),
  storageTotal: $("#storageTotal"),
  storageMiniStats: $("#storageMiniStats"),
  storageBar: $("#storageBar"),
  storageCategories: $("#storageCategories"),
  storageFolderIcon: $("#storageFolderIcon"),
  storagePath: $("#storagePath"),
  storageDisk: $("#storageDisk"),
  openFolderBtn: $("#openFolderBtn"),
  toggleRelocateBtn: $("#toggleRelocateBtn"),
  refreshStorageBtn: $("#refreshStorageBtn"),
  relocatePanel: $("#relocatePanel"),
  relocateInput: $("#relocateInput"),
  browseFolderBtn: $("#browseFolderBtn"),
  confirmRelocateBtn: $("#confirmRelocateBtn"),
  cancelRelocateBtn: $("#cancelRelocateBtn"),
  relocateMessage: $("#relocateMessage"),
  aboutLogo: $("#aboutLogo"),
  aboutVersion: $("#aboutVersion"),
  aboutCreator: $("#aboutCreator"),
  modalRoot: $("#modalRoot"),
  toastRoot: $("#toastRoot"),
  lightbox: $("#lightbox"),
  lightboxClose: $("#lightboxClose"),
  lightboxImg: $("#lightboxImg"),
  lightboxCaption: $("#lightboxCaption"),
};

const state = {
  loaded: false,
  library: { version: "1.0.0", build: "拾光 · Glean", beta: false, minYear: 2020, maxYear: 2035 },
  today: "",
  settings: { username: "小柚同学", avatar: null, theme: "light", customBg: null, bgName: null },
  diaries: {},
  events: [],
  notes: [],
  quotes: {},
  sections: [],
  sectionOrder: [],
  // 视图
  view: "month",
  selectedDate: "",
  calendarCache: new Map(),
  yearPromises: new Map(),
  calRenderSeq: 0,
  // 日记编辑
  isEditing: false,
  weather: "sunny",
  mood: 50,
  moodDrag: null,
  diaryDirty: false,
  saveTimer: null,
  savePromise: null,
  savedRange: null,
  quoteEditing: false,
  quoteSaving: false,
  weatherMenuOpen: false,
  // 拖拽
  noteDrag: null,
  boardDrag: null,
  uploadingAttachment: false,
  pendingInsert: null,
  // 弹窗 / 设置
  modal: null,
  settingsOpen: false,
  themeBusy: false,
  storage: null,
  storageBusy: false,
  relocating: false,
  exporting: false,
  exportError: "",
  desktop: {
    ready: false,
    desktop: false,
    trayAvailable: false,
    trayEnabled: true,
    autoStartSupported: false,
    autoStart: false,
  },
  systemBusy: false,
  // 顶栏全局搜索
  gs: { open: false, index: -1, results: [], reqSeq: 0, timer: null, lastQuery: "" },
  dayTimer: null,
};

/* ==========================================================================
   小工具
   ========================================================================== */
function showToast(message, type = "success", duration = 2600) {
  if (!els.toastRoot || !message) return;
  while (els.toastRoot.children.length >= 3) {
    els.toastRoot.firstElementChild.remove();
  }
  const toast = document.createElement("div");
  toast.className = `toast is-${type}`;
  const iconName = type === "error" ? "warning" : type === "info" ? "info" : "check";
  toast.innerHTML = `${icon(iconName, 15, 2.1)}<span>${escapeHtml(message)}</span>`;
  els.toastRoot.appendChild(toast);
  setTimeout(() => {
    toast.classList.add("is-leaving");
    setTimeout(() => toast.remove(), 230);
  }, duration);
}

function setBusy(btn, busy, busyText = "处理中…") {
  if (!btn) return;
  if (busy) {
    if (btn.dataset.originalHtml === undefined) btn.dataset.originalHtml = btn.innerHTML;
    btn.disabled = true;
    btn.classList.add("is-busy");
    btn.innerHTML = `<span class="btn-spinner" aria-hidden="true"></span><span>${escapeHtml(busyText)}</span>`;
  } else {
    btn.disabled = false;
    btn.classList.remove("is-busy");
    if (btn.dataset.originalHtml !== undefined) {
      btn.innerHTML = btn.dataset.originalHtml;
      delete btn.dataset.originalHtml;
    }
  }
}

function isValidISO(value) {
  const s = String(value || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const d = parseISO(s);
  if (Number.isNaN(d.getTime())) return false;
  return toISO(d) === s;
}

function minDate() {
  return `${state.library.minYear}-01-01`;
}

function maxDate() {
  return `${state.library.maxYear}-12-31`;
}

function inRange(iso) {
  return isValidISO(iso) && iso >= minDate() && iso <= maxDate();
}

function mediaUrl(filename) {
  return filename ? `/media/${encodeURIComponent(filename)}` : "";
}

function sortedEventsFor(iso) {
  return state.events
    .filter((e) => e.date === iso)
    .slice()
    .sort((a, b) => {
      const ta = a.time || "99:99";
      const tb = b.time || "99:99";
      if (ta !== tb) return ta < tb ? -1 : 1;
      return String(a.createdAt || "").localeCompare(String(b.createdAt || ""));
    });
}

function getOrderedSections() {
  const byId = new Map(state.sections.map((s) => [s.id, s]));
  const ordered = [];
  for (const id of state.sectionOrder) {
    if (byId.has(id)) {
      ordered.push(byId.get(id));
      byId.delete(id);
    }
  }
  for (const sec of byId.values()) ordered.push(sec);
  return ordered;
}

function setSaveState(text, kind = "") {
  els.saveState.textContent = text || "";
  els.saveState.classList.toggle("is-error", kind === "error");
  els.saveState.classList.toggle("is-saved", kind === "saved");
}

/* ==========================================================================
   头像、主题、个人资料
   ========================================================================== */
function avatarInitial() {
  // 默认头像始终是「柚」字；上传了自定义头像后才替换为图片。
  return "柚";
}

function paintAvatar(container) {
  if (!container) return;
  container.innerHTML = "";
  const initial = avatarInitial();
  if (state.settings.avatar) {
    const img = document.createElement("img");
    img.src = mediaUrl(state.settings.avatar);
    img.alt = `${state.settings.username}的头像`;
    img.draggable = false;
    img.addEventListener("error", () => {
      img.remove();
      container.textContent = initial;
    });
    container.appendChild(img);
  } else {
    container.textContent = initial;
  }
}

function renderProfile() {
  els.profileName.textContent = state.settings.username;
  paintAvatar(els.profileAvatar);
  paintAvatar(els.settingsAvatar);
}

function applyTheme() {
  const { theme, customBg } = state.settings;
  els.app.dataset.theme = theme;
  if (customBg) {
    els.app.style.setProperty("--custom-bg-image", `url("${mediaUrl(customBg)}")`);
  } else {
    els.app.style.removeProperty("--custom-bg-image");
  }
  const nextTheme = theme === "dark" ? "light" : "dark";
  els.quickThemeBtn.innerHTML = icon(theme === "dark" ? "sun" : "moon", 18);
  els.quickThemeBtn.title = theme === "dark" ? "切换到白天模式" : "切换到黑夜模式";
  els.quickThemeBtn.setAttribute("aria-label", els.quickThemeBtn.title);
  document.body.style.background = theme === "dark" ? "#101418" : theme === "custom" ? "#d8cfbf" : "#f2ede3";
}

function renderThemeTiles() {
  const { theme, customBg, bgName } = state.settings;
  $$(".theme-tile[data-theme-choice]", els.themeOptions).forEach((tile) => {
    const choice = tile.dataset.themeChoice;
    const active = choice === theme;
    tile.classList.toggle("is-active", active);
    tile.setAttribute("aria-pressed", String(active));
  });
  const hasBg = Boolean(customBg);
  els.customBgTile.classList.toggle("has-bg", hasBg);
  els.customBgThumb.hidden = !hasBg;
  const plus = $(".custom-plus", els.customBgTile);
  if (plus) plus.hidden = hasBg;
  if (hasBg) {
    els.customBgThumb.style.backgroundImage = `url("${mediaUrl(customBg)}")`;
    els.customBgLabel.textContent = bgName || "自定义背景";
    els.customBgHint.textContent = theme === "custom" ? "正在使用 · 点击可更换图片" : "已选好 · 点击启用这张背景";
  } else {
    els.customBgThumb.style.backgroundImage = "";
    els.customBgLabel.textContent = "自定义背景";
    els.customBgHint.textContent = "点击大加号，放入你喜欢的风景";
  }
  els.customBgTile.title = hasBg
    ? theme === "custom"
      ? "更换自定义背景图片"
      : "启用自定义背景"
    : "选择一张图片作为自定义背景";
  els.customBgActions.hidden = !hasBg;
}

function renderAbout() {
  els.aboutLogo.innerHTML = LOGO_MARK;
  const { version, build, beta } = state.library;
  els.aboutVersion.textContent = `版本 v${version} · 代号「${build}」 · ${beta ? "测试版" : "正式版"}`;
  if (els.aboutCreator) els.aboutCreator.innerHTML = '<span>创作者</span><strong>Miolawa</strong>';
}

function applySettings(settings) {
  state.settings = { ...state.settings, ...settings };
  applyTheme();
  renderProfile();
  renderThemeTiles();
}

function applyData(data) {
  const d = data || {};
  state.settings = {
    username: "小柚同学",
    avatar: null,
    theme: "light",
    customBg: null,
    bgName: null,
    ...(d.settings || {}),
  };
  state.diaries = d.diaries || {};
  state.events = Array.isArray(d.events) ? d.events : [];
  state.notes = Array.isArray(d.notes) ? d.notes : [];
  state.quotes = d.quotes || {};
  state.sections = Array.isArray(d.sections) ? d.sections : [];
  state.sectionOrder = Array.isArray(d.sectionOrder) ? d.sectionOrder.slice() : state.sections.map((s) => s.id);
}

async function chooseTheme(choice) {
  if (state.themeBusy) return;
  const cur = state.settings.theme;
  if (choice === "custom") {
    if (!state.settings.customBg) {
      els.bgInput.click();
      return;
    }
    if (cur === "custom") {
      els.bgInput.click();
      return;
    }
  } else if (cur === choice) {
    return;
  }
  state.themeBusy = true;
  try {
    const res = await api.post("/api/settings", { theme: choice });
    applySettings(res.settings);
    if (choice === "custom") showToast("已启用自定义背景", "success", 2000);
  } catch (err) {
    showToast(err.message || "外观切换失败", "error");
  } finally {
    state.themeBusy = false;
  }
}

/* ==========================================================================
   设置抽屉：账号 / 外观 / 存储 / 关于
   ========================================================================== */
function updateUsernameCount() {
  const len = els.usernameInput.value.length;
  els.usernameCount.textContent = `${len} / 20`;
}

function openSettings() {
  els.settingsOverlay.hidden = false;
  state.settingsOpen = true;
  els.usernameInput.value = state.settings.username;
  updateUsernameCount();
  els.usernameHint.textContent = "最多 20 个字符";
  els.usernameHint.classList.remove("is-error");
  renderProfile();
  renderThemeTiles();
  renderAbout();
  els.relocatePanel.hidden = true;
  els.relocateMessage.textContent = "";
  els.relocateMessage.classList.remove("is-error");
  renderStorage();
  refreshStorage();
  requestAnimationFrame(() => {
    els.settingsDrawer.focus({ preventScroll: true });
  });
}

function closeSettings() {
  els.settingsOverlay.hidden = true;
  state.settingsOpen = false;
  if (els.profileBtn) els.profileBtn.focus({ preventScroll: true });
}

async function saveUsername() {
  const raw = els.usernameInput.value;
  const name = raw.trim();
  if (!name) {
    els.usernameHint.textContent = "用户名不能为空，写一个称呼吧";
    els.usernameHint.classList.add("is-error");
    els.usernameInput.focus();
    return;
  }
  if (Array.from(name).length > 20 || name.length > 20) {
    els.usernameHint.textContent = "用户名最多 20 个字符";
    els.usernameHint.classList.add("is-error");
    els.usernameInput.focus();
    return;
  }
  if (name === state.settings.username) {
    els.usernameHint.textContent = "这就是现在的名字";
    els.usernameHint.classList.remove("is-error");
    showToast("名字没有变化", "info", 1600);
    return;
  }
  els.usernameHint.classList.remove("is-error");
  setBusy(els.saveNameBtn, true, "保存中");
  try {
    const res = await api.post("/api/settings", { username: name });
    state.settings = { ...state.settings, ...res.settings };
    els.usernameInput.value = state.settings.username;
    updateUsernameCount();
    renderProfile();
    els.usernameHint.textContent = "已保存，新名字很好看";
    showToast("用户名已更新");
  } catch (err) {
    els.usernameHint.textContent = err.message || "保存失败，请重试";
    els.usernameHint.classList.add("is-error");
  } finally {
    setBusy(els.saveNameBtn, false);
  }
}

async function uploadAvatar(file) {
  if (!file) return;
  if (file.size > 5 * 1024 * 1024) {
    showToast("头像不能超过 5MB，请换一张小一些的图片", "error");
    return;
  }
  setBusy(els.uploadAvatarBtn, true, "上传中");
  try {
    const res = await api.upload("/api/settings/avatar", file);
    applySettings(res.settings);
    showToast("头像已换好");
    refreshStorage();
  } catch (err) {
    showToast(err.message || "头像上传失败", "error");
  } finally {
    setBusy(els.uploadAvatarBtn, false);
  }
}

async function resetAvatar() {
  if (!state.settings.avatar) {
    showToast("现在用的就是默认头像", "info", 1800);
    return;
  }
  try {
    const res = await api.del("/api/settings/avatar");
    applySettings(res.settings);
    showToast("已恢复默认头像", "success", 1800);
    refreshStorage();
  } catch (err) {
    showToast(err.message || "恢复默认头像失败", "error");
  }
}

async function uploadBackground(file) {
  if (!file) return;
  if (file.size > 15 * 1024 * 1024) {
    showToast("背景图片不能超过 15MB，请压缩后再试", "error");
    return;
  }
  setBusy(els.changeBgBtn, true, "处理中");
  try {
    const res = await api.upload("/api/settings/background", file);
    applySettings(res.settings);
    showToast("自定义背景已换好");
    refreshStorage();
  } catch (err) {
    showToast(err.message || "背景图片设置失败", "error");
  } finally {
    setBusy(els.changeBgBtn, false);
  }
}

async function removeBackground() {
  if (!state.settings.customBg) return;
  setBusy(els.removeBgBtn, true, "移除中");
  try {
    const res = await api.del("/api/settings/background");
    applySettings(res.settings);
    showToast("已移除自定义背景");
    refreshStorage();
  } catch (err) {
    showToast(err.message || "移除背景失败", "error");
  } finally {
    setBusy(els.removeBgBtn, false);
  }
}

function setRelocateMessage(text, isError = false) {
  els.relocateMessage.textContent = text || "";
  els.relocateMessage.classList.toggle("is-error", Boolean(isError));
}

function renderStorage() {
  const s = state.storage;
  if (!s) {
    els.storageTotal.textContent = "统计中…";
    els.storageMiniStats.textContent = "";
    els.storageBar.innerHTML = '<span class="storage-seg seg-empty"></span>';
    els.storageCategories.innerHTML = "";
    els.storagePath.textContent = "读取中…";
    els.storageDisk.textContent = "";
    return;
  }
  els.storageTotal.textContent = formatBytes(s.totalBytes);
  const counts = s.counts || {};
  els.storageMiniStats.textContent = `${counts.diaries ?? 0} 篇日记 · ${counts.events ?? 0} 条日程\n${counts.notes ?? 0} 张便签 · ${counts.attachments ?? 0} 个附件`;
  const total = Number(s.totalBytes) || 0;
  const cats = Array.isArray(s.categories) ? s.categories : [];
  const segKeys = ["data", "attachments", "media", "backups"];
  if (total > 0) {
    els.storageBar.innerHTML = cats
      .map((c, i) => {
        const bytes = Number(c.bytes) || 0;
        if (bytes <= 0) return "";
        const pct = Math.max(1.2, (bytes / total) * 100);
        return `<span class="storage-seg seg-${escapeHtml(segKeys[i] || c.key || "data")}" style="width:${pct.toFixed(2)}%" title="${escapeHtml(c.label)} ${formatBytes(bytes)}"></span>`;
      })
      .join("");
  } else {
    els.storageBar.innerHTML = '<span class="storage-seg seg-empty"></span>';
  }
  els.storageCategories.innerHTML = cats
    .map((c, i) => {
      const key = segKeys[i] || c.key || "data";
      return `<div class="storage-cat"><span class="cat-dot" style="background:var(--chart-${(i % 4) + 1})"></span><span class="cat-label">${escapeHtml(c.label)}</span><span class="cat-value">${formatBytes(c.bytes)}</span></div>`;
    })
    .join("");
  els.storagePath.textContent = s.path || "—";
  els.storagePath.title = s.path || "";
  if (typeof s.freeBytes === "number" && typeof s.diskTotalBytes === "number" && s.diskTotalBytes > 0) {
    const pct = ((total / s.diskTotalBytes) * 100).toFixed(3);
    els.storageDisk.textContent = `所在磁盘剩余 ${formatBytes(s.freeBytes)}，共 ${formatBytes(s.diskTotalBytes)}；朝夕占用约 ${pct}%。`;
  } else {
    els.storageDisk.textContent = "所在磁盘的剩余空间暂时无法读取，不影响数据保存。";
  }
}

async function refreshStorage(showError = false) {
  if (state.storageBusy) return;
  state.storageBusy = true;
  try {
    const res = await api.get("/api/storage");
    state.storage = res.storage;
    renderStorage();
  } catch (err) {
    if (showError) showToast(err.message || "读取存储信息失败", "error");
    if (!state.storage) els.storageTotal.textContent = "暂时无法读取";
  } finally {
    state.storageBusy = false;
  }
}

async function doRelocate(onConflict = null) {
  if (state.relocating) return;
  const path = els.relocateInput.value.trim();
  if (!path) {
    setRelocateMessage("请输入新的文件夹路径，或点「浏览…」选择位置。", true);
    els.relocateInput.focus();
    return;
  }
  // 迁移前确保日记已经落盘，避免切换数据源时丢失未保存的文字
  const saved = await flushDiarySave();
  if (!saved) {
    setRelocateMessage("当前日记还没有保存成功，请稍后再迁移，避免丢失文字。", true);
    return;
  }
  state.relocating = true;
  setBusy(els.confirmRelocateBtn, true, "迁移中…");
  els.browseFolderBtn.disabled = true;
  els.relocateInput.disabled = true;
  setRelocateMessage("正在复制并校验数据，请不要关闭朝夕…", false);
  try {
    const payload = { path };
    if (onConflict) payload.onConflict = onConflict;
    const res = await api.post("/api/storage/relocate", payload);
    if (res.conflict) {
      setRelocateMessage("", false);
      openConfirm({
        title: "这个文件夹里已有朝夕数据",
        message: "目标位置已经有一份朝夕的数据。\n继续迁移会把两边的日记、日程、便签与句签合并，同一天日记或同一张便签的冲突以当前数据为准。",
        confirmText: "合并并迁移",
        cancelText: "换一个文件夹",
        iconName: "folder",
        danger: false,
        onConfirm: () => {
          setTimeout(() => doRelocate("merge"), 80);
          return true;
        },
      });
      return;
    }
    if (res.storage) {
      state.storage = res.storage;
      renderStorage();
    }
    if (res.unchanged) {
      setRelocateMessage(res.message || "这里已经是当前的存储位置了。", false);
      showToast(res.message || "这里已经是当前的存储位置了", "info");
      return;
    }
    if (res.ok) {
      setRelocateMessage(`${res.message || "存储位置已更新"}：${res.path || path}${res.merged ? "（已合并目标位置中的旧数据）" : ""}`, false);
      showToast(res.merged ? "已合并并迁移到新位置" : "存储位置已更新");
      if (res.data) {
        const prevSelected = state.selectedDate;
        const prevView = state.view;
        await adoptServerData(res.data, { selectedDate: prevSelected, view: prevView });
        els.usernameInput.value = state.settings.username;
        updateUsernameCount();
      }
      await refreshStorage();
    }
  } catch (err) {
    setRelocateMessage(err.message || "迁移失败，原数据未受影响", true);
    showToast(err.message || "迁移失败，原数据未受影响", "error");
  } finally {
    state.relocating = false;
    setBusy(els.confirmRelocateBtn, false);
    els.browseFolderBtn.disabled = false;
    els.relocateInput.disabled = false;
  }
}

async function browseFolder() {
  try {
    const res = await api.post("/api/system/pick-folder", {});
    if (res.ok && res.path) {
      els.relocateInput.value = res.path;
      setRelocateMessage("", false);
      els.relocateInput.focus();
    } else if (!res.supported) {
      showToast("当前打开方式不支持系统文件夹选择，请直接把路径粘贴到输入框里", "info", 3600);
      els.relocateInput.focus();
    } else if (res.error) {
      showToast(res.error, "error");
    }
  } catch (err) {
    showToast(err.message || "无法打开文件夹选择器", "error");
  }
}

/* ==========================================================================
   桌面外壳、系统托盘与 Word 导出
   ========================================================================== */
function desktopApi() {
  return (window.pywebview && window.pywebview.api) || null;
}

function setupDesktopBridge() {
  window.__zhaoxiSyncSystem = () => {
    refreshSystemStatus(true);
  };
  window.__zhaoxiAfterWindowChange = () => {
    syncDesktopWindowState();
  };
  window.__zhaoxiOnHiddenToTray = () => {
    // 窗口隐藏期间无需额外动作；重新唤起时由 _on_shown 调用 TrayRestore。
  };
  window.__zhaoxiOnTrayRestore = () => {
    syncDesktopWindowState();
    refreshSystemStatus(true);
  };
  window.addEventListener("pywebviewready", initDesktopShell);
  // 某些 WebView2 版本会在脚本执行前就绪，这里补一次检测。
  setTimeout(() => {
    if (desktopApi() && !state.desktop.ready) initDesktopShell();
  }, 60);
}

async function initDesktopShell() {
  const api = desktopApi();
  if (!api || state.desktop.ready) return;
  state.desktop.ready = true;
  state.desktop.desktop = true;
  document.body.classList.add("is-desktop");
  els.app.classList.add("is-desktop");
  els.windowControls.hidden = false;
  document.documentElement.classList.add("has-desktop-shell");
  bindDesktopShellEvents(api);
  hydrateIcons(els.windowControls);
  await syncDesktopWindowState();
  await refreshSystemStatus(true);
  renderSystemSettings();
  updateExportSummary();
}

function bindDesktopShellEvents(api) {
  if (state.desktop.bound) return;
  state.desktop.bound = true;
  // 空白标题栏拖动 + 双击最大化（按钮、搜索框、头像都不拦截）
  els.topbar.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    if (e.target.closest("button, a, input, textarea, select, form, .profile, .window-controls, .global-search, .gs-panel")) return;
    e.preventDefault();
    try { api.begin_drag(); } catch (err) { /* 窗口已关闭时忽略 */ }
  });
  els.topbar.addEventListener("dblclick", (e) => {
    if (e.target.closest("button, a, input, textarea, select, form, .profile, .window-controls, .global-search, .gs-panel")) return;
    toggleWindowMaximize();
  });
  els.winMinBtn.addEventListener("click", () => {
    try { api.minimize_window(); } catch (err) { /* 忽略 */ }
  });
  els.winMaxBtn.addEventListener("click", toggleWindowMaximize);
  els.winCloseBtn.addEventListener("click", () => {
    try { api.close_window(); } catch (err) { /* 忽略 */ }
  });
  document.querySelectorAll(".resize-handle").forEach((handle) => {
    handle.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      try { api.begin_resize(handle.dataset.resize || "se"); } catch (err) { /* 忽略 */ }
    });
  });
}

async function toggleWindowMaximize() {
  const api = desktopApi();
  if (!api) return;
  try {
    await api.toggle_maximize();
  } catch (err) { /* 忽略 */ }
  await syncDesktopWindowState();
}

async function syncDesktopWindowState() {
  const api = desktopApi();
  if (!api) return;
  let maximized = false;
  try {
    maximized = Boolean(await api.is_maximized());
  } catch (err) {
    maximized = false;
  }
  document.body.classList.toggle("is-maximized", maximized);
  els.app.classList.toggle("is-maximized", maximized);
  if (els.winMaxIcon) els.winMaxIcon.innerHTML = icon(maximized ? "winRestore" : "winMax", 14);
  if (els.winMaxBtn) {
    els.winMaxBtn.title = maximized ? "还原窗口" : "最大化";
    els.winMaxBtn.setAttribute("aria-label", maximized ? "还原窗口" : "最大化");
  }
  updateWindowCloseTitle();
}

function updateWindowCloseTitle() {
  if (!els.winCloseBtn) return;
  const d = state.desktop;
  const label = d.desktop && d.trayEnabled && d.trayAvailable ? "关闭到系统托盘" : "关闭窗口";
  els.winCloseBtn.title = label;
  els.winCloseBtn.setAttribute("aria-label", label);
}

async function refreshSystemStatus(silent = true) {
  try {
    const res = await api.get("/api/system/info");
    const sys = res.system || {};
    state.desktop = {
      ...state.desktop,
      ...sys,
      desktop: Boolean(sys.desktop || state.desktop.desktop),
    };
  } catch (err) {
    if (!silent) showToast("暂时无法读取托盘与开机设置", "error");
  }
  renderSystemSettings();
  updateWindowCloseTitle();
  return state.desktop;
}

function renderSystemSettings() {
  if (!els.traySwitch) return;
  const d = state.desktop;
  const desktopMode = Boolean(d.desktop);
  const trayOn = desktopMode && Boolean(d.trayEnabled);
  const autoOn = desktopMode && Boolean(d.autoStart);
  const busy = state.systemBusy;
  els.traySwitch.setAttribute("aria-checked", String(trayOn));
  els.traySwitch.disabled = !desktopMode || !d.trayAvailable || busy;
  els.autoStartSwitch.setAttribute("aria-checked", String(autoOn));
  els.autoStartSwitch.disabled = !desktopMode || !d.autoStartSupported || busy;
  const notes = [];
  if (!desktopMode) {
    notes.push("当前是在浏览器里打开朝夕。使用朝夕桌面程序启动后，即可开启系统托盘常驻与开机自启动。");
  } else {
    if (!d.trayAvailable) notes.push("没有检测到可用的系统托盘组件，关闭窗口将直接退出朝夕。");
    if (!d.autoStartSupported) notes.push("当前运行方式不支持开机自启动，请使用安装后的朝夕或解压后的朝夕.exe 开启。");
  }
  els.systemSupportNote.hidden = notes.length === 0;
  els.systemSupportNote.textContent = notes.join(" ");
  if (els.systemDesktopActions) els.systemDesktopActions.hidden = !desktopMode;
  els.traySettingDesc.textContent = desktopMode
    ? (d.trayAvailable ? "关闭窗口时收进系统托盘继续守候，点击托盘图标即可回到朝夕。" : "当前环境未提供系统托盘。")
    : "仅在朝夕桌面版中可用。";
  els.autoStartDesc.textContent = desktopMode
    ? "登录 Windows 后自动在后台唤醒朝夕；第一次开机提醒需要先手动打开过朝夕。"
    : "仅在朝夕桌面版中可用。";
}

async function toggleSystemSetting(kind) {
  if (state.systemBusy) return;
  const desktopMode = Boolean(state.desktop.desktop);
  if (!desktopMode) {
    showToast("请使用朝夕桌面程序打开后再设置", "info", 2800);
    return;
  }
  const isTray = kind === "tray";
  const btn = isTray ? els.traySwitch : els.autoStartSwitch;
  if (!btn || btn.disabled) return;
  const next = btn.getAttribute("aria-checked") !== "true";
  state.systemBusy = true;
  btn.classList.add("is-busy");
  renderSystemSettings();
  try {
    const payload = isTray ? { trayEnabled: next } : { autoStart: next };
    const res = await api.post("/api/system/settings", payload);
    if (res.system) state.desktop = { ...state.desktop, ...res.system, desktop: true };
    if (isTray) {
      showToast(next ? "已开启系统托盘常驻，关闭窗口后会在这里等你" : "已关闭系统托盘常驻，关闭窗口将直接退出朝夕", "success", 3000);
    } else {
      showToast(next ? "已开启开机自启动，朝夕会在登录后静静候场" : "已关闭开机自启动", "success", 3000);
    }
  } catch (err) {
    showToast(err.message || "系统设置保存失败，请稍后再试", "error", 3600);
  } finally {
    state.systemBusy = false;
    btn.classList.remove("is-busy");
    renderSystemSettings();
    updateWindowCloseTitle();
  }
}

async function quitDesktopApp() {
  const bridge = desktopApi();
  if (!bridge || typeof bridge.quit_app !== "function") return;
  try {
    await flushDiarySave();
    await bridge.quit_app();
  } catch (err) {
    showToast("退出时遇到一点问题，请再试一次", "error");
  }
}

function updateExportSummary() {
  if (!els.exportCount || !els.exportWordBtn) return;
  const info = getExportSelection();
  const total = info.total;
  const count = info.dates.length;
  if (info.error) {
    els.exportCount.textContent = `共 ${total} 篇`;
    if (els.exportRangeSummary) {
      els.exportRangeSummary.textContent = info.error;
      els.exportRangeSummary.classList.add("is-error");
    }
  } else {
    els.exportCount.textContent = info.filtered ? `匹配 ${count} / ${total} 篇` : `共 ${total} 篇`;
    if (els.exportRangeSummary) {
      let desc = "全部日期";
      if (info.start && info.end) desc = `${info.start} 至 ${info.end}`;
      else if (info.start) desc = `${info.start} 起`;
      else if (info.end) desc = `截至 ${info.end}`;
      let tail = "";
      if (!total) tail = " · 暂无日记";
      else if (!count) tail = " · 该范围没有日记";
      else tail = ` · ${count} 篇`;
      els.exportRangeSummary.textContent = desc + tail;
      els.exportRangeSummary.classList.remove("is-error");
    }
  }
  const willZip = !info.error && count > 0 && info.packageAudio && info.audioCount > 0;
  if (!state.exporting) {
    els.exportWordBtn.disabled = Boolean(info.error) || count === 0;
    els.exportWordBtn.title = info.error || (count
      ? willZip
        ? `按日期顺序装订所选日记并打包 ${info.audioCount} 段语音`
        : "按日期顺序生成 Word 文档"
      : total ? "所选日期范围内还没有日记，换个日期试试" : "还没有日记，写下第一篇后即可导出");
    const label = $("#exportWordBtnLabel");
    if (label) label.textContent = willZip ? "导出为 ZIP（含语音）" : "导出为 Word 文档";
  }
  if (els.exportPresets) {
    const preset = info.start && info.end ? exportPresetRangeFor(info.start, info.end) : !info.start && !info.end ? "all" : "";
    $$("[data-export-preset]", els.exportPresets).forEach((btn) => {
      const active = btn.dataset.exportPreset === preset;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }
}

const EXPORT_HINT_DEFAULT = "含天气、心情、正文与自题句签；图片排入正文，语音与其他文件以名称标注";

function getExportSelection() {
  const diaryDates = Object.keys(state.diaries || {}).filter(isValidISO).sort();
  const start = (els.exportStartInput?.value || "").trim();
  const end = (els.exportEndInput?.value || "").trim();
  const packageAudio = els.exportAudioToggle ? Boolean(els.exportAudioToggle.checked) : true;
  const total = diaryDates.length;
  let error = "";
  if (start && !isValidISO(start)) error = "起始日期格式不正确";
  else if (end && !isValidISO(end)) error = "结束日期格式不正确";
  else if (start && end && start > end) error = "开始日期不能晚于结束日期";
  const filtered = Boolean(start || end);
  const dates = filtered && !error ? diaryDates.filter((d) => (!start || d >= start) && (!end || d <= end)) : error ? [] : diaryDates;
  let audioCount = 0;
  dates.forEach((d) => {
    const html = state.diaries[d]?.contentHtml || "";
    const matches = html.match(/class="[^"]*\bdiary-audio\b/g);
    if (matches) audioCount += matches.length;
  });
  return { total, start, end, packageAudio, dates, filtered, error, audioCount };
}

function exportPresetRangeFor(start, end) {
  if (!state.today) return "";
  const y = Number(state.today.slice(0, 4));
  const m = Number(state.today.slice(5, 7));
  const ym = state.today.slice(0, 7);
  const lastDay = new Date(y, m, 0).getDate();
  if (start === `${ym}-01` && end === `${ym}-${String(lastDay).padStart(2, "0")}`) return "month";
  if (start === `${y}-01-01` && end === `${y}-12-31`) return "year";
  return "";
}

function applyExportPreset(preset) {
  if (!els.exportStartInput || !els.exportEndInput) return;
  if (preset === "all" || preset === "clear") {
    els.exportStartInput.value = "";
    els.exportEndInput.value = "";
  } else if (preset === "month" || preset === "year") {
    const y = Number(state.today.slice(0, 4));
    const m = Number(state.today.slice(5, 7));
    if (preset === "month") {
      const ym = state.today.slice(0, 7);
      const lastDay = new Date(y, m, 0).getDate();
      els.exportStartInput.value = `${ym}-01`;
      els.exportEndInput.value = `${ym}-${String(lastDay).padStart(2, "0")}`;
    } else {
      els.exportStartInput.value = `${y}-01-01`;
      els.exportEndInput.value = `${y}-12-31`;
    }
  }
  els.exportWordHint.textContent = EXPORT_HINT_DEFAULT;
  els.exportWordHint.classList.remove("is-error");
  updateExportSummary();
}

async function exportDiariesToWord() {
  if (state.exporting) return;
  await flushDiarySave().catch(() => false);
  updateExportSummary();
  const info = getExportSelection();
  if (!info.total) {
    showToast("还没有写过的日记，先去记下今天吧", "info", 2800);
    return;
  }
  if (info.error) {
    showToast(info.error, "error", 3000);
    (info.start && info.end && info.start > info.end ? els.exportStartInput : els.exportStartInput).focus();
    return;
  }
  if (!info.dates.length) {
    showToast("所选日期范围内还没有日记，换个日期试试", "info", 3000);
    return;
  }
  const { start, end, packageAudio, dates, audioCount } = info;
  const willZip = packageAudio && audioCount > 0;
  state.exporting = true;
  els.exportWordHint.classList.remove("is-error");
  setBusy(els.exportWordBtn, true, willZip ? "正在打包…" : "正在装订…");
  try {
    const bridge = desktopApi();
    if (bridge && typeof bridge.export_diaries === "function") {
      const res = await bridge.export_diaries({ startDate: start, endDate: end, packageAudio });
      if (!res || res.ok === false) throw new Error((res && res.error) || "导出失败，请稍后再试");
      if (res.cancelled || !res.saved) {
        showToast("已取消导出", "info", 1600);
        return;
      }
      const isZip = res.kind === "zip";
      const name = res.filename || (isZip ? "朝夕日记.zip" : "朝夕日记.docx");
      els.exportWordHint.textContent = res.path ? `已保存到：${res.path}` : `已保存：${name}`;
      const n = res.diaryCount ?? dates.length;
      const a = res.audioCount ?? audioCount;
      showToast(isZip ? `已导出「${name}」，${n} 篇日记，附 ${a} 段语音` : `已导出「${name}」，共 ${n} 篇日记`, "success", 3800);
    } else {
      // 浏览器直接预览时走普通下载；桌面版由原生“另存为”对话框处理。
      const qs = new URLSearchParams();
      if (start) qs.set("start", start);
      if (end) qs.set("end", end);
      qs.set("audio", packageAudio ? "1" : "0");
      const link = document.createElement("a");
      link.href = `/api/export/word?${qs.toString()}`;
      link.download = "";
      link.rel = "noopener";
      document.body.appendChild(link);
      link.click();
      link.remove();
      const now = new Date();
      const todayTag = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
      const browserName = `朝夕日记_${todayTag}.${willZip ? "zip" : "docx"}`;
      els.exportWordHint.textContent = `已开始下载：${browserName}（${willZip ? "含 Word 与「音频附件」文件夹" : "Word 文档"}），请在浏览器下载列表中查看。`;
      showToast(willZip ? `已开始下载「${browserName}」，${dates.length} 篇日记，${audioCount} 段语音` : `已开始下载「${browserName}」，共 ${dates.length} 篇日记`, "success", 3200);
    }
  } catch (err) {
    els.exportWordHint.textContent = err.message || "导出失败，请稍后再试";
    els.exportWordHint.classList.add("is-error");
    showToast(err.message || "导出失败，请稍后再试", "error", 3600);
  } finally {
    state.exporting = false;
    setBusy(els.exportWordBtn, false);
    updateExportSummary();
  }
}

/* ==========================================================================
   启动与数据装载
   ========================================================================== */
function hydrateStaticUi() {
  els.profileGear.innerHTML = icon("settings", 16);
  els.quickThemeBtn.innerHTML = icon("moon", 18);
  els.prevBtn.innerHTML = icon("chevronLeft", 20);
  els.nextBtn.innerHTML = icon("chevronRight", 20);
  els.calMenuBtn.innerHTML = icon("more", 20);
  els.editQuoteBtn.innerHTML = icon("pen", 15);
  els.storageFolderIcon.innerHTML = icon("folder", 16);
  els.closeSettingsBtn.innerHTML = icon("close", 18);
  els.lightboxClose.innerHTML = icon("close", 22);
  els.aboutLogo.innerHTML = LOGO_MARK;
  els.globalSearchClear.innerHTML = icon("close", 12, 2.2);
  els.winMaxIcon.innerHTML = icon("winMax", 14);
  hydrateIcons(document);
  hydrateIcons(els.windowControls);
}

async function adoptServerData(data, opts = {}) {
  applyData(data);
  const keepDate = opts.selectedDate && inRange(opts.selectedDate) ? opts.selectedDate : state.today;
  state.selectedDate = keepDate;
  state.view = opts.view || state.view || "month";
  state.isEditing = false;
  state.diaryDirty = false;
  state.quoteEditing = false;
  state.savedRange = null;
  state.moodDrag = null;
  clearTimeout(state.saveTimer);
  applyTheme();
  renderProfile();
  renderAbout();
  renderThemeTiles();
  renderAll({ preserveScroll: false });
}

function renderAll(opts = {}) {
  renderProfile();
  renderCalendar();
  renderDiary({ focus: false });
  renderNotes({ preserveScroll: opts.preserveScroll !== false });
}

async function boot() {
  hydrateStaticUi();
  setupDesktopBridge();
  bindStaticEvents();
  bindDynamicInputs();
  try {
    const res = await api.get("/api/bootstrap");
    state.loaded = true;
    state.library = {
      version: res.version || "1.0.0",
      build: res.build || "拾光 · Glean",
      beta: res.beta === true,
      minYear: Number(res.minYear) || 2020,
      maxYear: Number(res.maxYear) || 2035,
    };
    applyData(res.data);
    state.today = res.today || toISO(new Date());
    if (!inRange(state.today)) state.today = toISO(new Date());
    state.selectedDate = state.today;
    state.view = "month";
    // 首次打开：当日日记直接处于可落笔状态，但不强行抢占焦点
    state.isEditing = true;
    applyTheme();
    renderProfile();
    renderAbout();
    renderThemeTiles();
    renderSystemSettings();
    updateExportSummary();
    renderCalendar();
    renderDiary({ focus: false });
    renderNotes({ preserveScroll: false });
    startClock();
    initGlobalSearch();
    els.app.classList.remove("is-loading");
    if (desktopApi()) initDesktopShell();
    refreshSystemStatus(true);
    setTimeout(() => {
      if (state.selectedDate === state.today && state.isEditing) {
        els.diaryBody.focus({ preventScroll: true });
        placeCaretAtEnd(els.diaryBody);
      }
    }, 420);
  } catch (err) {
    state.loaded = false;
    if (els.splashLoader) els.splashLoader.hidden = true;
    els.splashError.hidden = false;
    els.splashError.textContent = `朝夕没能准备好：${err.message || "未知错误"}\n请确认本地服务正常后重新打开应用。你的数据仍然安全地保存在本机。`;
  }
}

/* ==========================================================================
   顶栏全局搜索：用关键词找到对应的那一天
   ========================================================================== */
const GS_SUGGESTIONS = ["今天", "元旦", "清明", "中秋", "国庆"];

function initGlobalSearch() {
  if (!els.globalSearch || !els.globalSearchInput || state.gs.inited) return;
  state.gs.inited = true;
  els.globalSearch.addEventListener("submit", (e) => {
    e.preventDefault();
    clearTimeout(state.gs.timer);
    const query = els.globalSearchInput.value.trim();
    if (!query) {
      els.globalSearchInput.focus();
      return;
    }
    const alreadyShown = state.gs.open && state.gs.lastQuery === query && state.gs.results.length > 0;
    if (alreadyShown) {
      chooseGlobalSearchDate(state.gs.results[Math.max(0, state.gs.index)].date);
    } else {
      runGlobalSearch(query);
    }
  });
  els.globalSearchInput.addEventListener("focus", () => {
    if (!state.gs.open) openGlobalSearchPanel();
  });
  els.globalSearchInput.addEventListener("input", () => {
    clearTimeout(state.gs.timer);
    const raw = els.globalSearchInput.value;
    const query = raw.trim();
    els.globalSearch.classList.toggle("has-query", Boolean(raw));
    if (els.globalSearchClear) els.globalSearchClear.hidden = !raw;
    if (!query) {
      state.gs.reqSeq += 1;
      state.gs.results = [];
      state.gs.index = -1;
      state.gs.lastQuery = "";
      openGlobalSearchPanel();
      renderGlobalSearchIdle();
      return;
    }
    if (!state.gs.open) openGlobalSearchPanel();
    state.gs.results = [];
    state.gs.index = -1;
    state.gs.timer = setTimeout(() => runGlobalSearch(query), 150);
  });
  els.globalSearchInput.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (state.gs.open) {
        e.preventDefault();
        closeGlobalSearchPanel();
        els.globalSearchInput.blur();
      }
      return;
    }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!state.gs.open) openGlobalSearchPanel();
      const count = state.gs.results.length;
      if (!count) return;
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      let next = state.gs.index + step;
      if (next < 0) next = count - 1;
      if (next >= count) next = 0;
      setGlobalSearchActive(next, true);
      return;
    }
    if (e.key === "Enter") {
      e.preventDefault();
      clearTimeout(state.gs.timer);
      const query = els.globalSearchInput.value.trim();
      if (!query) return;
      if (state.gs.open && state.gs.lastQuery === query && state.gs.results.length) {
        const idx = state.gs.index >= 0 && state.gs.index < state.gs.results.length ? state.gs.index : 0;
        chooseGlobalSearchDate(state.gs.results[idx].date);
      } else {
        runGlobalSearch(query);
      }
    }
  });
  if (els.globalSearchClear) {
    els.globalSearchClear.addEventListener("click", () => {
      clearTimeout(state.gs.timer);
      els.globalSearchInput.value = "";
      els.globalSearch.classList.remove("has-query");
      els.globalSearchClear.hidden = true;
      state.gs.reqSeq += 1;
      state.gs.results = [];
      state.gs.index = -1;
      state.gs.lastQuery = "";
      openGlobalSearchPanel();
      renderGlobalSearchIdle();
      els.globalSearchInput.focus();
    });
  }
  els.globalSearchPanel.addEventListener("click", (e) => {
    const suggestion = e.target.closest("[data-gs-query]");
    if (suggestion) {
      els.globalSearchInput.value = suggestion.dataset.gsQuery;
      els.globalSearch.classList.add("has-query");
      if (els.globalSearchClear) els.globalSearchClear.hidden = false;
      els.globalSearchInput.focus();
      runGlobalSearch(suggestion.dataset.gsQuery);
      return;
    }
    const row = e.target.closest("[data-gs-date]");
    if (row) {
      chooseGlobalSearchDate(row.dataset.gsDate);
    }
  });
  els.globalSearchResults.addEventListener("pointermove", (e) => {
    const row = e.target.closest("[data-gs-index]");
    if (row) {
      const idx = Number(row.dataset.gsIndex);
      if (Number.isInteger(idx) && idx !== state.gs.index) setGlobalSearchActive(idx, false);
    }
  });
  els.globalSearch.addEventListener("focusout", () => {
    setTimeout(() => {
      if (state.gs.open && !els.globalSearch.contains(document.activeElement)) {
        closeGlobalSearchPanel();
      }
    }, 0);
  });
  document.addEventListener("pointerdown", (e) => {
    if (!state.gs.open) return;
    if (els.globalSearch.contains(e.target)) return;
    closeGlobalSearchPanel();
  });
  document.addEventListener("keydown", (e) => {
    const target = e.target;
    const typing = target && (
      target.tagName === "INPUT" ||
      target.tagName === "TEXTAREA" ||
      target.tagName === "SELECT" ||
      target.isContentEditable
    );
    if (typing) return;
    if ((e.key === "/" || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k"))) {
      const overlayOpen = !els.settingsOverlay.hidden || els.modalRoot.childElementCount > 0 || !els.lightbox.hidden;
      if (overlayOpen) return;
      e.preventDefault();
      els.globalSearchInput.focus();
      els.globalSearchInput.select();
      openGlobalSearchPanel();
    }
  });
}

function openGlobalSearchPanel() {
  if (!els.globalSearchPanel) return;
  state.gs.open = true;
  els.globalSearchPanel.hidden = false;
  els.globalSearchInput.setAttribute("aria-expanded", "true");
  if (!state.gs.lastQuery) renderGlobalSearchIdle();
}

function closeGlobalSearchPanel() {
  if (!els.globalSearchPanel) return;
  state.gs.open = false;
  els.globalSearchPanel.hidden = true;
  els.globalSearchInput.setAttribute("aria-expanded", "false");
  state.gs.index = -1;
  updateGlobalSearchActive();
}

function resetGlobalSearchAfterJump() {
  clearTimeout(state.gs.timer);
  state.gs.reqSeq += 1;
  state.gs.results = [];
  state.gs.index = -1;
  state.gs.lastQuery = "";
  els.globalSearchInput.value = "";
  els.globalSearch.classList.remove("has-query");
  if (els.globalSearchClear) els.globalSearchClear.hidden = true;
  closeGlobalSearchPanel();
}

function gsSuggestionsHtml(list) {
  return `<div class="gs-suggestions">${list.map((label) => `<button type="button" class="gs-suggestion" data-gs-query="${escapeHtml(label)}">${escapeHtml(label)}</button>`).join("")}</div>`;
}

function renderGlobalSearchIdle() {
  const recent = Object.keys(state.diaries || {}).sort().reverse().slice(0, 4);
  els.globalSearchSummary.textContent = recent.length ? "最近落笔的日子" : "在朝夕里，找回某一个日子";
  if (recent.length) {
    state.gs.results = recent.map((iso) => ({
      date: iso,
      sources: ["日记"],
      snippet: state.diaries[iso].contentText ? truncate(state.diaries[iso].contentText, 46) : "这一页留给了图片与便签。",
    }));
    state.gs.lastQuery = "";
    els.globalSearchResults.innerHTML = state.gs.results.map((item, idx) => globalSearchResultHtml(item, idx, "")).join("");
  } else {
    state.gs.results = [];
    state.gs.lastQuery = "";
    els.globalSearchResults.innerHTML = `<div class="gs-empty"><div class="gs-empty-art">${icon("search", 19)}</div><b>搜索一个词，回到那一天</b><small>输入关键词、日期或节日，朝夕会在日记、日程与便签里帮你翻找。也可以点下面的词试试。</small>${gsSuggestionsHtml(GS_SUGGESTIONS)}</div>`;
  }
  els.globalSearchFoot.innerHTML = recent.length
    ? `<span><kbd>↑</kbd> <kbd>↓</kbd> 选择 · <kbd>Enter</kbd> 跳转</span><span><kbd>Esc</kbd> 收起</span>`
    : `<span><kbd>Enter</kbd> 搜索</span><span>支持日期、节日与文字</span>`;
  state.gs.index = recent.length ? 0 : -1;
  updateGlobalSearchActive();
}

function highlightGlobalSnippet(text, query) {
  const raw = String(text || "").replace(/\s+/g, " ").trim();
  if (!raw) return "";
  const q = String(query || "").trim();
  if (!q) return escapeHtml(raw);
  const at = raw.toLowerCase().indexOf(q.toLowerCase());
  if (at < 0) return escapeHtml(raw);
  return `${escapeHtml(raw.slice(0, at))}<mark>${escapeHtml(raw.slice(at, at + q.length))}</mark>${escapeHtml(raw.slice(at + q.length))}`;
}

function globalSearchTagsHtml(item, query) {
  const tags = [];
  const seen = new Set();
  const add = (cls, text) => {
    if (!text || seen.has(text)) return;
    seen.add(text);
    tags.push(`<span class="gs-tag ${cls}">${escapeHtml(text)}</span>`);
  };
  for (const src of Array.isArray(item.sources) ? item.sources : []) {
    if (src === "日记") add("tag-diary", "日记");
    else if (src === "日程") add("tag-event", "日程");
    else if (src === "便签") add("tag-note", "便签");
  }
  if (item.festival) add("tag-event", item.festival);
  if (!tags.length) add("", item.lunar || "日期");
  return tags.join("");
}

function globalSearchResultHtml(item, idx, query, activeDate) {
  const iso = item.date;
  const year = iso.slice(0, 4);
  const month = Number(iso.slice(5, 7));
  const day = iso.slice(8, 10);
  const future = iso > state.today;
  const noteHtml = query
    ? highlightGlobalSnippet(item.snippet || item.lunar || "", query)
    : escapeHtml(item.snippet || item.lunar || "");
  return `<button type="button" class="gs-result${future ? " is-future" : ""}" role="option" aria-selected="false" data-gs-date="${iso}" data-gs-index="${idx}">
    <span class="gs-date-badge"><b>${day}</b><small>${month}月</small></span>
    <span class="gs-result-main">
      <span class="gs-result-top">
        <span class="gs-result-date">${year}年${month}月${Number(day)}日</span>
        <span class="gs-result-weekday">${weekdayCN(iso)}${iso === state.today ? " · 今天" : ""}</span>
        ${globalSearchTagsHtml(item, query)}
      </span>
      <p class="gs-result-note">${noteHtml}</p>
    </span>
    <span class="gs-result-arrow">${icon("chevronRight", 16)}</span>
  </button>`;
}

function renderGlobalSearchResults(query) {
  const results = state.gs.results;
  els.globalSearchSummary.innerHTML = results.length
    ? `找到 <b>${results.length}</b> 个与「${escapeHtml(truncate(query, 18))}」相关的日子`
    : `没有找到与「${escapeHtml(truncate(query, 18))}」相关的日子`;
  if (results.length) {
    els.globalSearchResults.innerHTML = results.map((item, idx) => globalSearchResultHtml(item, idx, query)).join("");
    els.globalSearchFoot.innerHTML = `<span><kbd>↑</kbd> <kbd>↓</kbd> 选择 · <kbd>Enter</kbd> 跳转</span><span>点击任意一条，翻到那一天</span>`;
  } else {
    els.globalSearchResults.innerHTML = `<div class="gs-empty"><div class="gs-empty-art">${icon("search", 19)}</div><b>这一页，暂时没有找到</b><small>换一个更短的关键词试试。日期、节日、日记、日程和便签里的文字都可以被找到。</small>${gsSuggestionsHtml(["元旦", "清明", "中秋", "国庆"])}</div>`;
    els.globalSearchFoot.innerHTML = `<span>没有匹配「${escapeHtml(truncate(query, 20))}」的记录</span><span>试试其他关键词</span>`;
  }
  state.gs.index = results.length ? 0 : -1;
  updateGlobalSearchActive();
}

async function runGlobalSearch(rawQuery) {
  const query = String(rawQuery || "").trim();
  if (!query) {
    renderGlobalSearchIdle();
    return;
  }
  const seq = ++state.gs.reqSeq;
  if (state.gs.lastQuery !== query) {
    els.globalSearchSummary.textContent = "正在翻找…";
    els.globalSearchResults.innerHTML = `<div class="gs-empty"><div class="gs-empty-art">${icon("search", 19)}</div><b>正在翻找那些日子…</b><small>日历、日记与便签，一个都不会漏掉。</small></div>`;
    els.globalSearchFoot.innerHTML = `<span>搜索「${escapeHtml(truncate(query, 22))}」</span><span>朝夕 · 本机检索</span>`;
    state.gs.results = [];
    state.gs.index = -1;
  }
  try {
    const res = await api.get(`/api/search?q=${encodeURIComponent(query)}&today=${encodeURIComponent(state.today)}`);
    if (seq !== state.gs.reqSeq) return;
    state.gs.results = Array.isArray(res.results) ? res.results : [];
    state.gs.lastQuery = query;
    renderGlobalSearchResults(query);
  } catch (err) {
    if (seq !== state.gs.reqSeq) return;
    state.gs.results = [];
    state.gs.lastQuery = "";
    els.globalSearchSummary.textContent = "搜索暂时没有回应";
    const detail = escapeHtml(err.message || "请稍后再试");
    els.globalSearchResults.innerHTML = `<div class="gs-empty"><div class="gs-empty-art">${icon("warning", 19)}</div><b>没能翻到那一页</b><small>${detail}</small></div>`;
    els.globalSearchFoot.innerHTML = `<span>请稍后再试一次</span>`;
  }
}

function setGlobalSearchActive(index, scroll = false) {
  const count = state.gs.results.length;
  if (!count) return;
  state.gs.index = clamp(index, 0, count - 1);
  updateGlobalSearchActive();
  if (scroll) {
    const active = els.globalSearchResults.querySelector(".gs-result.is-active");
    if (active) active.scrollIntoView({ block: "nearest" });
  }
}

function updateGlobalSearchActive() {
  if (!els.globalSearchResults) return;
  els.globalSearchResults.querySelectorAll(".gs-result").forEach((row) => {
    const active = Number(row.dataset.gsIndex) === state.gs.index;
    row.classList.toggle("is-active", active);
    row.setAttribute("aria-selected", String(active));
  });
}

async function chooseGlobalSearchDate(iso) {
  if (!isValidISO(iso) || !inRange(iso)) {
    showToast("这一天不在当前的日历范围内", "info", 2200);
    return;
  }
  resetGlobalSearchAfterJump();
  els.globalSearchInput.blur();
  await selectDateByUser(iso, { focus: false });
}

/* ==========================================================================
   日历
   ========================================================================== */
function loadYear(year) {
  if (state.calendarCache.has(year)) return Promise.resolve(state.calendarCache.get(year));
  if (state.yearPromises.has(year)) return state.yearPromises.get(year);
  const promise = api
    .get(`/api/calendar/${year}`)
    .then((res) => {
      state.calendarCache.set(year, res.days || {});
      state.yearPromises.delete(year);
      return state.calendarCache.get(year);
    })
    .catch((err) => {
      state.yearPromises.delete(year);
      throw err;
    });
  state.yearPromises.set(year, promise);
  return promise;
}

function dayInfo(iso) {
  const year = Number(iso.slice(0, 4));
  return state.calendarCache.get(year)?.[iso] || null;
}

function dayLabel(iso) {
  const info = dayInfo(iso);
  return info ? info.festival || info.lunar || "" : "";
}

function renderCalendarHeader() {
  const iso = state.selectedDate;
  const [y, m, d] = iso.split("-").map(Number);
  const isWeek = state.view === "week";
  els.viewToggle.dataset.active = state.view;
  $$("button[data-view]", els.viewToggle).forEach((btn) => {
    const active = btn.dataset.view === state.view;
    btn.classList.toggle("is-active", active);
    btn.setAttribute("aria-pressed", String(active));
  });

  let title = `${y}年${m}月`;
  let subtitle = "";
  if (!isWeek) {
    const prefix = `${y}-${pad2(m)}-`;
    const diaryCount = Object.keys(state.diaries).filter((k) => k.startsWith(prefix)).length;
    const eventCount = state.events.filter((e) => String(e.date || "").startsWith(prefix)).length;
    const parts = [];
    if (diaryCount) parts.push(`${diaryCount} 篇日记`);
    if (eventCount) parts.push(`${eventCount} 项日程`);
    subtitle = parts.length ? `本月 ${parts.join(" · ")}` : "这个月还是一页留白";
  } else {
    const days = weekDays(iso);
    const first = days[0].split("-").map(Number);
    const last = days[6].split("-").map(Number);
    if (first[0] !== last[0]) {
      title = `${first[0]}年${first[1]}月${first[2]}日 — ${last[0]}年${last[1]}月${last[2]}日`;
    } else if (first[1] !== last[1]) {
      title = `${first[0]}年${first[1]}月${first[2]}日 — ${last[1]}月${last[2]}日`;
    } else {
      title = `${first[0]}年${first[1]}月${first[2]}日 — ${last[2]}日`;
    }
    const diaryCount = days.filter((x) => state.diaries[x]).length;
    const eventCount = state.events.filter((e) => days.includes(e.date)).length;
    const parts = [];
    if (diaryCount) parts.push(`${diaryCount} 篇日记`);
    if (eventCount) parts.push(`${eventCount} 项日程`);
    subtitle = parts.length ? `本周 ${parts.join(" · ")}` : "这一周还是一页留白";
  }
  els.calTitle.textContent = title;
  els.calSubtitle.textContent = subtitle;

  const step = isWeek ? 7 : null;
  const prevTarget = isWeek ? addDaysISO(iso, -7) : addMonthsISO(iso, -1);
  const nextTarget = isWeek ? addDaysISO(iso, 7) : addMonthsISO(iso, 1);
  els.prevBtn.disabled = prevTarget < minDate();
  els.nextBtn.disabled = nextTarget > maxDate();
  els.prevBtn.title = isWeek ? "上一周" : "上个月";
  els.nextBtn.title = isWeek ? "下一周" : "下个月";
  els.prevBtn.setAttribute("aria-label", isWeek ? "上一周" : "上个月");
  els.nextBtn.setAttribute("aria-label", isWeek ? "下一周" : "下个月");
  els.todayBtn.title = "回到今天";
  void step;
}

function calendarWeekdaysHtml() {
  return WEEKDAYS_SHORT.map((w, i) => `<span class="${i >= 5 ? "is-weekend" : ""}">${w}</span>`).join("");
}

function dayAriaLabel(iso, diary, events) {
  const fest = dayInfo(iso);
  const pieces = [`${formatYMD(iso)} ${weekdayCN(iso)}`];
  if (fest?.festival) pieces.push(`节日 ${fest.festival}`);
  if (iso === state.today) pieces.push("今天");
  pieces.push(diary ? `已写日记${diary.wordCount ? ` ${diary.wordCount} 字` : ""}` : "暂无日记");
  if (events.length) pieces.push(`${events.length} 项日程`);
  return pieces.join("，");
}

function monthCellHtml(iso, selectedYear, selectedMonth) {
  const info = dayInfo(iso);
  const [y, m, d] = iso.split("-").map(Number);
  const diary = state.diaries[iso];
  const events = sortedEventsFor(iso);
  const isToday = iso === state.today;
  const isSelected = iso === state.selectedDate;
  const outside = y !== selectedYear || m - 1 !== selectedMonth;
  const label = info ? info.festival || info.lunar || "" : "";
  const classes = [
    "day-cell",
    diary ? "has-diary" : "no-diary",
    isToday ? "is-today" : "",
    isSelected ? "is-selected" : "",
    outside ? "is-outside" : "",
    info?.festival ? "has-festival" : "",
  ]
    .filter(Boolean)
    .join(" ");
  let dots = "";
  if (events.length) {
    dots = events
      .slice(0, 3)
      .map((e) => `<span class="day-dot ${e.done ? "is-done" : ""}"></span>`)
      .join("");
    if (events.length > 3) dots += `<span class="day-dot is-more">+${events.length - 3}</span>`;
  }
  const tooltipParts = [`${formatYMD(iso)} ${weekdayCN(iso)}`];
  if (info?.festival) tooltipParts.push(info.festival);
  if (events.length) tooltipParts.push(`日程：${events.map((e) => `${e.time ? `${e.time} ` : ""}${e.title}`).join("、")}`);
  if (diary) tooltipParts.push(`日记 ${diary.wordCount || 0} 字`);
  return `<button type="button" class="${classes}" data-date="${iso}" aria-pressed="${isSelected}" ${isToday ? 'aria-current="date"' : ""} aria-label="${escapeHtml(dayAriaLabel(iso, diary, events))}" title="${escapeHtml(tooltipParts.join(" · "))}"><span class="day-num">${d}</span><span class="day-label">${escapeHtml(label)}</span><span class="day-dots" aria-hidden="true">${dots}</span></button>`;
}

function weekCellHtml(iso) {
  const info = dayInfo(iso);
  const [, , d] = iso.split("-").map(Number);
  const diary = state.diaries[iso];
  const events = sortedEventsFor(iso);
  const isToday = iso === state.today;
  const isSelected = iso === state.selectedDate;
  const label = info ? info.festival || info.lunar || "" : "";
  const classes = [
    "week-cell",
    diary ? "has-diary" : "no-diary",
    isToday ? "is-today" : "",
    isSelected ? "is-selected" : "",
    info?.festival ? "has-festival" : "",
  ]
    .filter(Boolean)
    .join(" ");
  let eventsHtml = "";
  if (events.length) {
    eventsHtml = events
      .slice(0, 3)
      .map(
        (ev) =>
          `<button type="button" class="week-event ${ev.done ? "is-done" : ""}" data-event-id="${escapeHtml(ev.id)}" title="${escapeHtml(`${ev.time ? `${ev.time} ` : ""}${ev.title}${ev.done ? "（已完成）" : ""}`)}"><i class="ev-dot"></i><span>${escapeHtml(`${ev.time ? `${ev.time} ` : ""}${ev.title}`)}</span></button>`,
      )
      .join("");
    if (events.length > 3) eventsHtml += `<div class="week-more">还有 ${events.length - 3} 项日程</div>`;
  } else {
    eventsHtml = `<div class="week-free">${diary ? "已落笔" : "留白"}</div>`;
  }
  return `<div class="${classes}" data-date="${iso}" role="button" tabindex="0" aria-pressed="${isSelected}" aria-label="${escapeHtml(dayAriaLabel(iso, diary, events))}"><div class="week-cell-top"><span class="day-num">${d}</span>${isToday ? '<span class="week-today-tag">今天</span>' : ""}</div><div class="week-label">${escapeHtml(label)}</div><div class="week-events">${eventsHtml}</div></div>`;
}

function paintCalendar() {
  const iso = state.selectedDate;
  const [y, m] = iso.split("-").map(Number);
  const head = `<div class="cal-weekdays">${calendarWeekdaysHtml()}</div>`;
  if (state.view === "week") {
    const cells = weekDays(iso).map(weekCellHtml).join("");
    els.calBody.innerHTML = `${head}<div class="week-grid" role="group" aria-label="周视图">${cells}</div>`;
  } else {
    const cells = monthGrid(y, m - 1)
      .map((d) => monthCellHtml(d, y, m - 1))
      .join("");
    els.calBody.innerHTML = `${head}<div class="cal-grid month" role="grid" aria-label="${y}年${m}月">${cells}</div>`;
  }
}

async function renderCalendar() {
  const seq = ++state.calRenderSeq;
  renderCalendarHeader();
  const iso = state.selectedDate;
  const [y, m] = iso.split("-").map(Number);
  const dates = state.view === "week" ? weekDays(iso) : monthGrid(y, m - 1);
  const years = [...new Set(dates.map((d) => Number(d.slice(0, 4))))];
  const allReady = years.every((yr) => state.calendarCache.has(yr));
  if (!allReady) {
    els.calBody.innerHTML = `${`<div class="cal-weekdays">${calendarWeekdaysHtml()}</div>`}<div class="cal-skeleton" aria-label="正在翻开日历">${"<span></span>".repeat(42)}</div>`;
  }
  try {
    await Promise.all(years.map(loadYear));
  } catch (err) {
    if (seq !== state.calRenderSeq) return;
    els.calBody.innerHTML = `<div class="search-empty"><b>日历暂时翻不开</b>${escapeHtml(err.message || "请稍后重试")}<div style="margin-top:10px"><button type="button" class="mini-btn" data-cal-retry>重新加载</button></div></div>`;
    return;
  }
  if (seq !== state.calRenderSeq) return;
  paintCalendar();
}

async function navigateCalendar(dir) {
  const iso = state.selectedDate;
  const target = state.view === "week" ? addDaysISO(iso, dir * 7) : addMonthsISO(iso, dir);
  if (target < minDate() || target > maxDate()) {
    showToast(`日历最远可以翻到 ${state.library.maxYear} 年`, "info", 1800);
    return;
  }
  await selectDateByUser(target, { focus: false });
}

async function selectDateByUser(iso, opts = {}) {
  if (!inRange(iso)) {
    showToast("这个日期超出了当前日历的范围", "info");
    return false;
  }
  if (iso === state.selectedDate) {
    if (iso === state.today && !state.isEditing) {
      state.isEditing = true;
      renderDiary({ focus: true });
    } else if ((opts.focus || opts.fromCalendar) && state.isEditing) {
      els.diaryBody.focus({ preventScroll: true });
      placeCaretAtEnd(els.diaryBody);
    }
    return true;
  }
  const ok = await flushDiarySave();
  if (!ok) {
    showToast("这篇日记还没有保存成功，先不要切换日期，稍后再试一次", "error");
    return false;
  }
  state.selectedDate = iso;
  state.isEditing = iso === state.today;
  state.diaryDirty = false;
  state.savedRange = null;
  state.quoteEditing = false;
  state.moodDrag = null;
  renderCalendar();
  renderDiary({ focus: iso === state.today && opts.focus !== false });
  renderNotes({ preserveScroll: false });
  return true;
}

/* ==========================================================================
   日记：渲染、编辑、保存
   ========================================================================== */
const ALLOWED_PLAIN_TAGS = new Set([
  "div", "p", "br", "span", "b", "strong", "i", "em", "u", "s", "strike",
  "ul", "ol", "li", "blockquote", "pre", "code", "mark", "sub", "sup",
]);
const SAFE_ATTACHMENT_URL = /^\/attachments\/[A-Za-z0-9_.-]+$/;
const SAFE_STORED = /^[A-Za-z0-9_.-]+$/;

function buildImageEmbedHtml({ url, name }) {
  return `<span class="embed diary-image" contenteditable="false"><img src="${escapeHtml(url)}" alt="${escapeHtml(name || "图片")}" loading="lazy" draggable="false"></span>`;
}

function buildAudioEmbedHtml({ url, name }) {
  return `<span class="embed diary-audio" contenteditable="false" data-name="${escapeHtml(name || "语音")}"><span class="audio-badge">${icon("wave", 17)}</span><span class="audio-main"><span class="audio-name">${escapeHtml(name || "语音")}</span><audio controls preload="metadata" src="${escapeHtml(url)}"></audio></span></span>`;
}

function buildFileEmbedHtml({ stored, name, size }) {
  const safeName = name || "文件";
  return `<span class="embed diary-file" contenteditable="false" data-stored="${escapeHtml(stored)}" data-name="${escapeHtml(safeName)}" data-size="${Number(size) || 0}"><span class="file-badge">${escapeHtml(getFileExt(safeName))}</span><span class="file-main"><span class="file-name">${escapeHtml(safeName)}</span><span class="file-meta">${escapeHtml(formatBytes(size))}</span></span><button type="button" class="file-open" contenteditable="false">打开</button></span>`;
}

function buildStickyEmbedHtml(note) {
  const color = NOTE_COLORS.includes(note.color) ? note.color : "amber";
  const title = note.title ? `<span class="sticky-title">${escapeHtml(note.title)}</span>` : "";
  return `<span class="embed sticky-embed note-color-${color}" contenteditable="false">${title}<span class="sticky-content">${escapeHtml(note.content || "")}</span></span>`;
}

// 只保留有限的文本格式与朝夕自己生成的嵌入结构，去掉所有脚本、事件属性与外部资源。
function normalizeDiaryTree(root) {
  const children = Array.from(root.childNodes);
  for (const node of children) {
    if (node.nodeType === Node.TEXT_NODE) continue;
    if (node.nodeType !== Node.ELEMENT_NODE) {
      node.remove();
      continue;
    }
    const replaceWithHtml = (html) => {
      const tpl = document.createElement("template");
      tpl.innerHTML = html;
      const first = tpl.content.firstElementChild;
      if (first) node.replaceWith(first);
      else node.remove();
    };
    if (node.classList.contains("sticky-embed")) {
      const titleEl = node.querySelector(".sticky-title");
      const contentEl = node.querySelector(".sticky-content");
      const color = NOTE_COLORS.find((c) => node.classList.contains(`note-color-${c}`)) || "amber";
      const title = titleEl ? titleEl.textContent || "" : "";
      const content = contentEl ? contentEl.textContent || "" : node.textContent || "";
      if (!title.trim() && !content.trim()) {
        node.remove();
        continue;
      }
      replaceWithHtml(buildStickyEmbedHtml({ title, content, color }));
      continue;
    }
    if (node.classList.contains("diary-image")) {
      const img = node.querySelector("img");
      const src = img ? img.getAttribute("src") || "" : "";
      if (!img || !SAFE_ATTACHMENT_URL.test(src)) {
        node.remove();
        continue;
      }
      replaceWithHtml(buildImageEmbedHtml({ url: src, name: img.getAttribute("alt") || "图片" }));
      continue;
    }
    if (node.classList.contains("diary-audio")) {
      const audio = node.querySelector("audio");
      const src = audio ? audio.getAttribute("src") || "" : "";
      if (!src || !SAFE_ATTACHMENT_URL.test(src)) {
        node.remove();
        continue;
      }
      replaceWithHtml(buildAudioEmbedHtml({ url: src, name: node.getAttribute("data-name") || "语音" }));
      continue;
    }
    if (node.classList.contains("diary-file")) {
      const stored = node.getAttribute("data-stored") || "";
      if (!stored || !SAFE_STORED.test(stored)) {
        node.remove();
        continue;
      }
      replaceWithHtml(
        buildFileEmbedHtml({
          stored,
          name: node.getAttribute("data-name") || "文件",
          size: Number(node.getAttribute("data-size")) || 0,
        }),
      );
      continue;
    }
    const tag = node.tagName.toLowerCase();
    if (
      ["script", "style", "iframe", "object", "embed", "link", "meta", "svg", "math", "form", "input", "button", "textarea", "select", "video", "audio", "img", "canvas", "template", "noscript"].includes(tag)
    ) {
      node.remove();
      continue;
    }
    if (!ALLOWED_PLAIN_TAGS.has(tag)) {
      normalizeDiaryTree(node);
      const frag = document.createDocumentFragment();
      while (node.firstChild) frag.appendChild(node.firstChild);
      node.replaceWith(frag);
      continue;
    }
    for (const attr of Array.from(node.attributes)) node.removeAttribute(attr.name);
    normalizeDiaryTree(node);
  }
}

function sanitizeDiaryHtml(html) {
  const tpl = document.createElement("template");
  tpl.innerHTML = html || "";
  normalizeDiaryTree(tpl.content);
  return tpl.innerHTML;
}

function extractDiaryText(root) {
  let out = "";
  const blockTags = new Set(["div", "p", "li", "blockquote", "pre", "h1", "h2", "h3", "h4", "h5", "h6"]);
  const walk = (node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      out += node.nodeValue || "";
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    if (node.classList && node.classList.contains("embed")) return;
    const tag = node.tagName.toLowerCase();
    if (tag === "br") {
      out += "\n";
      return;
    }
    const isBlock = blockTags.has(tag);
    if (isBlock && out && !out.endsWith("\n")) out += "\n";
    for (const child of node.childNodes) walk(child);
    if (isBlock && out && !out.endsWith("\n")) out += "\n";
  };
  walk(root);
  return out.replace(/\n{3,}/g, "\n\n").trim();
}

function decorateDiaryBody(body = els.diaryBody) {
  $$(".embed", body).forEach((embed) => {
    const exists = Array.from(embed.children).some((ch) => ch.classList && ch.classList.contains("embed-remove"));
    if (exists) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "embed-remove";
    btn.contentEditable = "false";
    btn.title = "移除这个附件";
    btn.setAttribute("aria-label", "移除这个附件");
    btn.innerHTML = icon("close", 13, 2.2);
    embed.appendChild(btn);
  });
}

function collectDiaryPayload() {
  const clone = els.diaryBody.cloneNode(true);
  $$(".embed-remove", clone).forEach((b) => b.remove());
  const contentHtml = sanitizeDiaryHtml(clone.innerHTML);
  const contentText = extractDiaryText(clone);
  return {
    contentHtml,
    contentText,
    weather: state.weather,
    mood: Math.round(state.mood),
  };
}

function diaryHasContent() {
  return extractDiaryText(els.diaryBody).length > 0 || Boolean(els.diaryBody.querySelector(".embed"));
}

function updateDiaryCountDisplay() {
  const diary = state.diaries[state.selectedDate];
  const count = state.isEditing ? wordCount(extractDiaryText(els.diaryBody)) : diary?.wordCount || 0;
  els.diaryWordCount.textContent = `${count} 字`;
  if (state.isEditing) {
    els.diaryLastEdited.textContent = diary?.updatedAt
      ? formatEditedLabel(diary.updatedAt, state.selectedDate, state.today)
      : "尚未落笔";
  }
}

function updatePlaceholderVisibility() {
  if (!state.isEditing) {
    els.diaryPlaceholder.hidden = true;
    return;
  }
  const future = state.selectedDate > state.today;
  els.diaryPlaceholder.hidden = future || diaryHasContent();
}

function renderDiary({ focus = false } = {}) {
  const iso = state.selectedDate;
  const diary = state.diaries[iso];
  const future = iso > state.today;
  const editing = state.isEditing && !future;

  // 顶栏
  els.diaryDateChip.textContent = formatMD(iso);
  els.diaryRelative.textContent = iso === state.today ? "今天" : `${weekdayCN(iso)} · ${relativeDayLabel(iso, state.today)}`;
  els.diaryDateChip.title = `${formatYMD(iso)} ${weekdayCN(iso)}`;

  // 天气与心情
  state.weather = diary?.weather && WEATHERS.some((w) => w.key === diary.weather) ? diary.weather : "sunny";
  state.mood = diary && Number.isFinite(Number(diary.mood)) ? clamp(Math.round(Number(diary.mood)), 0, 100) : 50;
  state.weatherMenuOpen = false;
  els.weatherMenu.hidden = true;
  els.weatherBtn.setAttribute("aria-expanded", "false");
  renderWeather();
  renderMood();

  // 最后编辑时间与字数
  els.diaryLastEdited.textContent = diary?.updatedAt ? formatEditedLabel(diary.updatedAt, iso, state.today) : "尚未落笔";
  els.diaryWordCount.textContent = `${diary?.wordCount || 0} 字`;
  els.saveState.textContent = "";
  setSaveState("", "");

  // 正文
  const safeHtml = diary ? sanitizeDiaryHtml(diary.contentHtml) : "";
  els.diaryBody.innerHTML = safeHtml;
  els.diaryBody.contentEditable = editing ? "true" : "false";
  els.diaryBody.setAttribute("spellcheck", "false");
  els.diaryBody.classList.toggle("is-editing", editing);
  decorateDiaryBody();

  // 空状态
  let stateMode = "none";
  if (!diary && !editing) {
    if (future) {
      stateMode = "future";
      els.diaryState.className = "diary-state is-future";
      els.diaryState.innerHTML = `<span class="diary-state-icon">${icon("clock", 19)}</span><div class="diary-state-title">还未发生之事，请勿匆匆下笔</div><div class="diary-state-sub">未来的纸页还空着，等那一天真正到来，再慢慢写。</div>`;
    } else {
      stateMode = "empty";
      els.diaryState.className = "diary-state is-empty";
      els.diaryState.innerHTML = `<span class="diary-state-icon">${icon("feather", 18)}</span><div class="diary-state-title">当日只有流星划过，尚未落笔</div><div class="diary-state-sub">${escapeHtml(getEmptySubMessage(iso))}</div>`;
    }
  }
  els.diaryState.hidden = stateMode === "none";
  if (editing) {
    els.diaryPlaceholder.hidden = future || diaryHasContent();
    els.diaryPlaceholder.textContent = iso === state.today ? "在这里写下此刻的心事…" : "提笔补记这一页的时光…";
  } else {
    els.diaryPlaceholder.hidden = true;
  }

  // 编辑按钮：可编辑时是绿色；未来日期为灰色不可用
  els.editDiaryBtn.disabled = future;
  els.editDiaryBtn.classList.toggle("is-editing", editing);
  els.editDiaryBtn.innerHTML = editing
    ? `${icon("check", 14, 2.4)}<span>完成</span>`
    : `${icon("edit", 14)}<span>编辑</span>`;
  els.editDiaryBtn.title = future ? "未来的日子，等它来到再落笔" : editing ? "完成并保存这篇日记" : "进入编辑";
  els.editDiaryBtn.setAttribute("aria-label", els.editDiaryBtn.title);
  els.insertTools.hidden = !editing;

  // 句签
  state.quoteEditing = false;
  els.quoteEditor.hidden = true;
  els.quoteArea.hidden = false;
  renderQuote();

  if (focus && editing) {
    requestAnimationFrame(() => {
      els.diaryBody.focus({ preventScroll: true });
      placeCaretAtEnd(els.diaryBody);
    });
  }
}

function placeCaretAtEnd(el) {
  try {
    const range = document.createRange();
    range.selectNodeContents(el);
    range.collapse(false);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    state.savedRange = range.cloneRange();
  } catch {
    /* 忽略无法放置光标的情况 */
  }
}

function renderWeather() {
  const editable = state.isEditing && isEditableDate(state.selectedDate, state.today);
  const current = WEATHERS.find((w) => w.key === state.weather) || WEATHERS[0];
  els.weatherBtn.innerHTML = `<span class="weather-ico">${weatherIcon(current.key, 18)}</span><span>${escapeHtml(current.label)}</span><span class="weather-caret">${icon("chevronDown", 11)}</span>`;
  els.weatherBtn.disabled = !editable;
  els.weatherBtn.title = editable ? "记录今天的天气" : "进入编辑后可以记录天气";
  els.weatherMenu.innerHTML = WEATHERS.map(
    (w) =>
      `<button type="button" class="weather-option ${w.key === state.weather ? "is-active" : ""}" role="option" aria-selected="${w.key === state.weather}" data-weather="${w.key}" ${editable ? "" : "disabled"}><span class="weather-ico">${weatherIcon(w.key, 22)}</span><span>${escapeHtml(w.label)}</span></button>`,
  ).join("");
  if (!editable) {
    state.weatherMenuOpen = false;
    els.weatherMenu.hidden = true;
    els.weatherBtn.setAttribute("aria-expanded", "false");
  }
}

function moodText(value) {
  if (value <= 12) return "难过";
  if (value <= 28) return "低落";
  if (value <= 43) return "微涩";
  if (value <= 56) return "一般";
  if (value <= 71) return "平静";
  if (value <= 87) return "愉快";
  return "开心";
}

function renderMood() {
  const editable = state.isEditing && isEditableDate(state.selectedDate, state.today);
  const value = clamp(Math.round(state.mood), 0, 100);
  const caption = moodText(value);
  els.moodBar.style.setProperty("--mood-pos", `${value}%`);
  els.moodBar.setAttribute("aria-valuenow", String(value));
  els.moodBar.setAttribute("aria-valuetext", caption);
  els.moodBar.setAttribute("aria-disabled", String(!editable));
  els.moodBar.tabIndex = editable ? 0 : -1;
  els.moodBar.closest(".mood-wrap")?.classList.toggle("is-disabled", !editable);
  els.moodCaption.textContent = caption;
}

function setWeatherMenu(open) {
  const editable = state.isEditing && isEditableDate(state.selectedDate, state.today);
  const show = Boolean(open && editable);
  state.weatherMenuOpen = show;
  els.weatherMenu.hidden = !show;
  els.weatherBtn.setAttribute("aria-expanded", String(show));
}

function markDiaryDirty() {
  if (!state.isEditing) return;
  state.diaryDirty = true;
  setSaveState("正在书写…", "");
  updateDiaryCountDisplay();
  scheduleDiarySave(850);
}

function scheduleDiarySave(delay = 850) {
  clearTimeout(state.saveTimer);
  state.saveTimer = setTimeout(() => {
    flushDiarySave();
  }, delay);
}

async function flushDiarySave() {
  clearTimeout(state.saveTimer);
  state.saveTimer = null;
  if (state.savePromise) {
    const ok = await state.savePromise;
    if (state.diaryDirty) return flushDiarySave();
    return ok;
  }
  if (!state.diaryDirty) return true;
  const date = state.selectedDate;
  const payload = collectDiaryPayload();
  state.diaryDirty = false;
  setSaveState("正在保存…", "");
  const promise = (async () => {
    try {
      const res = await api.put(`/api/diaries/${date}`, payload);
      if (res.diary) state.diaries[date] = res.diary;
      else delete state.diaries[date];
      if (date === state.selectedDate) {
        const diary = state.diaries[date];
        els.diaryLastEdited.textContent = diary?.updatedAt
          ? formatEditedLabel(diary.updatedAt, date, state.today)
          : "尚未落笔";
        if (!state.isEditing) {
          els.diaryWordCount.textContent = `${diary?.wordCount || 0} 字`;
        } else {
          updateDiaryCountDisplay();
        }
        if (!state.diaryDirty) {
          if (diary?.updatedAt) setSaveState(`已保存 ${formatMinute(diary.updatedAt)}`, "saved");
          else setSaveState(state.isEditing ? "等待落笔…" : "", "");
        }
      }
      renderCalendar();
      renderNotes();
      return true;
    } catch (err) {
      state.diaryDirty = true;
      if (date === state.selectedDate) setSaveState("保存失败，点此重试", "error");
      showToast(err.message || "日记保存失败，请稍后重试", "error", 3600);
      return false;
    }
  })();
  state.savePromise = promise;
  try {
    return await promise;
  } finally {
    if (state.savePromise === promise) state.savePromise = null;
  }
}

async function finishEditing() {
  if (!state.isEditing) return;
  const ok = await flushDiarySave();
  if (!ok) return;
  closeWeatherMenuState();
  state.isEditing = false;
  state.savedRange = null;
  renderDiary({ focus: false });
  const diary = state.diaries[state.selectedDate];
  if (diary?.updatedAt) setSaveState(`已保存 ${formatMinute(diary.updatedAt)}`, "saved");
}

function closeWeatherMenuState() {
  state.weatherMenuOpen = false;
  els.weatherMenu.hidden = true;
  els.weatherBtn.setAttribute("aria-expanded", "false");
}

/* ------------------------------ 句签 ------------------------------ */
function renderQuote() {
  const iso = state.selectedDate;
  const custom = state.quotes[iso]?.text;
  const builtin = getBuiltinQuote(iso);
  const q = custom ? { text: custom, source: "自题" } : builtin;
  els.quoteText.textContent = q.text;
  els.quoteText.title = q.text;
  els.quoteSource.textContent = custom ? "—— 自题" : `—— ${q.source}`;
  const future = iso > state.today;
  els.editQuoteBtn.disabled = future;
  els.editQuoteBtn.title = future ? "未来的页签，等那一天再题写" : "题一句只属于这一天的话";
  els.quoteEditor.hidden = true;
  els.quoteArea.hidden = false;
  state.quoteEditing = false;
  if (future) els.quoteArea.classList.add("is-readonly");
  else els.quoteArea.classList.remove("is-readonly");
}

function openQuoteEditor() {
  const iso = state.selectedDate;
  if (iso > state.today) {
    showToast("未来的页签，留到那一天再写吧", "info", 2000);
    return;
  }
  const custom = state.quotes[iso]?.text || "";
  state.quoteEditing = true;
  els.quoteArea.hidden = true;
  els.quoteEditor.hidden = false;
  els.quoteInput.value = custom;
  els.quoteInput.placeholder = custom ? "改写这一句…" : "写一句只属于这一天的话…留空保存可恢复每日推荐";
  requestAnimationFrame(() => {
    els.quoteInput.focus();
    els.quoteInput.select();
  });
}

function closeQuoteEditor() {
  state.quoteEditing = false;
  els.quoteEditor.hidden = true;
  els.quoteArea.hidden = false;
}

async function saveQuote() {
  if (state.quoteSaving) return;
  const iso = state.selectedDate;
  if (iso > state.today) {
    showToast("未来的页签，留到那一天再写吧", "info", 2000);
    closeQuoteEditor();
    return;
  }
  const text = els.quoteInput.value.trim();
  state.quoteSaving = true;
  setBusy(els.quoteSaveBtn, true, "保存");
  try {
    const res = await api.put(`/api/quotes/${iso}`, { text });
    if (res.quote) state.quotes[iso] = res.quote;
    else delete state.quotes[iso];
    if (iso === state.selectedDate) renderQuote();
    showToast(text ? "已题写这一页的句签" : "已恢复每日推荐句签", "success", 2000);
  } catch (err) {
    showToast(err.message || "句签保存失败", "error");
  } finally {
    state.quoteSaving = false;
    setBusy(els.quoteSaveBtn, false);
  }
}

/* ------------------------------ 在日记中插入内容 ------------------------------ */
function getRangeFromPoint(x, y) {
  try {
    if (typeof document.caretRangeFromPoint === "function") {
      return document.caretRangeFromPoint(x, y);
    }
    if (typeof document.caretPositionFromPoint === "function") {
      const pos = document.caretPositionFromPoint(x, y);
      if (pos) {
        const range = document.createRange();
        range.setStart(pos.offsetNode, pos.offset);
        range.collapse(true);
        return range;
      }
    }
  } catch {
    /* ignore */
  }
  return null;
}

function rangeInsideBody(range, body) {
  if (!range) return false;
  try {
    return body.contains(range.startContainer) && body.contains(range.endContainer);
  } catch {
    return false;
  }
}

// 在光标处（或鼠标松手处）插入一段已净化的嵌入 HTML。编辑状态下会接续放置光标，方便继续书写。
function insertHtmlIntoDiary(html, opts = {}) {
  const body = els.diaryBody;
  const editing = state.isEditing && isEditableDate(state.selectedDate, state.today);
  if (editing) body.focus({ preventScroll: true });
  let range = null;
  if (Number.isFinite(opts.x) && Number.isFinite(opts.y)) {
    const r = getRangeFromPoint(opts.x, opts.y);
    if (rangeInsideBody(r, body)) range = r;
  }
  if (!range && opts.useSavedRange && state.savedRange) {
    try {
      if (rangeInsideBody(state.savedRange, body)) range = state.savedRange.cloneRange();
    } catch {
      range = null;
    }
  }
  if (!range) {
    range = document.createRange();
    range.selectNodeContents(body);
    range.collapse(false);
  }
  // 若光标落在嵌入元素内部，就挪到它后面
  const startEl = range.startContainer.nodeType === Node.ELEMENT_NODE ? range.startContainer : range.startContainer.parentElement;
  const hostEmbed = startEl?.closest?.(".embed");
  if (hostEmbed && body.contains(hostEmbed)) {
    range = document.createRange();
    range.setStartAfter(hostEmbed);
    range.collapse(true);
  }
  if (range.collapsed === false) range.deleteContents();
  const tpl = document.createElement("template");
  tpl.innerHTML = html;
  const frag = tpl.content;
  const last = frag.lastElementChild || frag.lastChild;
  range.insertNode(frag);
  decorateDiaryBody(body);
  if (editing && last) {
    try {
      let next = last.nextSibling;
      if (!next) {
        const br = document.createElement("br");
        last.parentNode.insertBefore(br, last.nextSibling);
        next = br;
      }
      const caret = document.createRange();
      if (next.nodeType === Node.TEXT_NODE && next.nodeValue && next.nodeValue.length > 0) caret.setStart(next, 0);
      else if (next.nodeType === Node.TEXT_NODE) caret.setStartAfter(next);
      else caret.setStartBefore(next);
      caret.collapse(true);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(caret);
      state.savedRange = caret.cloneRange();
    } catch {
      placeCaretAtEnd(body);
    }
  }
}

function insertInputsInit() {
  const config = {
    image: "image/jpeg,image/png,image/webp,image/gif,image/bmp",
    audio: ".mp3,.wav,.m4a,.aac,.ogg,.oga,.opus,.flac,.weba,.webm,audio/*",
    file: "*/*",
  };
  const labels = { image: "图片", audio: "语音", file: "文件" };
  Object.entries(config).forEach(([kind, accept]) => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = accept;
    input.hidden = true;
    input.id = `insert-${kind}-input`;
    document.body.appendChild(input);
    input.addEventListener("change", async () => {
      const file = input.files && input.files[0];
      input.value = "";
      if (!file) return;
      await handleInsertAttachment(file, kind, labels[kind]);
    });
  });
}

async function handleInsertAttachment(file, kind, label) {
  if (state.uploadingAttachment) return;
  if (!state.isEditing || state.selectedDate > state.today) {
    showToast("请先点击右上角的「编辑」，再插入文件", "info");
    return;
  }
  if (file.size > 50 * 1024 * 1024) {
    showToast("单个附件不能超过 50MB，请压缩后再试", "error");
    return;
  }
  if (file.size === 0) {
    showToast("这个文件是空的，换一个试试", "error");
    return;
  }
  const dateAtRequest = state.selectedDate;
  state.uploadingAttachment = true;
  els.insertTools.classList.add("is-uploading");
  try {
    const res = await api.upload("/api/attachments", file);
    const att = res.attachment;
    if (state.selectedDate !== dateAtRequest || !state.isEditing) {
      showToast("文件已上传，但页面已切换，未插入当前日记", "info", 3200);
      return;
    }
    const url = att.url || `/attachments/${att.storedName}`;
    let html;
    if (att.kind === "image") html = buildImageEmbedHtml({ url, name: att.name || file.name });
    else if (att.kind === "audio") html = buildAudioEmbedHtml({ url, name: att.name || file.name });
    else html = buildFileEmbedHtml({ stored: att.storedName, name: att.name || file.name, size: att.size || file.size });
    insertHtmlIntoDiary(html, { useSavedRange: true });
    els.diaryPlaceholder.hidden = true;
    markDiaryDirty();
    showToast(`${label}已插入日记`, "success", 1800);
  } catch (err) {
    showToast(err.message || `${label}上传失败`, "error", 3600);
  } finally {
    state.uploadingAttachment = false;
    els.insertTools.classList.remove("is-uploading");
  }
}

async function openAttachmentWithSystem(stored) {
  if (!stored || !SAFE_STORED.test(stored)) return;
  try {
    await api.post(`/api/attachments/${encodeURIComponent(stored)}/open`, {});
  } catch (err) {
    showToast(err.message || "无法打开这个文件", "error");
  }
}

function openLightbox(url, name) {
  if (!url) return;
  els.lightboxImg.src = url;
  els.lightboxImg.alt = name || "日记图片";
  els.lightboxCaption.textContent = name || "";
  els.lightbox.hidden = false;
  els.lightboxClose.focus({ preventScroll: true });
}

function closeLightbox() {
  els.lightbox.hidden = true;
  els.lightboxImg.removeAttribute("src");
  els.lightboxImg.alt = "";
  if (state.isEditing && state.selectedDate <= state.today) {
    els.diaryBody.focus({ preventScroll: true });
  }
}

/* ==========================================================================
   右侧便签与今日待办
   ========================================================================== */
function renderNotesHeader() {
  const iso = state.selectedDate;
  const [y, m, d] = iso.split("-").map(Number);
  const todayYear = Number(state.today.slice(0, 4));
  els.notesDateHeading.textContent = y !== todayYear ? `${y}年${m}月${d}日` : `${m}月${d}日`;
  els.notesDateHeading.title = `${formatYMD(iso)} ${weekdayCN(iso)}`;
  const isToday = iso === state.today;
  els.notesClock.classList.toggle("is-empty", !isToday);
  if (isToday) {
    els.notesClock.textContent = formatClock(new Date());
    els.notesClock.title = "当前时间";
    els.notesRelative.textContent = "今天 · 此刻";
  } else {
    els.notesClock.textContent = "";
    els.notesRelative.textContent = `${weekdayCN(iso)} · ${relativeDayLabel(iso, state.today)}`;
  }
}

function noteCardHtml(note) {
  const color = NOTE_COLORS.includes(note.color) ? note.color : "amber";
  const title = note.title ? `<div class="note-title">${escapeHtml(note.title)}</div>` : "";
  return `<article class="note-card note-color-${color}" data-note-id="${escapeHtml(note.id)}" tabindex="0" title="按住拖动到别的板块或日记正文；单击编辑" aria-label="便签：${escapeHtml(note.title || truncate(note.content, 24))}">${title}<p class="note-content">${escapeHtml(note.content || "")}</p><div class="note-actions"><button type="button" class="note-act" data-action="edit-note" title="编辑便签" aria-label="编辑便签">${icon("edit", 13)}</button><button type="button" class="note-act" data-action="delete-note" title="删除便签" aria-label="删除便签">${icon("trash", 13)}</button></div></article>`;
}

function todoItemHtml(ev) {
  const time = ev.time ? `<span class="todo-time">${escapeHtml(ev.time)}</span>` : "";
  const note = ev.note ? `<div class="todo-note">${escapeHtml(ev.note)}</div>` : "";
  return `<div class="todo-item ${ev.done ? "is-done" : ""}" data-event-id="${escapeHtml(ev.id)}"><button type="button" class="todo-check" data-action="toggle-event" aria-pressed="${ev.done ? "true" : "false"}" aria-label="${ev.done ? "标为未完成" : "标为已完成"}" title="${ev.done ? "标为未完成" : "标为已完成"}">${icon("check", 12, 2.6)}</button><div class="todo-main" data-action="edit-event" title="点击编辑这条日程"><div class="todo-title-line">${time}<span class="todo-title">${escapeHtml(ev.title)}</span></div>${note}</div><div class="todo-actions"><button type="button" class="todo-act" data-action="edit-event" aria-label="编辑日程" title="编辑日程">${icon("edit", 13)}</button><button type="button" class="todo-act todo-delete" data-action="delete-event" aria-label="删除日程" title="删除日程">${icon("trash", 13)}</button></div></div>`;
}

function renderNotes(opts = {}) {
  const preserve = opts.preserveScroll !== false;
  const prevScroll = preserve ? els.notesBoards.scrollTop : 0;
  renderNotesHeader();
  const iso = state.selectedDate;
  const ordered = getOrderedSections();
  const dayEvents = sortedEventsFor(iso);
  const dayNotes = state.notes.filter((n) => n.date === iso);
  const chunks = [];
  for (const sec of ordered) {
    const isTodo = sec.id === "todo";
    const secNotes = dayNotes
      .filter((n) => n.sectionId === sec.id)
      .slice()
      .sort((a, b) => String(a.createdAt || "").localeCompare(String(b.createdAt || "")));
    const count = (isTodo ? dayEvents.length : 0) + secNotes.length;
    const iconName = sec.icon || "note";
    let listHtml = "";
    if (isTodo) listHtml += dayEvents.map(todoItemHtml).join("");
    listHtml += secNotes.map(noteCardHtml).join("");
    if (!listHtml) {
      listHtml = `<div class="board-empty">${escapeHtml(sec.hint || "这里还空着，等你来写。")}</div>`;
    }
    const isCustom = sec.custom === true || String(sec.id || "").startsWith("custom_");
    const boardTools = isCustom
      ? `<span class="board-tools">` +
        `<button type="button" class="board-tool" data-action="edit-section" data-section-id="${escapeHtml(sec.id)}" title="重命名 / 更换图标" aria-label="编辑板块「${escapeHtml(sec.name)}」">${icon("edit", 13)}</button>` +
        `<button type="button" class="board-tool board-tool-delete" data-action="delete-section" data-section-id="${escapeHtml(sec.id)}" title="删除板块" aria-label="删除板块「${escapeHtml(sec.name)}」">${icon("trash", 13)}</button>` +
        `</span>`
      : "";
    chunks.push(
      `<section class="note-board" data-section-id="${escapeHtml(sec.id)}" aria-label="${escapeHtml(sec.name)}">` +
        `<div class="board-head">` +
        `<button type="button" class="board-drag-handle" data-board-handle title="按住拖动，调整板块顺序" aria-label="拖动「${escapeHtml(sec.name)}」板块排序">${icon("grip", 16)}</button>` +
        `<span class="board-icon">${icon(iconName, 14)}</span>` +
        `<h3 class="board-title">${escapeHtml(sec.name)}</h3>` +
        `<span class="board-count" title="${count} 项">${count}</span>` +
        boardTools +
        `</div><div class="board-rule"></div><div class="board-list" data-section-id="${escapeHtml(sec.id)}">${listHtml}</div></section>`,
    );
  }
  els.notesBoards.innerHTML = chunks.join("");
  if (preserve) els.notesBoards.scrollTop = prevScroll;
}

function findNote(noteId) {
  return state.notes.find((n) => n.id === noteId) || null;
}

function findEvent(eventId) {
  return state.events.find((e) => e.id === eventId) || null;
}

async function toggleEventDone(eventId) {
  const ev = findEvent(eventId);
  if (!ev) return;
  const nextDone = !ev.done;
  try {
    const res = await api.put(`/api/events/${encodeURIComponent(eventId)}`, { done: nextDone });
    const idx = state.events.findIndex((e) => e.id === eventId);
    if (idx >= 0) state.events[idx] = res.event;
    renderNotes();
    renderCalendar();
    if (nextDone) showToast("已划掉一项日程，做得不错", "success", 1700);
  } catch (err) {
    showToast(err.message || "更新日程失败", "error");
  }
}

function openConfirm({ title, message, confirmText = "确定", cancelText = "取消", danger = false, iconName = "info", onConfirm }) {
  const html = `<div class="confirm-icon ${danger ? "is-danger" : ""}">${icon(iconName, 20)}</div><h3 class="confirm-title">${escapeHtml(title)}</h3><p class="confirm-message">${escapeHtml(message)}</p><div class="confirm-actions"><button type="button" class="btn secondary small" data-modal-close>${escapeHtml(cancelText)}</button><button type="button" class="btn ${danger ? "danger" : "primary"} small" id="confirmOkBtn" data-autofocus>${escapeHtml(confirmText)}</button></div>`;
  openModal({
    name: "confirm",
    className: "modal-confirm",
    html,
    onMount(modal) {
      const okBtn = $("#confirmOkBtn", modal);
      okBtn.addEventListener("click", async () => {
        if (okBtn.disabled) return;
        setBusy(okBtn, true, "处理中…");
        try {
          const result = await onConfirm();
          if (result !== false) closeModal();
        } catch (err) {
          showToast(err.message || "操作失败，请稍后重试", "error");
        } finally {
          if (okBtn.isConnected) setBusy(okBtn, false);
        }
      });
    },
  });
}

function requestDeleteNote(noteId) {
  const note = findNote(noteId);
  if (!note) return;
  openConfirm({
    title: "取下这张便签？",
    message: `「${truncate(note.title || note.content, 26)}」将从 ${formatMD(note.date)} 的便签栏移除。\n已经收进日记里的内容不会受影响。`,
    confirmText: "取下便签",
    cancelText: "再留一会儿",
    danger: true,
    iconName: "trash",
    onConfirm: async () => {
      await api.del(`/api/notes/${encodeURIComponent(noteId)}`);
      state.notes = state.notes.filter((n) => n.id !== noteId);
      renderNotes();
      showToast("便签已取下");
    },
  });
}

function requestDeleteEvent(eventId) {
  const ev = findEvent(eventId);
  if (!ev) return;
  openConfirm({
    title: "删除这条日程？",
    message: `「${ev.title}」将从 ${formatMD(ev.date)} 的日历和「今日待办」中移除。\n这个操作无法撤销。`,
    confirmText: "删除日程",
    cancelText: "保留",
    danger: true,
    iconName: "trash",
    onConfirm: async () => {
      await api.del(`/api/events/${encodeURIComponent(eventId)}`);
      state.events = state.events.filter((e) => e.id !== eventId);
      renderNotes();
      renderCalendar();
      showToast("日程已删除");
    },
  });
}

/* ==========================================================================
   弹窗基础
   ========================================================================== */
function openModal({ name = "modal", className = "", html = "", onMount = null, onCleanup = null }) {
  if (state.modal) closeModal();
  const prevFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  const backdrop = document.createElement("div");
  backdrop.className = "modal-backdrop";
  backdrop.dataset.modal = name;
  backdrop.innerHTML = `<div class="modal ${className}" role="dialog" aria-modal="true">${html}</div>`;
  els.modalRoot.appendChild(backdrop);
  state.modal = { name, backdrop, onCleanup, prevFocus };
  backdrop.addEventListener("mousedown", (e) => {
    if (e.target === backdrop) closeModal();
  });
  $$("[data-modal-close]", backdrop).forEach((btn) => btn.addEventListener("click", closeModal));
  if (onMount) onMount(backdrop.firstElementChild, backdrop);
  const auto = $("[data-autofocus]", backdrop) || $("input:not([type=hidden]):not([disabled]), textarea, select", backdrop);
  if (auto) {
    setTimeout(() => {
      if (auto.isConnected) {
        auto.focus({ preventScroll: true });
        if (typeof auto.select === "function" && auto.tagName === "INPUT" && auto.type === "text") auto.select();
      }
    }, 40);
  }
  return backdrop;
}

function closeModal() {
  if (!state.modal) return;
  const { backdrop, onCleanup, prevFocus } = state.modal;
  state.modal = null;
  try {
    if (onCleanup) onCleanup();
  } catch {
    /* ignore */
  }
  backdrop.remove();
  if (prevFocus && prevFocus.isConnected && typeof prevFocus.focus === "function") {
    prevFocus.focus({ preventScroll: true });
  }
}

function trapFocus(e, backdrop) {
  const focusables = $$(
    'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    backdrop,
  ).filter((el) => el.offsetParent !== null);
  if (!focusables.length) {
    e.preventDefault();
    return;
  }
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  const active = document.activeElement;
  if (e.shiftKey) {
    if (active === first || !backdrop.contains(active)) {
      e.preventDefault();
      last.focus();
    }
  } else if (active === last || !backdrop.contains(active)) {
    e.preventDefault();
    first.focus();
  }
}

function modalHeader(eyebrow, title, sub = "") {
  return `<div class="modal-head"><div><span class="eyebrow">${escapeHtml(eyebrow)}</span><h2 class="modal-title">${escapeHtml(title)}</h2>${sub ? `<div class="modal-sub">${escapeHtml(sub)}</div>` : ""}</div><button type="button" class="icon-btn modal-close" data-modal-close aria-label="关闭" title="关闭">${icon("close", 18)}</button></div>`;
}

/* ==========================================================================
   日程弹窗
   ========================================================================== */
function openEventModal(eventId = null, opts = {}) {
  const existing = eventId ? findEvent(eventId) : null;
  if (eventId && !existing) {
    showToast("这条日程已经不存在了", "info");
    return;
  }
  const init = existing || { title: "", date: opts.date || state.selectedDate, time: "", note: "" };
  const isEdit = Boolean(existing);
  const html =
    modalHeader(isEdit ? "EDIT SCHEDULE" : "NEW SCHEDULE", isEdit ? "编辑日程" : "创建日程", "写下的安排，会出现在对应日期的「今日待办」里。") +
    `<form id="eventForm" novalidate>` +
    `<div class="form-field"><label for="eventTitle">日程标题 <span style="color:var(--accent)">*</span></label><input id="eventTitle" type="text" maxlength="80" autocomplete="off" placeholder="例如：高等数学期中复习" value="${escapeHtml(init.title)}" data-autofocus /></div>` +
    `<div class="form-row">` +
    `<div class="form-field"><label for="eventDate">日期</label><input id="eventDate" type="date" min="${minDate()}" max="${maxDate()}" value="${escapeHtml(init.date)}" /></div>` +
    `<div class="form-field"><label for="eventTime">时间 <span style="font-weight:400;color:var(--faint)">（可选）</span></label><input id="eventTime" type="time" value="${escapeHtml(init.time || "")}" /></div>` +
    `</div>` +
    `<div class="form-field"><label for="eventNote">备注 <span style="font-weight:400;color:var(--faint)">（可选）</span></label><textarea id="eventNote" maxlength="500" placeholder="地点、要带的东西，或给自己的提醒…">${escapeHtml(init.note || "")}</textarea></div>` +
    `<div class="form-error" id="eventFormError" role="alert"></div>` +
    `<div class="modal-actions"><button type="button" class="btn ghost small" data-modal-close>取消</button><button type="submit" class="btn primary small" id="eventSubmitBtn">${isEdit ? "保存修改" : "创建日程"}</button></div>` +
    `</form>`;
  openModal({
    name: "event",
    html,
    onMount(modal) {
      const form = $("#eventForm", modal);
      const errEl = $("#eventFormError", modal);
      const submitBtn = $("#eventSubmitBtn", modal);
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (submitBtn.disabled) return;
        const title = $("#eventTitle", modal).value.trim();
        const date = $("#eventDate", modal).value;
        const time = $("#eventTime", modal).value.trim();
        const note = $("#eventNote", modal).value.trim();
        errEl.textContent = "";
        if (!title) {
          errEl.textContent = "请给这条日程起个标题";
          $("#eventTitle", modal).focus();
          return;
        }
        if (!inRange(date)) {
          errEl.textContent = `请选择一个 ${state.library.minYear}–${state.library.maxYear} 年之间的有效日期`;
          $("#eventDate", modal).focus();
          return;
        }
        if (time && !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) {
          errEl.textContent = "时间格式应为 HH:MM";
          $("#eventTime", modal).focus();
          return;
        }
        const payload = { title, date, time, note };
        setBusy(submitBtn, true, isEdit ? "保存中…" : "创建中…");
        try {
          let saved;
          if (isEdit) {
            const res = await api.put(`/api/events/${encodeURIComponent(existing.id)}`, payload);
            saved = res.event;
            const idx = state.events.findIndex((ev) => ev.id === existing.id);
            if (idx >= 0) state.events[idx] = saved;
            else state.events.push(saved);
          } else {
            const res = await api.post("/api/events", payload);
            saved = res.event;
            state.events.push(saved);
          }
          closeModal();
          renderCalendar();
          renderNotes();
          if (isEdit) {
            showToast("日程已更新");
          } else {
            const extra = saved.date !== state.selectedDate ? `，安排在 ${formatMD(saved.date)}` : "";
            showToast(`日程已创建${extra}`);
          }
        } catch (err) {
          errEl.textContent = err.message || "日程保存失败，请稍后重试";
          setBusy(submitBtn, false);
        }
      });
    },
  });
}

/* ==========================================================================
   便签弹窗
   ========================================================================== */
function openNoteModal(noteId = null, opts = {}) {
  const existing = noteId ? findNote(noteId) : null;
  if (noteId && !existing) {
    showToast("这张便签已经不存在了", "info");
    return;
  }
  const sections = getOrderedSections();
  if (!sections.length) {
    showToast("便签板块还没有准备好，请稍后再试", "error");
    return;
  }
  const defaultSection =
    existing?.sectionId ||
    (opts.sectionId && sections.some((s) => s.id === opts.sectionId) ? opts.sectionId : null) ||
    sections.find((s) => s.id !== "todo")?.id ||
    sections[0].id;
  let color = existing?.color && NOTE_COLORS.includes(existing.color) ? existing.color : opts.color && NOTE_COLORS.includes(opts.color) ? opts.color : "amber";
  if (!existing && !opts.color) {
    // 按当天已有便签数轮换颜色，让便签墙更鲜活
    const countToday = state.notes.filter((n) => n.date === state.selectedDate).length;
    color = NOTE_COLORS[countToday % NOTE_COLORS.length];
  }
  const isEdit = Boolean(existing);
  const sectionOptions = sections
    .map(
      (s) => `<option value="${escapeHtml(s.id)}" ${s.id === defaultSection ? "selected" : ""}>${escapeHtml(s.name)}${s.id === "todo" ? "（会排在待办日程下方）" : ""}</option>`,
    )
    .join("");
  const swatches = NOTE_COLORS.map(
    (c) => `<button type="button" class="color-swatch ${c === color ? "is-active" : ""}" data-color="${c}" aria-label="便签颜色：${c}" aria-pressed="${c === color}" title="${c}"></button>`,
  ).join("");
  const html =
    modalHeader(isEdit ? "EDIT NOTE" : "NEW NOTE", isEdit ? "编辑便签" : "添一张便签", `写给 ${formatYMD(state.selectedDate)}。保存后可以在右侧按住拖动，更换板块或收进日记。`) +
    `<form id="noteForm" novalidate>` +
    `<div class="form-field"><label for="noteTitleInput">标题 <span style="font-weight:400;color:var(--faint)">（可选）</span></label><input id="noteTitleInput" type="text" maxlength="40" autocomplete="off" placeholder="给这张便签起个名字" value="${escapeHtml(existing?.title || "")}" /></div>` +
    `<div class="form-field"><label for="noteContentInput">内容 <span style="color:var(--accent)">*</span></label><textarea id="noteContentInput" maxlength="2000" rows="4" placeholder="记下此刻的念头、要买的东西、想读的一页书…" data-autofocus>${escapeHtml(existing?.content || "")}</textarea><div class="field-hint"><span>最多 2000 个字符</span><span id="noteContentCount">${(existing?.content || "").length} / 2000</span></div></div>` +
    `<div class="form-row">` +
    `<div class="form-field"><label for="noteSectionSelect">所属板块</label><select id="noteSectionSelect">${sectionOptions}</select></div>` +
    `<div class="form-field"><span class="form-label">便签颜色</span><div class="color-swatches" id="noteSwatches" role="group" aria-label="便签颜色">${swatches}</div></div>` +
    `</div>` +
    `<div class="form-error" id="noteFormError" role="alert"></div>` +
    `<div class="modal-actions"><button type="button" class="btn ghost small" data-modal-close>取消</button><button type="submit" class="btn primary small" id="noteSubmitBtn">${isEdit ? "保存修改" : "贴到便签栏"}</button></div>` +
    `</form>`;
  openModal({
    name: "note",
    html,
    onMount(modal) {
      const form = $("#noteForm", modal);
      const errEl = $("#noteFormError", modal);
      const submitBtn = $("#noteSubmitBtn", modal);
      const contentInput = $("#noteContentInput", modal);
      const contentCount = $("#noteContentCount", modal);
      contentInput.addEventListener("input", () => {
        contentCount.textContent = `${contentInput.value.length} / 2000`;
      });
      $("#noteSwatches", modal).addEventListener("click", (e) => {
        const sw = e.target.closest(".color-swatch");
        if (!sw) return;
        color = sw.dataset.color;
        $$(".color-swatch", modal).forEach((b) => {
          const active = b.dataset.color === color;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-pressed", String(active));
        });
      });
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (submitBtn.disabled) return;
        const title = $("#noteTitleInput", modal).value.trim();
        const content = contentInput.value.replace(/\r\n/g, "\n").trim();
        const sectionId = $("#noteSectionSelect", modal).value;
        errEl.textContent = "";
        if (!content) {
          errEl.textContent = "便签内容不能为空，写点什么吧";
          contentInput.focus();
          return;
        }
        if (content.length > 2000) {
          errEl.textContent = "便签内容最多 2000 个字符";
          contentInput.focus();
          return;
        }
        const payload = { date: state.selectedDate, sectionId, title, content, color };
        setBusy(submitBtn, true, isEdit ? "保存中…" : "张贴中…");
        try {
          let saved;
          if (isEdit) {
            const res = await api.put(`/api/notes/${encodeURIComponent(existing.id)}`, payload);
            saved = res.note;
            const idx = state.notes.findIndex((n) => n.id === existing.id);
            if (idx >= 0) state.notes[idx] = saved;
            else state.notes.push(saved);
          } else {
            const res = await api.post("/api/notes", payload);
            saved = res.note;
            state.notes.push(saved);
          }
          closeModal();
          renderNotes();
          const node = Array.from(els.notesBoards.querySelectorAll(".note-card")).find((n) => n.dataset.noteId === saved.id);
          if (node) node.scrollIntoView({ block: "nearest", behavior: "smooth" });
          showToast(isEdit ? "便签已更新" : "便签已贴好，按住它就能拖动");
        } catch (err) {
          errEl.textContent = err.message || "便签保存失败，请稍后重试";
          setBusy(submitBtn, false);
        }
      });
    },
  });
}

/* ==========================================================================
   自定义便签板块
   ========================================================================== */
const SECTION_ICON_CHOICES = [
  { key: "note", label: "便签" },
  { key: "star", label: "星光" },
  { key: "heart", label: "心意" },
  { key: "spark", label: "灵感" },
  { key: "book", label: "阅读" },
  { key: "feather", label: "随笔" },
  { key: "sun", label: "晴日" },
  { key: "moon", label: "夜色" },
];

function openSectionModal(sectionId = null) {
  const existing = sectionId
    ? state.sections.find((s) => s.id === sectionId && (s.custom === true || String(s.id || "").startsWith("custom_")))
    : null;
  if (sectionId && !existing) {
    showToast("这个自定义板块已经不存在了", "info");
    return;
  }
  const isEdit = Boolean(existing);
  let chosenIcon = isEdit && existing.icon ? existing.icon : "note";
  const previewHint = (isEdit && existing.hint) || "新的角落，留给想记下的东西。";
  const initialName = isEdit ? existing.name || "" : "";
  const iconButtons = SECTION_ICON_CHOICES.map(
    (opt) =>
      `<button type="button" class="section-icon-option ${opt.key === chosenIcon ? "is-active" : ""}" data-section-icon="${opt.key}" role="radio" aria-checked="${opt.key === chosenIcon}" title="${opt.label}" aria-label="板块图标：${opt.label}"><span class="section-icon-glyph">${icon(opt.key, 18)}</span><small>${opt.label}</small></button>`,
  ).join("");
  const html =
    modalHeader(
      isEdit ? "EDIT BOARD" : "NEW BOARD",
      isEdit ? "编辑板块" : "新建板块",
      isEdit
        ? "给这个板块换一个新名字，或换一枚更合心意的图标。里面的便签和排序都会保留。"
        : "给便签栏添一个自定义板块。建好后可以像其他板块一样拖拽排序、放入便签。"
    ) +
    `<form id="sectionForm" novalidate>` +
    `<div class="form-field"><label for="sectionNameInput">板块名称 <span style="color:var(--accent)">*</span></label>` +
    `<div class="section-name-wrap"><input id="sectionNameInput" type="text" maxlength="12" autocomplete="off" placeholder="例如：读书摘抄、旅行计划" value="${escapeHtml(initialName)}" data-autofocus /><span class="section-name-count" id="sectionNameCount">${Array.from(initialName).length} / 12</span></div>` +
    `<div class="field-hint"><span>1–12 个字符，不可与已有板块重名</span></div></div>` +
    `<div class="form-field"><span class="form-label">选一个图标</span><div class="section-icon-grid" id="sectionIconGrid" role="radiogroup" aria-label="板块图标">${iconButtons}</div></div>` +
    `<div class="section-preview"><span class="section-preview-label">预览</span><div class="note-board section-preview-board"><div class="board-head"><span class="board-drag-handle is-static" aria-hidden="true">${icon("grip", 16)}</span><span class="board-icon" id="sectionPreviewIcon">${icon(chosenIcon, 14)}</span><h3 class="board-title" id="sectionPreviewTitle">${escapeHtml(initialName || "你的板块")}</h3><span class="board-count">0</span></div><div class="board-rule"></div><div class="board-empty">${escapeHtml(previewHint)}</div></div></div>` +
    `<div class="form-error" id="sectionFormError" role="alert"></div>` +
    `<div class="modal-actions"><button type="button" class="btn ghost small" data-modal-close>取消</button><button type="submit" class="btn primary small" id="sectionSubmitBtn">${isEdit ? "保存修改" : "创建板块"}</button></div>` +
    `</form>`;
  openModal({
    name: "section",
    className: "modal-section",
    html,
    onMount(modal) {
      const form = $("#sectionForm", modal);
      const nameInput = $("#sectionNameInput", modal);
      const countEl = $("#sectionNameCount", modal);
      const errEl = $("#sectionFormError", modal);
      const submitBtn = $("#sectionSubmitBtn", modal);
      const previewTitle = $("#sectionPreviewTitle", modal);
      const previewIcon = $("#sectionPreviewIcon", modal);
      const iconGrid = $("#sectionIconGrid", modal);
      const syncPreview = () => {
        const text = nameInput.value.trim();
        previewTitle.textContent = text || "你的板块";
        countEl.textContent = `${Array.from(nameInput.value).length} / 12`;
        errEl.textContent = "";
      };
      nameInput.addEventListener("input", syncPreview);
      iconGrid.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-section-icon]");
        if (!btn) return;
        chosenIcon = btn.dataset.sectionIcon;
        $$(".section-icon-option", iconGrid).forEach((b) => {
          const active = b.dataset.sectionIcon === chosenIcon;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-checked", String(active));
        });
        previewIcon.innerHTML = icon(chosenIcon, 14);
      });
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (submitBtn.disabled) return;
        const name = nameInput.value.replace(/\s+/g, " ").trim();
        errEl.textContent = "";
        if (!name) {
          errEl.textContent = "给这个板块起个名字吧";
          nameInput.focus();
          return;
        }
        if (Array.from(name).length > 12) {
          errEl.textContent = "板块名称最多 12 个字符";
          nameInput.focus();
          return;
        }
        if (state.sections.some((s) => (!existing || s.id !== existing.id) && String(s.name || "").trim().toLowerCase() === name.toLowerCase())) {
          errEl.textContent = "已经有同名板块了，换个名字试试";
          nameInput.focus();
          return;
        }
        setBusy(submitBtn, true, isEdit ? "保存中…" : "创建中…");
        try {
          const res = isEdit
            ? await api.put(`/api/sections/${encodeURIComponent(existing.id)}`, { name, icon: chosenIcon })
            : await api.post("/api/sections", { name, icon: chosenIcon });
          const section = res.section;
          if (section) {
            const idx = state.sections.findIndex((s) => s.id === section.id);
            if (idx >= 0) state.sections[idx] = section;
            else state.sections.push(section);
          }
          state.sectionOrder = Array.isArray(res.sectionOrder) ? res.sectionOrder.slice() : state.sectionOrder.concat(section && !isEdit ? [section.id] : []);
          closeModal();
          renderNotes({ preserveScroll: false });
          requestAnimationFrame(() => {
            if (!section) return;
            const created = Array.from(els.notesBoards.querySelectorAll(".note-board")).find((b) => b.dataset.sectionId === section.id);
            if (created) {
              if (isEdit) {
                created.scrollIntoView({ block: "nearest" });
                created.classList.add("is-board-updated");
                setTimeout(() => created.classList.remove("is-board-updated"), 900);
              } else {
                els.notesBoards.scrollTop = els.notesBoards.scrollHeight;
                created.classList.add("is-new-board");
                setTimeout(() => created.classList.remove("is-new-board"), 900);
              }
            }
          });
          showToast(isEdit ? `板块已更新为「${name}」` : `已新建板块「${name}」`);
        } catch (err) {
          errEl.textContent = err.message || (isEdit ? "板块保存失败，请稍后重试" : "板块创建失败，请稍后重试");
          setBusy(submitBtn, false);
        }
      });
    },
  });
}

function requestDeleteSection(sectionId) {
  const section = state.sections.find((s) => s.id === sectionId);
  if (!section) return;
  if (!(section.custom === true || String(section.id || "").startsWith("custom_"))) return;
  const noteCount = state.notes.filter((n) => n.sectionId === sectionId).length;
  openConfirm({
    title: "删除这个板块？",
    message: noteCount
      ? `板块「${section.name}」以及其中的 ${noteCount} 张便签将被永久删除。\n已经抄进日记里的内容不会受影响。`
      : `板块「${section.name}」将被永久删除。\n其他板块和已经写下的日记不会受影响。`,
    confirmText: noteCount ? `删除板块与 ${noteCount} 张便签` : "删除板块",
    cancelText: "保留板块",
    danger: true,
    iconName: "trash",
    onConfirm: async () => {
      const res = await api.del(`/api/sections/${encodeURIComponent(sectionId)}`);
      state.sections = state.sections.filter((s) => s.id !== sectionId);
      state.notes = state.notes.filter((n) => n.sectionId !== sectionId);
      state.sectionOrder = Array.isArray(res.sectionOrder) ? res.sectionOrder.slice() : state.sectionOrder.filter((id) => id !== sectionId);
      renderNotes({ preserveScroll: false });
      showToast(noteCount ? `已删除板块「${section.name}」和其中的 ${noteCount} 张便签` : `已删除板块「${section.name}」`, "success", 2800);
    },
  });
}

/* ==========================================================================
   日期工具：搜索 / 跳转 / 推算
   ========================================================================== */
function openSearchModal() {
  const html =
    modalHeader("FIND A DAY", "搜索日期", "输入日期、节日、农历，或日记与便签里的某句话。") +
    `<div class="search-box">${icon("search", 18)}<input id="searchInput" type="text" maxlength="80" autocomplete="off" spellcheck="false" placeholder="例如：2026-12-23、中秋、流星、高数" data-autofocus /></div>` +
    `<div class="search-chips"><span>试试</span><button type="button" class="chip-btn" data-search-chip="今天">今天</button><button type="button" class="chip-btn" data-search-chip="元旦">元旦</button><button type="button" class="chip-btn" data-search-chip="清明">清明</button><button type="button" class="chip-btn" data-search-chip="中秋">中秋</button><button type="button" class="chip-btn" data-search-chip="国庆">国庆</button></div>` +
    `<div class="search-status" id="searchStatus" aria-live="polite"></div>` +
    `<div class="search-results" id="searchResults"></div>`;
  let timer = null;
  let seq = 0;
  openModal({
    name: "search",
    className: "modal-wide",
    html,
    onCleanup() {
      clearTimeout(timer);
      seq += 1;
    },
    onMount(modal) {
      const input = $("#searchInput", modal);
      const statusEl = $("#searchStatus", modal);
      const resultsEl = $("#searchResults", modal);
      const initialEmpty = () =>
        `<div class="search-empty"><b>日子那么多，慢慢找。</b>可以试试「${escapeHtml(state.today.slice(0, 4))}-10-01」「中秋」，<br>或者日记里某一句还记得的话。</div>`;
      statusEl.textContent = "输入关键词，开始寻找某个日子。";
      resultsEl.innerHTML = initialEmpty();

      const renderResults = (q, results) => {
        if (!results.length) {
          statusEl.textContent = `没有找到与「${q}」有关的日期`;
          resultsEl.innerHTML = '<div class="search-empty"><b>纸页里暂时没有回音</b>换个关键词试试：节气、节日、日期，或某个写过的词。</div>';
          return;
        }
        statusEl.textContent = `找到 ${results.length} 个相关的日子，点击即可翻到那一天`;
        resultsEl.innerHTML = results
          .map((r) => {
            const iso = r.date;
            if (!isValidISO(iso)) return "";
            const [y, m, d] = iso.split("-").map(Number);
            const tags = [];
            tags.push(`<span class="sr-tag">${escapeHtml(weekdayCN(iso))}</span>`);
            if (r.festival) tags.push(`<span class="sr-tag" data-tag="节日">${escapeHtml(r.festival)}</span>`);
            const sources = Array.isArray(r.sources) ? r.sources : [];
            sources.forEach((src) => {
              if (["日期", "节日", "农历"].includes(src)) return;
              tags.push(`<span class="sr-tag">${escapeHtml(src)}</span>`);
            });
            const snippet = r.snippet ? `<div class="sr-snippet">${escapeHtml(r.snippet)}</div>` : "";
            return `<button type="button" class="search-result" data-result-date="${iso}"><span class="sr-date-box"><span class="sr-day">${d}</span><span class="sr-month">${m}月</span></span><span class="sr-main"><span class="sr-label-row"><span class="sr-label">${y}年${m}月${d}日</span>${tags.join("")}</span>${snippet}</span><span class="sr-arrow">${icon("chevronRight", 16)}</span></button>`;
          })
          .join("");
      };

      const runSearch = async (rawQuery) => {
        const q = String(rawQuery || "").trim();
        const mySeq = ++seq;
        if (!q) {
          statusEl.textContent = "输入关键词，开始寻找某个日子。";
          resultsEl.innerHTML = initialEmpty();
          return;
        }
        statusEl.textContent = "正在翻找…";
        try {
          const res = await api.get(`/api/search?q=${encodeURIComponent(q)}&today=${encodeURIComponent(state.today)}`);
          if (mySeq !== seq || !input.isConnected) return;
          renderResults(q, res.results || []);
        } catch (err) {
          if (mySeq !== seq || !input.isConnected) return;
          statusEl.textContent = "";
          resultsEl.innerHTML = `<div class="search-empty"><b>暂时没能搜索</b>${escapeHtml(err.message || "请稍后再试一次。")}</div>`;
        }
      };
      const scheduleSearch = () => {
        clearTimeout(timer);
        timer = setTimeout(() => runSearch(input.value), 220);
      };
      input.addEventListener("input", scheduleSearch);
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          clearTimeout(timer);
          runSearch(input.value);
        }
      });
      modal.addEventListener("click", (e) => {
        const chip = e.target.closest("[data-search-chip]");
        if (chip) {
          input.value = chip.dataset.searchChip === "今天" ? state.today : chip.dataset.searchChip;
          input.focus();
          clearTimeout(timer);
          runSearch(input.value);
          return;
        }
        const row = e.target.closest(".search-result");
        if (row) {
          const iso = row.dataset.resultDate;
          closeModal();
          selectDateByUser(iso, { focus: false });
        }
      });
    },
  });
}

function openJumpModal() {
  const html =
    modalHeader("GO TO A DAY", "日期跳转", "直接翻到想去的那个日子，日历和日记会一起跟过去。") +
    `<div class="form-field"><label for="jumpDateInput">选择要前往的日期</label><input id="jumpDateInput" class="jump-date-input" type="date" min="${minDate()}" max="${maxDate()}" value="${state.selectedDate}" data-autofocus /></div>` +
    `<div class="quick-days"><span>快捷</span><button type="button" class="chip-btn" data-jump-quick="today">今天</button><button type="button" class="chip-btn" data-jump-quick="tomorrow">明天</button><button type="button" class="chip-btn" data-jump-quick="week">一周后</button><button type="button" class="chip-btn" data-jump-quick="month">下月今日</button></div>` +
    `<div class="jump-preview" id="jumpPreview" aria-live="polite" style="margin-top:12px"><div class="jp-date">—</div><div class="jp-meta">选择一个日期</div></div>` +
    `<div class="modal-actions"><button type="button" class="btn ghost small" data-modal-close>取消</button><button type="button" class="btn primary small" id="jumpConfirmBtn">去往这一天</button></div>`;
  let previewSeq = 0;
  openModal({
    name: "jump",
    html,
    onCleanup() {
      previewSeq += 1;
    },
    onMount(modal) {
      const input = $("#jumpDateInput", modal);
      const preview = $("#jumpPreview", modal);
      const confirmBtn = $("#jumpConfirmBtn", modal);
      const updatePreview = async () => {
        const mySeq = ++previewSeq;
        const iso = input.value;
        if (!inRange(iso)) {
          preview.innerHTML = `<div class="jp-date">—</div><div class="jp-meta">请选择一个 ${state.library.minYear}–${state.library.maxYear} 年之间的有效日期</div>`;
          confirmBtn.disabled = true;
          return;
        }
        confirmBtn.disabled = false;
        const date = parseISO(iso);
        preview.innerHTML = `<div class="jp-date">${formatYMD(iso)} · ${weekdayCN(iso)}</div><div class="jp-meta">${escapeHtml(relativeDayLabel(iso, state.today))}${iso === state.today ? " · 今天" : ""}</div>`;
        try {
          await loadYear(date.getFullYear());
        } catch {
          return;
        }
        if (mySeq !== previewSeq || !input.isConnected) return;
        const info = dayInfo(iso);
        const extra = info?.festival
          ? `<span class="jp-festival">${escapeHtml(info.festival)}</span>${info.lunar && info.lunar !== info.festival ? ` · 农历${escapeHtml(info.lunar)}` : ""}`
          : info?.lunar
            ? `农历${escapeHtml(info.lunar)}`
            : "寻常一日，也值得好好记下";
        preview.innerHTML = `<div class="jp-date">${formatYMD(iso)} · ${weekdayCN(iso)}</div><div class="jp-meta">${iso === state.today ? "今天 · 此刻" : escapeHtml(relativeDayLabel(iso, state.today))}<br>${extra}</div>`;
      };
      const go = () => {
        const iso = input.value;
        if (!inRange(iso)) return;
        closeModal();
        selectDateByUser(iso, { focus: false });
      };
      input.addEventListener("input", updatePreview);
      input.addEventListener("change", updatePreview);
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          go();
        }
      });
      modal.addEventListener("click", (e) => {
        const quick = e.target.closest("[data-jump-quick]");
        if (!quick) return;
        let target = state.today;
        if (quick.dataset.jumpQuick === "tomorrow") target = addDaysISO(state.today, 1);
        else if (quick.dataset.jumpQuick === "week") target = addDaysISO(state.today, 7);
        else if (quick.dataset.jumpQuick === "month") target = addMonthsISO(state.today, 1);
        if (target > maxDate()) target = maxDate();
        if (target < minDate()) target = minDate();
        input.value = target;
        updatePreview();
      });
      confirmBtn.addEventListener("click", go);
      updatePreview();
    },
  });
}

function openCalcModal() {
  const today = state.today;
  let start = state.selectedDate;
  let end = today;
  if (start === end) end = addDaysISO(today, 30);
  if (end > maxDate()) end = maxDate();
  const html =
    modalHeader("COUNT THE DAYS", "日期推算", "选两个日子，看看它们之间隔着多少天。") +
    `<div class="calc-fields">` +
    `<div class="form-field"><label for="calcStart">起始日期</label><input id="calcStart" type="date" min="${minDate()}" max="${maxDate()}" value="${start}" /></div>` +
    `<div class="calc-arrow" aria-hidden="true">${icon("arrowRight", 16)}</div>` +
    `<div class="form-field"><label for="calcEnd">结束日期</label><input id="calcEnd" type="date" min="${minDate()}" max="${maxDate()}" value="${end}" /></div>` +
    `</div>` +
    `<div class="calc-swap"><button type="button" class="chip-btn" id="calcSwapBtn">${icon("swap", 12)} 交换起止日期</button></div>` +
    `<div class="calc-result" id="calcResult" aria-live="polite"></div>` +
    `<div class="calc-range-copy" id="calcRangeCopy"></div>` +
    `<div class="modal-actions"><button type="button" class="btn primary small" data-modal-close>完成</button></div>`;
  openModal({
    name: "calc",
    className: "modal-wide",
    html,
    onMount(modal) {
      const startInput = $("#calcStart", modal);
      const endInput = $("#calcEnd", modal);
      const resultEl = $("#calcResult", modal);
      const copyEl = $("#calcRangeCopy", modal);
      const update = () => {
        const a = startInput.value;
        const b = endInput.value;
        if (!inRange(a) || !inRange(b)) {
          resultEl.className = "calc-result";
          resultEl.innerHTML = `<div class="calc-result-label">等待选择日期</div><div class="calc-result-sub" style="margin-top:6px">请先选好完整的起始日期与结束日期（${state.library.minYear}–${state.library.maxYear} 年）。</div>`;
          copyEl.textContent = "";
          return;
        }
        const diff = diffDays(a, b);
        resultEl.className = `calc-result ${diff < 0 ? "is-negative" : ""}`;
        let label = "相隔天数";
        let sub = "";
        let extra = "";
        if (diff > 0) {
          sub = `从 ${formatYMD(a)} 到 ${formatYMD(b)}，一共 ${diff + 1} 天（含首尾两日）。`;
          if (diff % 7 === 0) extra = `恰好 ${diff / 7} 整周。`;
          else if (diff >= 7) extra = `约 ${(diff / 7).toFixed(1)} 周，约 ${(diff / 30.44).toFixed(1)} 个月。`;
          else extra = "短短几天，也值得认真度过。";
        } else if (diff === 0) {
          label = "相隔天数";
          sub = `起止是同一天：${formatYMD(a)}。日子在这一格停了一下。`;
          extra = "从今天到明天是 1 天，从今天到今天则是 0 天。";
        } else {
          label = "反向相隔 · 结束日期更早";
          sub = `结束日期 ${formatYMD(b)} 比起始日期 ${formatYMD(a)} 早 ${-diff} 天。`;
          extra = `把两个日期交换过来，就相隔 ${-diff} 天。`;
        }
        resultEl.innerHTML = `<div class="calc-result-label">${label}</div><div class="calc-result-value">${diff}<span class="calc-unit">天</span></div><div class="calc-result-sub">${sub}</div><div class="calc-extra">${extra}</div>`;
        copyEl.textContent = `${formatYMD(a)} ${weekdayCN(a)} → ${formatYMD(b)} ${weekdayCN(b)}`;
      };
      startInput.addEventListener("input", update);
      startInput.addEventListener("change", update);
      endInput.addEventListener("input", update);
      endInput.addEventListener("change", update);
      $("#calcSwapBtn", modal).addEventListener("click", () => {
        const tmp = startInput.value;
        startInput.value = endInput.value;
        endInput.value = tmp;
        update();
      });
      update();
    },
  });
}

/* ==========================================================================
   拖拽：便签 → 日记 / 板块；板块排序
   ========================================================================== */
function clearNoteDropHighlights() {
  els.diaryFrame.classList.remove("drop-target");
  $$(".note-board.is-note-over", els.notesBoards).forEach((b) => b.classList.remove("is-note-over"));
}

function cleanupNoteDrag() {
  const drag = state.noteDrag;
  if (!drag) return;
  if (drag.raf) cancelAnimationFrame(drag.raf);
  if (drag.ghost) drag.ghost.remove();
  if (drag.sourceEl) drag.sourceEl.classList.remove("is-source-dragging");
  document.body.classList.remove("is-dragging-note");
  clearNoteDropHighlights();
  window.removeEventListener("pointermove", onNoteDragMove);
  window.removeEventListener("pointerup", onNoteDragEnd);
  window.removeEventListener("pointercancel", onNoteDragCancel);
  window.removeEventListener("blur", onNoteDragCancel);
  state.noteDrag = null;
}

function onNoteDragCancel() {
  cleanupNoteDrag();
}

function startNoteDrag(e, card) {
  if (e.button !== undefined && e.button !== 0) return;
  if (e.target.closest("button, a, audio, input, select, textarea")) return;
  if (state.boardDrag) return;
  const noteId = card.dataset.noteId;
  if (!noteId) return;
  if (state.noteDrag) cleanupNoteDrag();
  const rect = card.getBoundingClientRect();
  state.noteDrag = {
    pointerId: e.pointerId,
    noteId,
    sourceEl: card,
    startX: e.clientX,
    startY: e.clientY,
    offsetX: e.clientX - rect.left,
    offsetY: e.clientY - rect.top,
    width: rect.width,
    active: false,
    ghost: null,
    dropZone: null,
    dropSectionId: null,
    lastX: e.clientX,
    lastY: e.clientY,
    raf: 0,
    startedAt: Date.now(),
  };
  window.addEventListener("pointermove", onNoteDragMove, { passive: false });
  window.addEventListener("pointerup", onNoteDragEnd);
  window.addEventListener("pointercancel", onNoteDragCancel);
  window.addEventListener("blur", onNoteDragCancel);
  e.preventDefault();
}

function onNoteDragMove(e) {
  const drag = state.noteDrag;
  if (!drag || e.pointerId !== drag.pointerId) return;
  const dx = e.clientX - drag.startX;
  const dy = e.clientY - drag.startY;
  if (!drag.active) {
    if (Math.hypot(dx, dy) < 6) return;
    drag.active = true;
    const ghost = drag.sourceEl.cloneNode(true);
    ghost.classList.add("note-drag-ghost");
    ghost.classList.remove("is-source-dragging");
    ghost.removeAttribute("tabindex");
    ghost.removeAttribute("id");
    ghost.style.width = `${drag.width}px`;
    ghost.style.setProperty("--drag-x", `${e.clientX - drag.offsetX}px`);
    ghost.style.setProperty("--drag-y", `${e.clientY - drag.offsetY}px`);
    $$(".note-actions", ghost).forEach((n) => n.remove());
    document.body.appendChild(ghost);
    drag.ghost = ghost;
    drag.sourceEl.classList.add("is-source-dragging");
    document.body.classList.add("is-dragging-note");
  }
  e.preventDefault();
  drag.lastX = e.clientX;
  drag.lastY = e.clientY;
  // 一帧只写一次位置：用 transform 驱动浮起的便签，避免逐事件触发布局抖动。
  if (!drag.raf) {
    drag.raf = requestAnimationFrame(() => {
      const current = state.noteDrag;
      if (!current || current !== drag) return;
      current.raf = 0;
      paintNoteDrag(current);
    });
  }
}

function updateNoteDropTarget(drag) {
  clearNoteDropHighlights();
  drag.dropZone = null;
  drag.dropSectionId = null;
  const under = document.elementFromPoint(drag.lastX, drag.lastY);
  if (!under) return;
  const diaryFrame = under.closest("#diaryFrame");
  if (diaryFrame) {
    if (isEditableDate(state.selectedDate, state.today)) {
      drag.dropZone = "diary";
      els.diaryFrame.classList.add("drop-target");
    } else {
      drag.dropZone = "diary-future";
    }
    return;
  }
  const board = under.closest(".note-board");
  if (board && els.notesBoards.contains(board)) {
    drag.dropZone = "board";
    drag.dropSectionId = board.dataset.sectionId;
    board.classList.add("is-note-over");
  }
}

function paintNoteDrag(drag) {
  if (!drag || !drag.active) return;
  if (drag.ghost) {
    drag.ghost.style.setProperty("--drag-x", `${drag.lastX - drag.offsetX}px`);
    drag.ghost.style.setProperty("--drag-y", `${drag.lastY - drag.offsetY}px`);
  }
  updateNoteDropTarget(drag);
}

async function onNoteDragEnd(e) {
  const drag = state.noteDrag;
  if (!drag || e.pointerId !== drag.pointerId) return;
  if (!drag.active) {
    const noteId = drag.noteId;
    cleanupNoteDrag();
    openNoteModal(noteId);
    return;
  }
  // 保证松手时的落点判定与最后一次指针位置一致
  updateNoteDropTarget(drag);
  const { noteId, dropZone, dropSectionId, lastX, lastY } = drag;
  cleanupNoteDrag();
  if (dropZone === "diary") {
    await dropNoteIntoDiary(noteId, lastX, lastY);
  } else if (dropZone === "diary-future") {
    showToast("未来的纸页还空着，等那一天到来再收下这张便签吧", "info", 2400);
  } else if (dropZone === "board" && dropSectionId) {
    await moveNoteToSection(noteId, dropSectionId);
  }
}

async function dropNoteIntoDiary(noteId, x, y) {
  const note = findNote(noteId);
  if (!note) return;
  const iso = state.selectedDate;
  if (!isEditableDate(iso, state.today)) {
    showToast("未来的纸页还空着，等那一天到来再收下这张便签吧", "info", 2400);
    return;
  }
  const html = buildStickyEmbedHtml(note);
  const editing = state.isEditing && isEditableDate(iso, state.today);
  if (editing) {
    insertHtmlIntoDiary(html, { x, y });
    els.diaryPlaceholder.hidden = true;
    markDiaryDirty();
    showToast("已把便签抄进日记，原来那张仍留在便签栏", "success", 2400);
    return;
  }
  // 非编辑状态：直接加入当前这一页并立刻保存，便签栏里的原便签保持不变
  els.diaryState.hidden = true;
  els.diaryPlaceholder.hidden = true;
  insertHtmlIntoDiary(html, { x, y, useSavedRange: false });
  const payload = collectDiaryPayload();
  try {
    const res = await api.put(`/api/diaries/${iso}`, payload);
    if (res.diary) state.diaries[iso] = res.diary;
    else delete state.diaries[iso];
    if (state.selectedDate === iso) {
      if (!state.isEditing) renderDiary({ focus: false });
      renderNotes();
    }
    renderCalendar();
    showToast("已把便签收进这一页日记，原来那张仍留在便签栏", "success", 2600);
  } catch (err) {
    if (state.selectedDate === iso) renderDiary({ focus: false });
    showToast(err.message || "便签没能收进日记，请稍后再试", "error", 3200);
  }
}

async function moveNoteToSection(noteId, targetSectionId) {
  const note = findNote(noteId);
  if (!note) return;
  if (!state.sections.some((s) => s.id === targetSectionId)) return;
  if (note.sectionId === targetSectionId) return;
  const oldSectionId = note.sectionId;
  const target = state.sections.find((s) => s.id === targetSectionId);
  note.sectionId = targetSectionId;
  renderNotes();
  try {
    const res = await api.put(`/api/notes/${encodeURIComponent(noteId)}`, { sectionId: targetSectionId });
    const idx = state.notes.findIndex((n) => n.id === noteId);
    if (idx >= 0) state.notes[idx] = res.note;
    renderNotes();
    showToast(`便签已移到「${target?.name || "新板块"}」`, "success", 2000);
  } catch (err) {
    note.sectionId = oldSectionId;
    renderNotes();
    showToast(err.message || "便签移动失败，已放回原板块", "error");
  }
}

function cancelBoardFlip(el) {
  if (el._boardFlipAnim) {
    try { el._boardFlipAnim.cancel(); } catch { /* ignore */ }
    el._boardFlipAnim = null;
  }
  if (el._boardDropAnim) {
    try { el._boardDropAnim.cancel(); } catch { /* ignore */ }
    el._boardDropAnim = null;
  }
}

function boardFlipOffset(el) {
  if (!el._boardFlipAnim) return 0;
  const tr = getComputedStyle(el).transform;
  if (!tr || tr === "none") return 0;
  try {
    return new DOMMatrixReadOnly(tr).m42;
  } catch {
    return 0;
  }
}

function resetBoardsMotion() {
  if (!els.notesBoards) return;
  $$(".note-board", els.notesBoards).forEach((board) => {
    cancelBoardFlip(board);
    board.style.transform = "";
    board.classList.remove("is-board-dragging");
  });
}

function cleanupBoardDrag() {
  const drag = state.boardDrag;
  if (!drag) return;
  if (drag.raf) {
    cancelAnimationFrame(drag.raf);
    drag.raf = 0;
  }
  if (drag.boardEl) drag.boardEl.classList.remove("is-board-dragging");
  document.body.classList.remove("is-dragging-board");
  window.removeEventListener("pointermove", onBoardDragMove);
  window.removeEventListener("pointerup", onBoardDragEnd);
  window.removeEventListener("pointercancel", onBoardDragCancel);
  window.removeEventListener("blur", onBoardDragCancel);
  state.boardDrag = null;
}

function settleDraggedBoard(boardEl, fromY, reducedMotion) {
  if (!boardEl) return;
  if (reducedMotion || Math.abs(fromY) < 0.5) {
    boardEl.style.transform = "";
    return;
  }
  boardEl.style.transform = "";
  const anim = boardEl.animate(
    [{ transform: `translateY(${fromY.toFixed(2)}px)` }, { transform: "translateY(0px)" }],
    { duration: 200, easing: "cubic-bezier(0.22, 0.8, 0.2, 1)" }
  );
  boardEl._boardDropAnim = anim;
  const done = () => {
    if (boardEl._boardDropAnim === anim) boardEl._boardDropAnim = null;
    boardEl.style.transform = "";
  };
  anim.onfinish = done;
  anim.oncancel = done;
}

function onBoardDragCancel() {
  const drag = state.boardDrag;
  if (!drag) return;
  const changed = drag.changed;
  const original = drag.originalOrder.slice();
  const boardEl = drag.boardEl;
  cleanupBoardDrag();
  resetBoardsMotion();
  if (changed) {
    state.sectionOrder = original;
    renderNotes();
  } else if (boardEl) {
    boardEl.style.transform = "";
  }
}

function startBoardDrag(e, handle) {
  if (e.button !== undefined && e.button !== 0) return;
  if (state.noteDrag || state.boardDrag) return;
  const boardEl = handle.closest(".note-board");
  const sectionId = boardEl?.dataset.sectionId;
  if (!boardEl || !sectionId) return;
  // 上一次落位动画若还未结束，先收尾，避免影响这一次的位置计算。
  resetBoardsMotion();
  const rect = boardEl.getBoundingClientRect();
  state.boardDrag = {
    pointerId: e.pointerId,
    sectionId,
    boardEl,
    handle,
    startY: e.clientY,
    lastY: e.clientY,
    grabOffset: e.clientY - rect.top,
    height: rect.height,
    active: false,
    changed: false,
    translateY: 0,
    raf: 0,
    originalOrder: getOrderedSections().map((s) => s.id),
    reducedMotion: window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  };
  window.addEventListener("pointermove", onBoardDragMove, { passive: false });
  window.addEventListener("pointerup", onBoardDragEnd);
  window.addEventListener("pointercancel", onBoardDragCancel);
  window.addEventListener("blur", onBoardDragCancel);
  e.preventDefault();
}

function onBoardDragMove(e) {
  const drag = state.boardDrag;
  if (!drag || e.pointerId !== drag.pointerId) return;
  drag.lastY = e.clientY;
  if (!drag.active) {
    if (Math.abs(drag.lastY - drag.startY) < 4) return;
    drag.active = true;
    drag.boardEl.classList.add("is-board-dragging");
    document.body.classList.add("is-dragging-board");
  }
  e.preventDefault();
  if (!drag.raf) {
    drag.raf = requestAnimationFrame(() => boardDragFrame(drag));
  }
}

function reorderBoardsForDrag(drag, insertBeforeEl) {
  const container = els.notesBoards;
  const dragged = drag.boardEl;
  // FLIP 第一步：记录其余板块当前的视觉位置（连同上一次尚未结束的补间）
  const before = [];
  for (const board of $$(".note-board", container)) {
    if (board === dragged) continue;
    const extra = boardFlipOffset(board);
    cancelBoardFlip(board);
    before.push([board, board.offsetTop + extra]);
  }
  const oldTranslate = drag.translateY;
  // 真正移动 DOM：只移动被拖动的这一个节点
  if (insertBeforeEl) container.insertBefore(dragged, insertBeforeEl);
  else container.appendChild(dragged);
  // 拖动中的板块：重新换算 translateY，让它的视觉位置始终贴着指针，不因 DOM 换位而跳动
  const newLayoutTop = dragged.getBoundingClientRect().top - oldTranslate;
  const desiredTop = drag.lastY - drag.grabOffset;
  drag.translateY = desiredTop - newLayoutTop;
  dragged.style.transform = `translateY(${drag.translateY.toFixed(2)}px)`;
  // FLIP 最后一步：其余板块从旧位置平滑滑向新位置
  if (!drag.reducedMotion) {
    for (const [board, oldVisualOffset] of before) {
      const delta = oldVisualOffset - board.offsetTop;
      if (Math.abs(delta) < 0.5) continue;
      const anim = board.animate(
        [{ transform: `translateY(${delta.toFixed(2)}px)` }, { transform: "translateY(0px)" }],
        { duration: 230, easing: "cubic-bezier(0.22, 0.8, 0.2, 1)" }
      );
      board._boardFlipAnim = anim;
      anim.onfinish = () => {
        if (board._boardFlipAnim === anim) board._boardFlipAnim = null;
      };
      anim.oncancel = () => {
        if (board._boardFlipAnim === anim) board._boardFlipAnim = null;
      };
    }
  }
}

function boardDragFrame(drag) {
  drag.raf = 0;
  if (state.boardDrag !== drag || !drag.active) return;
  const container = els.notesBoards;
  const dragged = drag.boardEl;
  const cRect = container.getBoundingClientRect();
  const maxScroll = Math.max(0, container.scrollHeight - container.clientHeight);
  // 靠近侧栏上下边缘时自动滚动，方便把板块放到视野之外的位置
  let nearEdge = false;
  if (maxScroll > 0) {
    const edge = 46;
    let delta = 0;
    if (drag.lastY < cRect.top + edge && container.scrollTop > 0) {
      const strength = clamp((cRect.top + edge - drag.lastY) / edge, 0, 1.6);
      delta = -Math.max(2, Math.round(3 + strength * 11));
    } else if (drag.lastY > cRect.bottom - edge && container.scrollTop < maxScroll) {
      const strength = clamp((drag.lastY - (cRect.bottom - edge)) / edge, 0, 1.6);
      delta = Math.max(2, Math.round(3 + strength * 11));
    }
    if (delta) {
      container.scrollTop = clamp(container.scrollTop + delta, 0, maxScroll);
      nearEdge = true;
    }
  }
  // 只写 transform，不读取会触发反复重排的布局属性
  const currentRect = dragged.getBoundingClientRect();
  const layoutTop = currentRect.top - drag.translateY;
  const desiredTop = drag.lastY - drag.grabOffset;
  drag.translateY = desiredTop - layoutTop;
  dragged.style.transform = `translateY(${drag.translateY.toFixed(2)}px)`;
  // 以被拖动板块的视觉中线与其他板块的视觉中线比较，决定插入位置
  const draggedCenter = desiredTop + drag.height / 2;
  const contentTop = cRect.top + container.clientTop - container.scrollTop;
  let insertBeforeEl = null;
  for (const board of $$(".note-board", container)) {
    if (board === dragged) continue;
    const center = contentTop + board.offsetTop + boardFlipOffset(board) + board.offsetHeight / 2;
    if (draggedCenter < center) {
      insertBeforeEl = board;
      break;
    }
  }
  const next = dragged.nextElementSibling;
  const needMove = insertBeforeEl ? next !== insertBeforeEl : next !== null;
  if (needMove) {
    reorderBoardsForDrag(drag, insertBeforeEl);
    drag.changed = true;
  }
  if (nearEdge && state.boardDrag === drag) {
    drag.raf = requestAnimationFrame(() => boardDragFrame(drag));
  }
}

async function onBoardDragEnd(e) {
  const drag = state.boardDrag;
  if (!drag || e.pointerId !== drag.pointerId) return;
  if (!drag.active) {
    cleanupBoardDrag();
    return;
  }
  if (drag.raf) {
    cancelAnimationFrame(drag.raf);
    drag.raf = 0;
  }
  const newOrder = $$(".note-board", els.notesBoards).map((b) => b.dataset.sectionId);
  const original = drag.originalOrder.slice();
  const changed = newOrder.join("|") !== original.join("|");
  const boardEl = drag.boardEl;
  const fromY = drag.translateY;
  const reduced = drag.reducedMotion;
  cleanupBoardDrag();
  settleDraggedBoard(boardEl, fromY, reduced);
  if (!changed) return;
  state.sectionOrder = newOrder;
  const seq = (state.boardSaveSeq = (state.boardSaveSeq || 0) + 1);
  try {
    const res = await api.put("/api/sections/order", { order: newOrder });
    if (seq === state.boardSaveSeq) state.sectionOrder = res.sectionOrder || newOrder;
  } catch (err) {
    if (seq === state.boardSaveSeq) {
      state.sectionOrder = original;
      resetBoardsMotion();
      renderNotes();
      showToast(err.message || "板块顺序没能保存，已恢复原样", "error");
    }
  }
}

/* ==========================================================================
   时钟与跨日
   ========================================================================== */
function startClock() {
  tickClock();
  clearInterval(state.dayTimer);
  state.dayTimer = setInterval(tickClock, 500);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") {
      if (state.isEditing && state.diaryDirty) flushDiarySave();
    } else {
      tickClock();
    }
  });
  window.addEventListener("beforeunload", () => {
    if (state.isEditing && state.diaryDirty) {
      try {
        clearTimeout(state.saveTimer);
        const payload = collectDiaryPayload();
        fetch(`/api/diaries/${state.selectedDate}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
          keepalive: true,
        }).catch(() => {});
      } catch {
        /* ignore */
      }
    }
  });
}

async function tickClock() {
  if (!state.loaded) return;
  const now = new Date();
  if (state.selectedDate === state.today) {
    const text = formatClock(now);
    if (els.notesClock.textContent !== text) els.notesClock.textContent = text;
  }
  const local = toISO(now);
  if (local !== state.today && inRange(local)) {
    const wasEditing = state.isEditing;
    const editingDate = state.selectedDate;
    state.today = local;
    if (!wasEditing) {
      await selectDateByUser(local, { focus: false });
    } else {
      renderCalendar();
      renderNotes();
      if (editingDate === state.selectedDate) renderWeather();
    }
    showToast("新的一天到了，今天也要好好记录", "info", 3200);
  }
}

/* ==========================================================================
   事件绑定
   ========================================================================== */
function closeCalMenu() {
  els.calMenuPopover.hidden = true;
  els.calMenuBtn.setAttribute("aria-expanded", "false");
}

function bindStaticEvents() {
  // 顶栏
  els.profileBtn.addEventListener("click", async () => {
    if (state.isEditing && state.diaryDirty) await flushDiarySave();
    openSettings();
  });
  els.quickThemeBtn.addEventListener("click", () => {
    const next = state.settings.theme === "dark" ? "light" : "dark";
    chooseTheme(next);
  });

  // 日历头部
  els.prevBtn.addEventListener("click", () => navigateCalendar(-1));
  els.nextBtn.addEventListener("click", () => navigateCalendar(1));
  els.todayBtn.addEventListener("click", () => {
    selectDateByUser(state.today, { focus: true });
  });
  els.viewToggle.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-view]");
    if (!btn || btn.dataset.view === state.view) return;
    state.view = btn.dataset.view;
    renderCalendar();
  });
  // 鼠标滚轮翻阅日历：向上回看，向下翻阅（月视图切换月份，周视图切换周）
  let wheelAccum = 0;
  let wheelLastAt = 0;
  let wheelLockUntil = 0;
  let wheelNavigating = false;
  els.calendarCard.title = "在日历上滚动鼠标滚轮，可向上 / 向下切换日期";
  els.calendarCard.addEventListener(
    "wheel",
    (e) => {
      if (e.ctrlKey || state.modal || state.settingsOpen || !state.loaded) return;
      if (e.target.closest(".cal-popover")) return;
      const unit = e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? 320 : 1;
      const delta = e.deltaY * unit;
      if (Math.abs(delta) < 0.5) return;
      e.preventDefault();
      const now = performance.now();
      if (wheelNavigating || now < wheelLockUntil) {
        wheelAccum = 0;
        return;
      }
      if (now - wheelLastAt > 240) wheelAccum = 0;
      wheelLastAt = now;
      wheelAccum += delta;
      if (Math.abs(wheelAccum) < 24) return;
      const dir = wheelAccum > 0 ? 1 : -1;
      wheelAccum = 0;
      wheelLockUntil = now + 360;
      wheelNavigating = true;
      if (!els.calMenuPopover.hidden) closeCalMenu();
      const flipClass = dir > 0 ? "is-flip-next" : "is-flip-prev";
      Promise.resolve(navigateCalendar(dir))
        .then(() => {
          if (!els.calBody.isConnected) return;
          els.calBody.classList.remove("is-flip-next", "is-flip-prev");
          void els.calBody.offsetWidth;
          els.calBody.classList.add(flipClass);
          setTimeout(() => els.calBody.classList.remove(flipClass), 360);
        })
        .catch(() => {})
        .finally(() => {
          wheelNavigating = false;
        });
    },
    { passive: false },
  );
  els.addEventBtn.addEventListener("click", () => openEventModal(null, { date: state.selectedDate }));
  els.calMenuBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const willOpen = els.calMenuPopover.hidden;
    els.calMenuPopover.hidden = !willOpen;
    els.calMenuBtn.setAttribute("aria-expanded", String(willOpen));
    if (willOpen) closeWeatherMenuState();
  });
  els.calMenuPopover.addEventListener("click", (e) => {
    const item = e.target.closest("[data-tool]");
    if (!item) return;
    closeCalMenu();
    const tool = item.dataset.tool;
    if (tool === "search") openSearchModal();
    else if (tool === "jump") openJumpModal();
    else if (tool === "calc") openCalcModal();
  });
  els.calBody.addEventListener("click", (e) => {
    const retry = e.target.closest("[data-cal-retry]");
    if (retry) {
      renderCalendar();
      return;
    }
    const eventBtn = e.target.closest(".week-event");
    if (eventBtn) {
      e.stopPropagation();
      openEventModal(eventBtn.dataset.eventId);
      return;
    }
    const cell = e.target.closest("[data-date]");
    if (!cell) return;
    selectDateByUser(cell.dataset.date, { fromCalendar: true, focus: true });
  });
  els.calBody.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const cell = e.target.closest(".week-cell");
    if (cell && e.target === cell) {
      e.preventDefault();
      selectDateByUser(cell.dataset.date, { fromCalendar: true, focus: true });
    }
  });

  // 日记头部
  els.editDiaryBtn.addEventListener("click", async () => {
    const iso = state.selectedDate;
    if (iso > state.today) return;
    if (state.isEditing) {
      await finishEditing();
    } else {
      state.isEditing = true;
      renderDiary({ focus: true });
    }
  });
  els.saveState.addEventListener("click", () => {
    if (els.saveState.classList.contains("is-error") && state.diaryDirty) flushDiarySave();
  });
  els.saveState.style.cursor = "pointer";

  // 天气
  els.weatherBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (els.weatherBtn.disabled) return;
    setWeatherMenu(!state.weatherMenuOpen);
  });
  els.weatherMenu.addEventListener("click", (e) => {
    const opt = e.target.closest("[data-weather]");
    if (!opt || opt.disabled) return;
    const next = opt.dataset.weather;
    closeWeatherMenuState();
    if (next !== state.weather) {
      state.weather = next;
      renderWeather();
      markDiaryDirty();
    }
  });

  // 心情条
  const moodEditable = () => state.isEditing && isEditableDate(state.selectedDate, state.today);
  const moodFromX = (clientX) => {
    const rect = els.moodBar.getBoundingClientRect();
    if (rect.width <= 0) return state.mood;
    return Math.round(clamp((clientX - rect.left) / rect.width, 0, 1) * 100);
  };
  els.moodBar.addEventListener("pointerdown", (e) => {
    if (!moodEditable() || e.button !== 0) return;
    e.preventDefault();
    els.moodBar.focus({ preventScroll: true });
    state.moodDrag = { pointerId: e.pointerId, startMood: state.mood };
    try {
      els.moodBar.setPointerCapture(e.pointerId);
    } catch {
      /* ignore */
    }
    els.moodBar.classList.add("is-dragging");
    state.mood = moodFromX(e.clientX);
    renderMood();
  });
  els.moodBar.addEventListener("pointermove", (e) => {
    if (!state.moodDrag || e.pointerId !== state.moodDrag.pointerId) return;
    state.mood = moodFromX(e.clientX);
    renderMood();
  });
  const endMoodDrag = (e) => {
    const drag = state.moodDrag;
    if (!drag || (e && e.pointerId !== undefined && e.pointerId !== drag.pointerId)) return;
    state.moodDrag = null;
    els.moodBar.classList.remove("is-dragging");
    try {
      if (els.moodBar.hasPointerCapture && els.moodBar.hasPointerCapture(drag.pointerId)) els.moodBar.releasePointerCapture(drag.pointerId);
    } catch {
      /* ignore */
    }
    if (state.mood !== drag.startMood) markDiaryDirty();
  };
  els.moodBar.addEventListener("pointerup", endMoodDrag);
  els.moodBar.addEventListener("pointercancel", endMoodDrag);
  els.moodBar.addEventListener("keydown", (e) => {
    if (!moodEditable()) return;
    let next = state.mood;
    if (e.key === "ArrowLeft" || e.key === "ArrowDown") next -= 5;
    else if (e.key === "ArrowRight" || e.key === "ArrowUp") next += 5;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = 100;
    else if (e.key === "PageDown") next -= 15;
    else if (e.key === "PageUp") next += 15;
    else return;
    e.preventDefault();
    next = clamp(next, 0, 100);
    if (next !== state.mood) {
      state.mood = next;
      renderMood();
      markDiaryDirty();
    }
  });

  // 日记正文
  els.diaryBody.addEventListener("input", () => {
    if (!state.isEditing) return;
    updateDiaryCountDisplay();
    updatePlaceholderVisibility();
    markDiaryDirty();
  });
  els.diaryBody.addEventListener("paste", (e) => {
    if (!state.isEditing) {
      e.preventDefault();
      return;
    }
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData)?.getData("text/plain") || "";
    if (!text) return;
    let inserted = false;
    try {
      inserted = document.execCommand("insertText", false, text);
    } catch {
      inserted = false;
    }
    if (!inserted) {
      const sel = window.getSelection();
      if (sel.rangeCount) {
        const range = sel.getRangeAt(0);
        range.deleteContents();
        const node = document.createTextNode(text);
        range.insertNode(node);
        range.setStartAfter(node);
        range.collapse(true);
        sel.removeAllRanges();
        sel.addRange(range);
      }
      markDiaryDirty();
    }
  });
  els.diaryBody.addEventListener("keydown", (e) => {
    // 保留默认的回车与输入行为；仅阻止会破坏内容的富文本快捷键
    if ((e.ctrlKey || e.metaKey) && ["b", "i", "u"].includes(e.key.toLowerCase())) {
      e.preventDefault();
    }
  });
  els.diaryBody.addEventListener("drop", async (e) => {
    const files = e.dataTransfer?.files;
    if (!files || !files.length) return;
    e.preventDefault();
    if (!state.isEditing) {
      showToast("请先点击「编辑」，再把文件拖进日记", "info");
      return;
    }
    for (const file of Array.from(files)) {
      await handleInsertAttachment(file, "file", "文件");
    }
  });
  els.diaryBody.addEventListener("dragover", (e) => {
    if (e.dataTransfer?.types?.includes?.("Files")) e.preventDefault();
  });
  els.diaryBody.addEventListener("click", (e) => {
    const removeBtn = e.target.closest(".embed-remove");
    if (removeBtn) {
      if (!state.isEditing) return;
      const embed = removeBtn.closest(".embed");
      if (!embed) return;
      e.preventDefault();
      e.stopPropagation();
      embed.remove();
      updateDiaryCountDisplay();
      updatePlaceholderVisibility();
      markDiaryDirty();
      els.diaryBody.focus({ preventScroll: true });
      placeCaretAtEnd(els.diaryBody);
      return;
    }
    const fileBtn = e.target.closest(".file-open");
    if (fileBtn) {
      e.preventDefault();
      const embed = fileBtn.closest(".diary-file");
      if (embed) openAttachmentWithSystem(embed.dataset.stored || "");
      return;
    }
    const img = e.target.closest(".diary-image img");
    if (img) {
      e.preventDefault();
      openLightbox(img.getAttribute("src"), img.getAttribute("alt") || "");
    }
  });
  document.addEventListener("selectionchange", () => {
    if (!state.isEditing || state.selectedDate > state.today) return;
    const sel = window.getSelection();
    if (!sel || !sel.rangeCount) return;
    const range = sel.getRangeAt(0);
    if (rangeInsideBody(range, els.diaryBody)) {
      try {
        state.savedRange = range.cloneRange();
      } catch {
        /* ignore */
      }
    }
  });

  // 插入工具
  els.insertTools.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-insert]");
    if (!chip) return;
    if (!state.isEditing || state.selectedDate > state.today) {
      showToast("请先点击右上角的「编辑」，再插入文件", "info");
      return;
    }
    if (state.uploadingAttachment) return;
    const input = $(`#insert-${chip.dataset.insert}-input`);
    if (input) input.click();
  });

  // 句签
  els.editQuoteBtn.addEventListener("click", openQuoteEditor);
  els.quoteSaveBtn.addEventListener("click", saveQuote);
  els.quoteCancelBtn.addEventListener("click", closeQuoteEditor);
  els.quoteInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      saveQuote();
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      closeQuoteEditor();
    }
  });

  // 侧栏新增
  els.addNoteBtn.addEventListener("click", () => openNoteModal(null));
  els.addSectionBtn.addEventListener("click", () => openSectionModal());

  // 弹窗关闭
  els.lightbox.addEventListener("mousedown", (e) => {
    if (e.target === els.lightbox) closeLightbox();
  });
  els.lightboxClose.addEventListener("click", closeLightbox);

  // 设置抽屉
  els.settingsOverlay.addEventListener("mousedown", (e) => {
    if (e.target === els.settingsOverlay) closeSettings();
  });
  els.closeSettingsBtn.addEventListener("click", closeSettings);
  els.usernameInput.addEventListener("input", () => {
    updateUsernameCount();
    els.usernameHint.textContent = "最多 20 个字符";
    els.usernameHint.classList.remove("is-error");
  });
  els.usernameInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      saveUsername();
    }
  });
  els.saveNameBtn.addEventListener("click", saveUsername);
  els.uploadAvatarBtn.addEventListener("click", () => els.avatarInput.click());
  els.avatarInput.addEventListener("change", async () => {
    const file = els.avatarInput.files && els.avatarInput.files[0];
    els.avatarInput.value = "";
    if (file) await uploadAvatar(file);
  });
  els.resetAvatarBtn.addEventListener("click", resetAvatar);
  els.themeOptions.addEventListener("click", (e) => {
    const tile = e.target.closest("[data-theme-choice]");
    if (!tile) return;
    chooseTheme(tile.dataset.themeChoice);
  });
  const pickBg = () => els.bgInput.click();
  els.changeBgBtn.addEventListener("click", pickBg);
  els.bgInput.addEventListener("change", async () => {
    const file = els.bgInput.files && els.bgInput.files[0];
    els.bgInput.value = "";
    if (file) await uploadBackground(file);
  });
  els.removeBgBtn.addEventListener("click", removeBackground);
  [els.exportStartInput, els.exportEndInput].forEach((input) => {
    if (!input) return;
    input.min = minDate();
    input.max = maxDate();
    const onRangeChanged = () => {
      els.exportWordHint.textContent = EXPORT_HINT_DEFAULT;
      els.exportWordHint.classList.remove("is-error");
      updateExportSummary();
    };
    input.addEventListener("input", onRangeChanged);
    input.addEventListener("change", onRangeChanged);
  });
  if (els.exportPresets) {
    els.exportPresets.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-export-preset]");
      if (btn) applyExportPreset(btn.dataset.exportPreset);
    });
  }
  if (els.exportAudioToggle) {
    els.exportAudioToggle.addEventListener("change", () => {
      els.exportWordHint.textContent = EXPORT_HINT_DEFAULT;
      els.exportWordHint.classList.remove("is-error");
      updateExportSummary();
    });
  }
  els.exportWordBtn.addEventListener("click", exportDiariesToWord);
  els.traySwitch.addEventListener("click", () => toggleSystemSetting("tray"));
  els.autoStartSwitch.addEventListener("click", () => toggleSystemSetting("autoStart"));
  els.quitAppBtn.addEventListener("click", quitDesktopApp);
  els.refreshStorageBtn.addEventListener("click", async () => {
    setBusy(els.refreshStorageBtn, true, "统计中");
    state.storageBusy = false;
    try {
      const res = await api.get("/api/storage");
      state.storage = res.storage;
      renderStorage();
    } catch (err) {
      showToast(err.message || "重新统计失败", "error");
    } finally {
      setBusy(els.refreshStorageBtn, false);
    }
  });
  els.openFolderBtn.addEventListener("click", async () => {
    try {
      await api.post("/api/storage/open-folder", {});
    } catch (err) {
      showToast(err.message || "无法打开存储文件夹", "error");
    }
  });
  els.storagePath.addEventListener("click", async () => {
    const path = state.storage?.path;
    if (!path) return;
    try {
      await navigator.clipboard.writeText(path);
      showToast("存储路径已复制", "success", 1600);
    } catch {
      showToast("复制失败，可以手动选中路径复制", "info", 2000);
    }
  });
  els.storagePath.title = "点击复制路径";
  els.toggleRelocateBtn.addEventListener("click", () => {
    const willShow = els.relocatePanel.hidden;
    els.relocatePanel.hidden = !willShow;
    setRelocateMessage("", false);
    if (willShow) {
      els.relocateInput.value = "";
      els.relocateInput.focus();
    }
  });
  els.cancelRelocateBtn.addEventListener("click", () => {
    els.relocatePanel.hidden = true;
    setRelocateMessage("", false);
    setBusy(els.confirmRelocateBtn, false);
  });
  els.browseFolderBtn.addEventListener("click", browseFolder);
  els.confirmRelocateBtn.addEventListener("click", () => {
    if (!els.confirmRelocateBtn.classList.contains("is-busy")) doRelocate(null);
  });
  els.relocateInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      if (!els.confirmRelocateBtn.classList.contains("is-busy")) doRelocate(null);
    }
  });

  // 弹窗内的键盘事件与全局键盘
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!els.lightbox.hidden) {
        e.preventDefault();
        closeLightbox();
        return;
      }
      if (state.modal) {
        e.preventDefault();
        closeModal();
        return;
      }
      if (!els.calMenuPopover.hidden) {
        closeCalMenu();
        els.calMenuBtn.focus();
        return;
      }
      if (state.weatherMenuOpen) {
        closeWeatherMenuState();
        els.weatherBtn.focus();
        return;
      }
      if (state.settingsOpen) {
        e.preventDefault();
        closeSettings();
      }
      return;
    }
    if (e.key === "Tab" && state.modal) trapFocus(e, state.modal.backdrop);
  });
  document.addEventListener("pointerdown", (e) => {
    if (!els.calMenuPopover.hidden && !els.calMenuAnchor.contains(e.target)) closeCalMenu();
    if (state.weatherMenuOpen && !e.target.closest(".weather-wrap")) closeWeatherMenuState();
  });
  document.addEventListener("click", (e) => {
    if (!els.calMenuPopover.hidden && !els.calMenuAnchor.contains(e.target)) closeCalMenu();
  });
}

// 便签栏的点击、拖拽与板块拖拽使用事件委托
function bindDynamicInputs() {
  insertInputsInit();
  els.notesBoards.addEventListener("click", (e) => {
    const actBtn = e.target.closest("[data-action]");
    if (!actBtn) return;
    const action = actBtn.dataset.action;
    const noteEl = actBtn.closest(".note-card");
    const todoEl = actBtn.closest(".todo-item");
    if (action === "edit-section") openSectionModal(actBtn.dataset.sectionId);
    else if (action === "delete-section") requestDeleteSection(actBtn.dataset.sectionId);
    else if (action === "edit-note" && noteEl) openNoteModal(noteEl.dataset.noteId);
    else if (action === "delete-note" && noteEl) requestDeleteNote(noteEl.dataset.noteId);
    else if (action === "toggle-event" && todoEl) toggleEventDone(todoEl.dataset.eventId);
    else if (action === "delete-event" && todoEl) requestDeleteEvent(todoEl.dataset.eventId);
    else if (action === "edit-event" && todoEl) openEventModal(todoEl.dataset.eventId);
  });
  els.notesBoards.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== " ") return;
    const card = e.target.closest(".note-card");
    if (card && e.target === card) {
      e.preventDefault();
      openNoteModal(card.dataset.noteId);
    }
  });
  els.notesBoards.addEventListener("pointerdown", (e) => {
    const handle = e.target.closest("[data-board-handle]");
    if (handle) {
      startBoardDrag(e, handle);
      return;
    }
    const card = e.target.closest(".note-card");
    if (card) startNoteDrag(e, card);
  });
}

// 模块加载后启动
boot();
