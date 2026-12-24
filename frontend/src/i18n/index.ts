import i18n from "i18next";
import LanguageDetector from "i18next-browser-languagedetector";
import { initReactI18next } from "react-i18next";
import ar from "./ar.json";
import en from "./en.json";
import fr from "./fr.json";

// Latin digits in Arabic, as commonly written in Morocco.
export const LANGUAGES = [
  { code: "fr", label: "Français", dir: "ltr", locale: "fr-FR" },
  { code: "en", label: "English", dir: "ltr", locale: "en-GB" },
  { code: "ar", label: "العربية", dir: "rtl", locale: "ar-MA-u-nu-latn" },
] as const;

export const currentLanguage = () => LANGUAGES.find((l) => l.code === i18n.resolvedLanguage) ?? LANGUAGES[0];

function syncDocument() {
  const { code, dir } = currentLanguage();
  document.documentElement.lang = code;
  document.documentElement.dir = dir;
}

i18n.on("languageChanged", syncDocument);
void i18n.use(LanguageDetector).use(initReactI18next).init({
  resources: { fr: { translation: fr }, en: { translation: en }, ar: { translation: ar } },
  supportedLngs: LANGUAGES.map((l) => l.code),
  nonExplicitSupportedLngs: true,
  fallbackLng: "fr",
  interpolation: { escapeValue: false },          // React already escapes
  detection: { order: ["localStorage", "navigator"], lookupLocalStorage: "sentinelle.language", caches: ["localStorage"] },
});

export default i18n;
