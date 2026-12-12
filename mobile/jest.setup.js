/* global jest */
// The secure store is native-only: keep values in memory under test.
jest.mock("expo-secure-store", () => {
  const values = new Map();
  return {
    getItemAsync: jest.fn(async (k) => values.get(k) ?? null),
    setItemAsync: jest.fn(async (k, v) => void values.set(k, v)),
    deleteItemAsync: jest.fn(async (k) => void values.delete(k)),
  };
});
jest.mock("expo-localization", () => ({ getLocales: () => [{ languageCode: "en" }] }));
jest.mock("react-native-safe-area-context", () => require("react-native-safe-area-context/jest/mock").default);
// The zoom viewer's animation runs on the UI thread, which tests do not have: a plain stand-in.
jest.mock("react-native-reanimated", () => {
  const { View } = require("react-native");
  return {
    __esModule: true,
    default: { View, createAnimatedComponent: (c) => c },
    createAnimatedComponent: (c) => c,
    useSharedValue: (value) => {
      const sv = { value, get: () => sv.value, set: (v) => void (sv.value = typeof v === "function" ? v(sv.value) : v) };
      return sv;
    },
    useAnimatedStyle: (fn) => fn(),
    withTiming: (value) => value,
  };
});
require("react-native-gesture-handler/jestSetup");
