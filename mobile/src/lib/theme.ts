// The web app's design foundations (frontend/src/styles.css): a calm, neutral clinical UI. Blue only for
// actions, amber only for things to review. No red or green anywhere: the app never signals "cancer"
// or "safe".
export const colors = {
  text: "#0f172a",
  text2: "#475569",
  action: "#1d4ed8",
  actionDark: "#1e40af",
  actionSoft: "#eff6ff",
  border: "#e2e8f0",
  bg: "#f8fafc",
  card: "#ffffff",
  flagBg: "#fef3c7",
  flagText: "#78350f",
  flagBorder: "#fcd34d",
  disclaimerBg: "#fffbeb",
  infoBg: "#f1f5f9",
  infoText: "#334155",
  evidence: "#fde68a",
  disabledBg: "#e2e8f0",
  disabledText: "#475569",
  white: "#ffffff",
};

export const radius = 12;
export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24 };

export type Weight = "regular" | "medium" | "semibold" | "bold";

/** Custom fonts pick their weight by family name: Inter for English, IBM Plex Sans Arabic for Arabic. */
export const fonts: Record<"en" | "ar", Record<Weight, string>> = {
  en: {
    regular: "Inter_400Regular",
    medium: "Inter_500Medium",
    semibold: "Inter_600SemiBold",
    bold: "Inter_700Bold",
  },
  ar: {
    regular: "IBMPlexSansArabic_400Regular",
    medium: "IBMPlexSansArabic_500Medium",
    semibold: "IBMPlexSansArabic_600SemiBold",
    bold: "IBMPlexSansArabic_700Bold",
  },
};
