// 日期、字数、格式化等纯函数工具
export const pad2 = (n) => String(n).padStart(2, "0");

export function localTodayISO() {
  const d = new Date();
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

export function parseISO(iso) {
  const [y, m, d] = String(iso).split("-").map(Number);
  return new Date(y, (m || 1) - 1, d || 1, 12, 0, 0, 0);
}

export function toISO(dateObj) {
  return `${dateObj.getFullYear()}-${pad2(dateObj.getMonth() + 1)}-${pad2(dateObj.getDate())}`;
}

export function addDaysISO(iso, n) {
  const d = parseISO(iso);
  d.setDate(d.getDate() + n);
  return toISO(d);
}

export function addMonthsISO(iso, n) {
  const d = parseISO(iso);
  const day = d.getDate();
  d.setDate(1);
  d.setMonth(d.getMonth() + n);
  const daysInTarget = new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
  d.setDate(Math.min(day, daysInTarget));
  return toISO(d);
}

// 纯日历日差（按 UTC 计算，避免夏令时影响）
export function diffDays(fromISO, toISOStr) {
  const [y1, m1, d1] = fromISO.split("-").map(Number);
  const [y2, m2, d2] = toISOStr.split("-").map(Number);
  return Math.round((Date.UTC(y2, m2 - 1, d2) - Date.UTC(y1, m1 - 1, d1)) / 86400000);
}

export const WEEKDAYS_CN = ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"];
export const WEEKDAYS_SHORT = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];

export function weekdayCN(iso) {
  return WEEKDAYS_CN[parseISO(iso).getDay()];
}

export function formatMD(iso) {
  const [, m, d] = iso.split("-").map(Number);
  return `${m}月${d}日`;
}

export function formatYMD(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return `${y}年${m}月${d}日`;
}

export function formatYMDText(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return `${y}年${m}月${d}日`;
}

export function relativeDayLabel(iso, today) {
  const delta = diffDays(today, iso);
  if (delta === 0) return "今天";
  if (delta === 1) return "明天";
  if (delta === 2) return "后天";
  if (delta === -1) return "昨天";
  if (delta === -2) return "前天";
  if (delta > 0) return `还有 ${delta} 天`;
  return `已过去 ${-delta} 天`;
}

export function monthGrid(year, monthIndex) {
  const first = new Date(year, monthIndex, 1, 12);
  const offset = (first.getDay() + 6) % 7; // 周一为一周的开始
  const start = new Date(year, monthIndex, 1 - offset, 12);
  return Array.from({ length: 42 }, (_, i) => {
    const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i, 12);
    return toISO(d);
  });
}

export function weekDays(iso) {
  const d = parseISO(iso);
  const offset = (d.getDay() + 6) % 7;
  const monday = new Date(d.getFullYear(), d.getMonth(), d.getDate() - offset, 12);
  return Array.from({ length: 7 }, (_, i) => {
    const x = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i, 12);
    return toISO(x);
  });
}

export function isEditableDate(iso, today) {
  return iso <= today;
}

export function formatClock(dateObj) {
  return `${pad2(dateObj.getHours())}:${pad2(dateObj.getMinutes())}:${pad2(dateObj.getSeconds())}`;
}

export function formatMinute(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
}

export function formatEditedLabel(iso, selectedISO, today) {
  if (!iso) return "尚未落笔";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "尚未落笔";
  const dateISO = toISO(d);
  const hm = `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
  if (dateISO === selectedISO) return `最后编辑于 ${hm}`;
  if (dateISO.slice(0, 4) === String(d.getFullYear()) && dateISO.slice(0, 4) === selectedISO.slice(0, 4)) {
    return `最后编辑于 ${d.getMonth() + 1}月${d.getDate()}日 ${hm}`;
  }
  return `最后编辑于 ${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 ${hm}`;
}

export function wordCount(text) {
  return (text || "").replace(/[\s\u200b\u200c\u200d\ufeff]/g, "").length;
}

export function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let value = n / 1024;
  let idx = 0;
  while (value >= 1024 && idx < units.length - 1) {
    value /= 1024;
    idx += 1;
  }
  return `${value.toFixed(value >= 100 ? 0 : value >= 10 ? 1 : 2)} ${units[idx]}`;
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function debounce(fn, wait = 200) {
  let timer = null;
  const wrapped = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
  wrapped.cancel = () => clearTimeout(timer);
  wrapped.flush = (...args) => {
    clearTimeout(timer);
    fn(...args);
  };
  return wrapped;
}

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function uid() {
  if (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  return `id-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function hashString(str) {
  let hash = 0;
  for (let i = 0; i < str.length; i += 1) {
    hash = (hash * 31 + str.charCodeAt(i)) | 0;
  }
  return Math.abs(hash);
}

export function getFileExt(filename) {
  const raw = String(filename || "");
  const idx = raw.lastIndexOf(".");
  return idx >= 0 ? raw.slice(idx + 1).toUpperCase().slice(0, 4) : "FILE";
}

export function truncate(text, max = 20) {
  const chars = Array.from(String(text || ""));
  return chars.length > max ? `${chars.slice(0, max).join("")}…` : chars.join("");
}
