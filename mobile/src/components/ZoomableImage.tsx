// The case image: a preview that opens full screen, where it can be zoomed and moved with two fingers,
// a double tap, or the + and − buttons (which also work in the web preview).
import { useState } from "react";
import { Image, Modal, Pressable, StyleSheet, View } from "react-native";
import {
  GestureDetector,
  GestureHandlerRootView,
  usePanGesture,
  usePinchGesture,
  useSimultaneousGestures,
  useTapGesture,
} from "react-native-gesture-handler";
import Animated, { useAnimatedStyle, useSharedValue, withTiming } from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useI18n } from "../lib/i18n";
import { colors, radius, space } from "../lib/theme";
import { Icon, Muted, Txt } from "./ui";

export type ImageSource = { uri: string; headers?: Record<string, string> };

const MIN = 1;
const MAX = 6;

function clamp(value: number, min: number, max: number) {
  "worklet";
  return Math.min(max, Math.max(min, value));
}

export function ZoomableImage({ source, alt }: { source: ImageSource; alt: string }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  return (
    <View style={{ gap: space.xs }}>
      <Pressable
        accessibilityRole="imagebutton"
        accessibilityLabel={`${alt}. ${t("zoom.in")}`}
        onPress={() => setOpen(true)}
        style={styles.preview}
        testID="case-image"
      >
        <Image source={source} style={styles.previewImage} resizeMode="contain" accessibilityLabel={alt} />
        <View style={styles.zoomBadge}>
          <Icon name="zoom-in" size={14} color={colors.white} />
          <Txt size={12} weight="semibold" color={colors.white}>
            {t("zoom.in")}
          </Txt>
        </View>
      </Pressable>
      <Muted>{t("m.zoomHint")}</Muted>
      <Modal visible={open} animationType="fade" onRequestClose={() => setOpen(false)} statusBarTranslucent>
        <Viewer source={source} alt={alt} onClose={() => setOpen(false)} />
      </Modal>
    </View>
  );
}

function Viewer({ source, alt, onClose }: { source: ImageSource; alt: string; onClose: () => void }) {
  const { t } = useI18n();
  const insets = useSafeAreaInsets();
  const scale = useSharedValue(1);
  const savedScale = useSharedValue(1);
  const x = useSharedValue(0);
  const y = useSharedValue(0);
  const savedX = useSharedValue(0);
  const savedY = useSharedValue(0);

  const pinch = usePinchGesture({
    onUpdate: (e) => {
      "worklet";
      scale.value = clamp(savedScale.value * e.scale, MIN, MAX);
    },
    onDeactivate: () => {
      "worklet";
      savedScale.value = scale.value;
    },
  });
  const pan = usePanGesture({
    onUpdate: (e) => {
      "worklet";
      x.value = savedX.value + e.translationX;
      y.value = savedY.value + e.translationY;
    },
    onDeactivate: () => {
      "worklet";
      savedX.value = x.value;
      savedY.value = y.value;
    },
  });
  const doubleTap = useTapGesture({
    numberOfTaps: 2,
    onActivate: () => {
      "worklet";
      const next = scale.value > 1.5 ? 1 : 2.5;
      scale.value = withTiming(next);
      savedScale.value = next;
      if (next === 1) {
        x.value = withTiming(0);
        y.value = withTiming(0);
        savedX.value = 0;
        savedY.value = 0;
      }
    },
  });
  const gesture = useSimultaneousGestures(pinch, pan, doubleTap);

  const animated = useAnimatedStyle(() => ({
    transform: [{ translateX: x.value }, { translateY: y.value }, { scale: scale.value }],
  }));

  // Plain JS (not worklets): use set() and get(), which the React Compiler understands.
  function zoomBy(factor: number) {
    const next = clamp(savedScale.get() * factor, MIN, MAX);
    scale.set(withTiming(next));
    savedScale.set(next);
    if (next === 1) reset();
  }
  function reset() {
    scale.set(withTiming(1));
    savedScale.set(1);
    x.set(withTiming(0));
    y.set(withTiming(0));
    savedX.set(0);
    savedY.set(0);
  }

  const tool = (icon: "plus" | "minus" | "maximize" | "x", label: string, onPress: () => void) => (
    <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress} style={styles.tool} hitSlop={6}>
      <Icon name={icon} size={20} color={colors.white} />
    </Pressable>
  );

  return (
    <GestureHandlerRootView style={styles.viewer}>
      <GestureDetector gesture={gesture}>
        <Animated.View style={[StyleSheet.absoluteFill, animated]}>
          <Image source={source} style={StyleSheet.absoluteFill} resizeMode="contain" accessibilityLabel={alt} />
        </Animated.View>
      </GestureDetector>
      <View style={[styles.toolbar, { top: insets.top + space.sm }]}>
        {tool("x", t("m.close"), onClose)}
        <View style={{ flex: 1 }} />
        {tool("minus", t("zoom.out"), () => zoomBy(1 / 1.5))}
        {tool("maximize", t("zoom.reset"), reset)}
        {tool("plus", t("zoom.in"), () => zoomBy(1.5))}
      </View>
    </GestureHandlerRootView>
  );
}

const styles = StyleSheet.create({
  preview: {
    backgroundColor: "#000",
    borderRadius: radius,
    overflow: "hidden",
    aspectRatio: 4 / 3,
    width: "100%",
  },
  previewImage: { width: "100%", height: "100%" },
  zoomBadge: {
    position: "absolute",
    bottom: 8,
    end: 8,
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    backgroundColor: "rgba(15,23,42,0.75)",
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 999,
  },
  viewer: { flex: 1, backgroundColor: "#000" },
  toolbar: {
    position: "absolute",
    left: space.md,
    right: space.md,
    flexDirection: "row",
    gap: space.sm,
  },
  tool: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: "rgba(15,23,42,0.7)",
    alignItems: "center",
    justifyContent: "center",
  },
});
