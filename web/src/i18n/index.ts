import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import fr from "./fr.json";

// French is the default (NFR-USA-04); Arabic/English can be added as extra resources.
void i18n.use(initReactI18next).init({
  resources: { fr: { translation: fr } },
  lng: "fr",
  fallbackLng: "fr",
  interpolation: { escapeValue: false },
});

export default i18n;
