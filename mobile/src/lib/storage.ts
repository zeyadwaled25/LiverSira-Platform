// Small values kept between launches: the sign-in token (in the phone's secure store) and the language.
// The web preview (`npm run web`) has no secure store, so it uses localStorage.
import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";

const web = Platform.OS === "web";

export const storage = {
  async get(key: string): Promise<string | null> {
    if (web) return typeof localStorage === "undefined" ? null : localStorage.getItem(key);
    return SecureStore.getItemAsync(key);
  },
  async set(key: string, value: string): Promise<void> {
    if (web) localStorage.setItem(key, value);
    else await SecureStore.setItemAsync(key, value);
  },
  async remove(key: string): Promise<void> {
    if (web) localStorage.removeItem(key);
    else await SecureStore.deleteItemAsync(key);
  },
};

export const TOKEN_KEY = "liversira.token";
export const LANG_KEY = "liversira.lang";
