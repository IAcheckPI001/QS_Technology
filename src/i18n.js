import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en.json";
import vi from "./locales/vi.json";

export const SUPPORTED_LANGUAGES = ["vi", "en"];

/** Ngôn ngữ hỗ trợ đầu tiên trong các ứng viên ("vi-VN" → "vi"); không có thì tiếng Anh. */
export function pickLanguage(...candidates) {
  for (const candidate of candidates) {
    const base = String(candidate || "").trim().toLowerCase().split(/[-_]/)[0];
    if (SUPPORTED_LANGUAGES.includes(base)) return base;
  }
  return "en";
}

// Lựa chọn đã lưu của người dùng → ngôn ngữ của trang chứa widget (<html lang>) → trình duyệt.
// Trang nhúng có thể truyền `lang` cho ChatbotWidget để ghi đè.
const pageLanguage = typeof document !== "undefined" ? document.documentElement.lang : "";
const browserLanguage = typeof navigator !== "undefined" ? navigator.language : "";

i18n
  .use(initReactI18next)
  .init({
    resources: { en: { translation: en }, vi: { translation: vi } },
    lng: pickLanguage(localStorage.getItem("language"), pageLanguage, browserLanguage),
    fallbackLng: "en",
    interpolation: { escapeValue: false },
  });

export default i18n;
