// 一套统一的线性图标，全部内联 SVG，不依赖外部字体或网络资源。
const P = {
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  more: '<circle cx="12" cy="5.5" r="1.25" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.25" fill="currentColor" stroke="none"/><circle cx="12" cy="18.5" r="1.25" fill="currentColor" stroke="none"/>',
  chevronLeft: '<path d="M14.5 6l-6 6 6 6"/>',
  chevronRight: '<path d="M9.5 6l6 6-6 6"/>',
  chevronDown: '<path d="M6 9.5l6 6 6-6"/>',
  arrowRight: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  search: '<circle cx="11" cy="11" r="6.3"/><path d="M15.8 15.8L20 20"/>',
  jump: '<rect x="4" y="5.5" width="16" height="14.5" rx="3"/><path d="M8 3.5v4M16 3.5v4M4 10h16"/><path d="M12 13v4M10 15l2 2 2-2"/>',
  calculator: '<rect x="5" y="3.5" width="14" height="17" rx="3"/><path d="M8.5 7.5h7M8.5 12h.01M12 12h.01M15.5 12h.01M8.5 15.3h.01M12 15.3h.01M15.5 15.3h.01M8.5 17.8h3.5"/>',
  settings: '<circle cx="12" cy="12" r="3.1"/><path d="M19.4 15a1.6 1.6 0 0 0 .32 1.77l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.6 1.6 0 0 0-1.77-.32 1.6 1.6 0 0 0-.97 1.47V21a2 2 0 1 1-4 0v-.1a1.6 1.6 0 0 0-1.05-1.47 1.6 1.6 0 0 0-1.77.32l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.6 1.6 0 0 0 .32-1.77 1.6 1.6 0 0 0-1.47-.97H3a2 2 0 1 1 0-4h.1a1.6 1.6 0 0 0 1.47-1.05 1.6 1.6 0 0 0-.32-1.77l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.6 1.6 0 0 0 1.77.32h.08A1.6 1.6 0 0 0 9.9 3.1V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 .97 1.47 1.6 1.6 0 0 0 1.77-.32l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.6 1.6 0 0 0-.32 1.77v.08a1.6 1.6 0 0 0 1.47.97H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1.1Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.8v2.1M12 19.1v2.1M4.8 4.8l1.5 1.5M17.7 17.7l1.5 1.5M2.8 12h2.1M19.1 12h2.1M4.8 19.2l1.5-1.5M17.7 6.3l1.5-1.5"/>',
  moon: '<path d="M20.2 14.3A8.5 8.5 0 0 1 9.7 3.8a8.6 8.6 0 1 0 10.5 10.5Z"/>',
  edit: '<path d="M4 20l4.2-1 10.4-10.4a2.1 2.1 0 0 0-3-3L5.2 16 4 20Z"/><path d="M13.8 7.4l3 3"/>',
  pen: '<path d="M4 20l3.6-.9L19.3 7.4a2.2 2.2 0 0 0-3.1-3.1L4.5 16 4 20Z"/><path d="M14.4 6.2l3.1 3.1M12.3 19.5H20"/>',
  check: '<path d="M5 12.5l4.3 4.3L19 7"/>',
  trash: '<path d="M4 7h16M9.5 7V4.5h5V7M6.5 7l.9 12.2a1.8 1.8 0 0 0 1.8 1.8h5.6a1.8 1.8 0 0 0 1.8-1.8L17.5 7M10 11v6M14 11v6"/>',
  grip: '<circle cx="9" cy="6" r="1.3" fill="currentColor" stroke="none"/><circle cx="15" cy="6" r="1.3" fill="currentColor" stroke="none"/><circle cx="9" cy="12" r="1.3" fill="currentColor" stroke="none"/><circle cx="15" cy="12" r="1.3" fill="currentColor" stroke="none"/><circle cx="9" cy="18" r="1.3" fill="currentColor" stroke="none"/><circle cx="15" cy="18" r="1.3" fill="currentColor" stroke="none"/>',
  image: '<rect x="3.5" y="4.5" width="17" height="15" rx="3"/><circle cx="8.8" cy="9.5" r="1.6"/><path d="M4 17l4.6-4.2 3.4 3 2.8-2.4L20 17.5"/>',
  audio: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M8.5 21h7"/>',
  wave: '<path d="M3 12h2M7 8v8M11 5v14M15 9v6M19 11v2M22 12h-1"/>',
  file: '<path d="M6 3.5h7.5L19 9v10.2a1.8 1.8 0 0 1-1.8 1.8H6a1.8 1.8 0 0 1-1.8-1.8V5.3A1.8 1.8 0 0 1 6 3.5Z"/><path d="M13.2 3.7V9h5.4"/>',
  folder: '<path d="M3.5 7.5a2 2 0 0 1 2-2h4.2l2 2.3h6.8a2 2 0 0 1 2 2v7.7a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2V7.5Z"/>',
  upload: '<path d="M12 16V4M7.5 8.5L12 4l4.5 4.5M4.5 16v2.5a1.8 1.8 0 0 0 1.8 1.8h11.4a1.8 1.8 0 0 0 1.8-1.8V16"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14.6-3.7L4 9M4 4v5h5M4 13a8 8 0 0 0 14.6 3.7L20 15M20 20v-5h-5"/>',
  clock: '<circle cx="12" cy="12" r="8.6"/><path d="M12 7.2V12l3.3 2"/>',
  note: '<path d="M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v8.5L16 19H5a1.5 1.5 0 0 1-1.5-1.5v-11A1.5 1.5 0 0 1 5 4.5Z"/><path d="M15.8 19v-4.5H20M7.5 9h9M7.5 12.5h5"/>',
  book: '<path d="M4 5.5A2 2 0 0 1 6 3.5h5v15H6a2 2 0 0 0-2 2v-15ZM20 5.5a2 2 0 0 0-2-2h-5v15h5a2 2 0 0 1 2 2v-15Z"/>',
  spark: '<path d="M12 3l1.9 5.6L19.5 10l-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.4L12 3ZM18.5 15l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2Z"/>',
  swap: '<path d="M4 8h15M15 4l4 4-4 4M20 16H5M9 12l-4 4 4 4"/>',
  external: '<path d="M14 4h6v6M20 4l-9 9M18 14v4.5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 4 18.5v-11A1.5 1.5 0 0 1 5.5 6H10"/>',
  play: '<path d="M8 5.5v13l10.5-6.5L8 5.5Z" fill="currentColor" stroke="none"/>',
  heart: '<path d="M12 20.2S4 15.4 4 9.5A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 8 2.5c0 5.9-8 10.7-8 10.7Z"/>',
  lock: '<rect x="5" y="10.5" width="14" height="10" rx="2.3"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5M12 14.5v2.5"/>',
  shield: '<path d="M12 3l7.5 3v5.6c0 4.6-3 8.2-7.5 9.9-4.5-1.7-7.5-5.3-7.5-9.9V6L12 3Z"/><path d="M8.8 12.2l2.2 2.2 4.2-4.4"/>',
  quote: '<path d="M9.5 7.2c-3 1-4.8 3.2-4.8 6.2v3.4h4.7v-4.3H6.9c.1-1.4.9-2.3 2.6-3V7.2ZM19 7.2c-3 1-4.8 3.2-4.8 6.2v3.4h4.7v-4.3h-2.5c.1-1.4.9-2.3 2.6-3V7.2Z" fill="currentColor" stroke="none"/>',
  info: '<circle cx="12" cy="12" r="8.6"/><path d="M12 11v5.2M12 7.8h.01"/>',
  star: '<path d="M12 3.8l2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8L12 3.8Z"/>',
  feather: '<path d="M19.8 4.2a6.5 6.5 0 0 0-9.2 0L5 9.8V19h9.2l5.6-5.6a6.5 6.5 0 0 0 0-9.2ZM5 19L15.5 8.5M12 12h5.5M9 15h5.5"/>',
  chevronUp: '<path d="M6 14.5l6-6 6 6"/>',
  circle: '<circle cx="12" cy="12" r="8.5"/>',
  download: '<path d="M12 4v11M7.5 10.8L12 15.3l4.5-4.5M5 19.5h14"/>',
  tray: '<path d="M4 13.5v4A2.5 2.5 0 0 0 6.5 20h11a2.5 2.5 0 0 0 2.5-2.5v-4"/><path d="M4 13.5h5l1.6 2.4h2.8l1.6-2.4h5"/><path d="M12 3.5v8M8.8 8.6L12 11.8l3.2-3.2"/>',
  power: '<path d="M12 3.5v8"/><path d="M7.2 6.4a7.8 7.8 0 1 0 9.6 0"/>',
  quit: '<path d="M10 4.5H6.5A2 2 0 0 0 4.5 6.5v11a2 2 0 0 0 2 2H10"/><path d="M9.5 12h10M15.5 8l4 4-4 4"/>',
  winMin: '<path d="M6 12h12"/>',
  winMax: '<rect x="6" y="6" width="12" height="12" rx="1.2"/>',
  winRestore: '<rect x="5.5" y="8" width="10.5" height="10.5" rx="1.2"/><path d="M8.5 8V6.8A1.3 1.3 0 0 1 9.8 5.5h7.4a1.3 1.3 0 0 1 1.3 1.3v7.4a1.3 1.3 0 0 1-1.3 1.3h-1.2"/>',
  winClose: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
};

export function icon(name, size = 18, strokeWidth = 1.7) {
  const paths = P[name] || P.circle;
  return `<svg class="ico ico-${name}" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
}

export const LOGO_SVG = `<svg viewBox="0 0 96 96" width="100%" height="100%" aria-hidden="true">
  <circle cx="48" cy="48" r="44" fill="none" stroke="currentColor" stroke-width="1.6" opacity=".28"/>
  <path d="M60 24a25 25 0 1 0 12 42A22 22 0 0 1 60 24Z" fill="currentColor"/>
  <path d="M32 54c8-4 14-10 18-19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" opacity=".55"/>
  <circle cx="65" cy="30" r="2.4" fill="currentColor"/>
  <circle cx="74" cy="42" r="1.6" fill="currentColor" opacity=".7"/>
</svg>`;

export const LOGO_MARK = `<svg viewBox="0 0 64 64" width="100%" height="100%" aria-hidden="true">
  <rect x="2" y="2" width="60" height="60" rx="18" fill="currentColor" opacity=".1"/>
  <path d="M39 15a17 17 0 1 0 8.6 30A15 15 0 0 1 39 15Z" fill="currentColor"/>
  <circle cx="43" cy="20" r="2" fill="currentColor"/>
  <circle cx="49" cy="28" r="1.3" fill="currentColor" opacity=".65"/>
</svg>`;

export function hydrateIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    const name = el.getAttribute("data-icon");
    if (!name) return;
    if (!el.dataset.iconReady || el.dataset.iconReady !== name) {
      el.innerHTML = icon(name, Number(el.dataset.iconSize) || 18);
      el.dataset.iconReady = name;
    }
  });
}

const CLOUD = '<path d="M7.2 18.2h9.6a4.1 4.1 0 0 0 .5-8.17A6 6 0 0 0 5.7 11.6a3.4 3.4 0 0 0 1.5 6.6Z"/>';
const WEATHER_P = {
  sunny: '<circle cx="12" cy="12" r="4.1"/><path d="M12 2.8v2.2M12 19v2.2M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6M2.8 12H5M19 12h2.2M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6"/>',
  partly: '<path d="M8.6 7.1a4.2 4.2 0 0 1 7.6-1.1"/><path d="M9 3.8V2.5M5.4 5.3l-.9-.9M15.8 4.3l.9-.9"/><path d="M9 18.6h8.4a3.5 3.5 0 0 0 .4-6.97A5.1 5.1 0 0 0 8.1 12.5a3.05 3.05 0 0 0 .9 6.1Z"/>',
  overcast: CLOUD,
  "light-rain": CLOUD + '<path d="M8.5 21v-1.4M12 21v-1.4M15.5 21v-1.4"/>',
  "heavy-rain": CLOUD + '<path d="M6.8 20.7l1.2-1.9M11 21.4l.8-1.2M13.6 20.7l1.2-1.9M17.5 21.4l.8-1.2"/>',
  thunder: CLOUD + '<path d="M12.6 13.8l-2.5 4.1h2.5l-.9 3.8 3.2-4.8h-2.4l.7-3.1Z"/>',
  snow: CLOUD + '<path d="M8 21v-.01M12 22v-.01M16 21v-.01M10 20v-.01M14 20v-.01"/>',
  fog: '<path d="M4 8.5h16M7 12.5h13M4 16.5h12M8.5 20.2h9"/>',
  wind: '<path d="M3 9h10.5a3 3 0 1 0-2.9-3.8M3 13h16a2.8 2.8 0 1 1-2.6 3.8M3 17h6.5"/>',
};

export function weatherIcon(key, size = 18) {
  const paths = WEATHER_P[key] || WEATHER_P.sunny;
  return `<svg class="ico ico-weather" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
}
