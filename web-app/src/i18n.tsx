/**
 * Bilingual i18n for HustNav web app.
 *
 * Runtime languages: Vietnamese (default) + English.
 * No automatic translation fallback — all strings are explicit data (Invariant 4).
 */

import {
  createContext,
  useCallback,
  useContext,
  useState,
  type ReactNode,
} from "react";

export type Lang = "vi" | "en";

const translations = {
  vi: {
    // App chrome
    "app.title": "HustNav",
    "app.subtitle": "Bản đồ điều hướng khuôn viên HUST",
    "lang.toggle": "English",

    // Search
    "search.placeholder": "Tìm phòng, tòa nhà, cơ sở…",
    "search.no_results": "Không tìm thấy kết quả",
    "search.hint": "Thử: D9-201, Thư viện, C1",
    "search.building": "Tòa nhà",
    "search.room": "Phòng",
    "search.facility": "Cơ sở vật chất",

    // Route
    "route.calculate": "Tìm đường",
    "route.no_route": "Không tìm thấy tuyến đường",
    "route.distance": "Khoảng cách",
    "route.steps": "Các bước",
    "route.outdoor": "Ngoài trời",
    "route.indoor": "Trong nhà",
    "route.floor": "Tầng",
    "route.clear": "Xóa",
    "route.start_node": "Nút bắt đầu",
    "route.use_gps": "Dùng GPS",

    // Map
    "map.loading": "Đang tải bản đồ…",
    "map.floor_select": "Chọn tầng",

    // Detail panel
    "detail.building": "Tòa nhà",
    "detail.room": "Phòng",
    "detail.facility": "Tiện ích",
    "detail.floors": "Các tầng",
    "detail.type": "Loại",
    "detail.capacity": "Sức chứa",
    "detail.go_here": "Đi đến đây",

    // Errors
    "error.api": "Lỗi kết nối. Vui lòng thử lại.",
    "error.generic": "Đã có lỗi xảy ra.",
  },
  en: {
    "app.title": "HustNav",
    "app.subtitle": "HUST Campus Navigation Map",
    "lang.toggle": "Tiếng Việt",

    "search.placeholder": "Search rooms, buildings, facilities…",
    "search.no_results": "No results found",
    "search.hint": "Try: D9-201, Library, C1",
    "search.building": "Building",
    "search.room": "Room",
    "search.facility": "Facility",

    "route.calculate": "Get Directions",
    "route.no_route": "No route found",
    "route.distance": "Distance",
    "route.steps": "Steps",
    "route.outdoor": "Outdoor",
    "route.indoor": "Indoor",
    "route.floor": "Floor",
    "route.clear": "Clear",
    "route.start_node": "Start node",
    "route.use_gps": "Use GPS",

    "map.loading": "Loading map…",
    "map.floor_select": "Select floor",

    "detail.building": "Building",
    "detail.room": "Room",
    "detail.facility": "Facility",
    "detail.floors": "Floors",
    "detail.type": "Type",
    "detail.capacity": "Capacity",
    "detail.go_here": "Go here",

    "error.api": "Connection error. Please try again.",
    "error.generic": "Something went wrong.",
  },
} as const;

export type TranslationKey = keyof (typeof translations)["vi"];

interface I18nContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  toggleLang: () => void;
  t: (key: TranslationKey) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    try {
      const stored =
        typeof window !== "undefined"
          ? window.localStorage.getItem("hustnav-lang")
          : null;
      return stored === "en" ? "en" : "vi";
    } catch {
      return "vi";
    }
  });

  const setLang = useCallback((newLang: Lang) => {
    setLangState(newLang);
    try {
      if (typeof window !== "undefined") {
        window.localStorage.setItem("hustnav-lang", newLang);
        document.documentElement.lang = newLang;
      }
    } catch {
      /* SSR / test env */
    }
  }, []);

  const toggleLang = useCallback(() => {
    setLang(lang === "vi" ? "en" : "vi");
  }, [lang, setLang]);

  const t = useCallback(
    (key: TranslationKey): string => {
      return translations[lang][key] ?? key;
    },
    [lang],
  );

  return (
    <I18nContext.Provider value={{ lang, setLang, toggleLang, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}

/**
 * Pick the correct bilingual label from a record.
 * Falls back to the other language if the preferred one is null/empty.
 */
export function pickLabel(
  lang: Lang,
  vi: string | null | undefined,
  en: string | null | undefined,
  fallback = "",
): string {
  if (lang === "vi") return vi || en || fallback;
  return en || vi || fallback;
}
