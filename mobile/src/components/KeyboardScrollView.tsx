import { useEffect, useRef, type ReactNode } from "react";
import { Platform, ScrollView, TextInput, type ScrollViewInstance, type ScrollViewProps } from "react-native";
import { useKeyboardHeight } from "../lib/useKeyboardHeight";

/** Room kept below the field being typed in, so the next field or button shows too. */
const BELOW_FIELD = 96;

/**
 * A scrolling screen whose fields stay above the keyboard. On iOS the scroll view does it itself
 * (automaticallyAdjustKeyboardInsets). On Android the content gets the keyboard's height as extra room
 * at the bottom, and the field being typed in is scrolled into view.
 */
export function KeyboardScrollView({ children, contentContainerStyle, ...rest }: ScrollViewProps & { children: ReactNode }) {
  const ref = useRef<ScrollViewInstance>(null);
  const keyboard = useKeyboardHeight();
  const android = Platform.OS === "android";

  useEffect(() => {
    if (!android || keyboard === 0) return;
    const field = TextInput.State.currentlyFocusedInput();
    if (!field) return;
    // After the extra room is laid out.
    const frame = requestAnimationFrame(() =>
      ref.current?.scrollResponderScrollNativeHandleToKeyboard(field, BELOW_FIELD, true),
    );
    return () => cancelAnimationFrame(frame);
  }, [android, keyboard]);

  return (
    <ScrollView
      ref={ref}
      keyboardShouldPersistTaps="handled"
      automaticallyAdjustKeyboardInsets={Platform.OS === "ios"}
      contentContainerStyle={[contentContainerStyle, android && keyboard > 0 ? { paddingBottom: keyboard } : null]}
      {...rest}
    >
      {children}
    </ScrollView>
  );
}
