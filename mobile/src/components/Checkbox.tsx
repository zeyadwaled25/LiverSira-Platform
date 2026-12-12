import { Pressable, View } from "react-native";
import { colors, space } from "../lib/theme";
import { Icon, Txt } from "./ui";

/** A tick box with its label: the whole row is the touch target. */
export function Checkbox({
  checked,
  onChange,
  text,
  testID,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  text: string;
  testID?: string;
}) {
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked }}
      onPress={() => onChange(!checked)}
      testID={testID}
      style={{ flexDirection: "row", gap: space.sm, alignItems: "flex-start", paddingVertical: 4 }}
    >
      <View
        style={{
          width: 22,
          height: 22,
          borderRadius: 6,
          borderWidth: 2,
          borderColor: checked ? colors.action : "#94a3b8",
          backgroundColor: checked ? colors.action : colors.card,
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {checked ? <Icon name="check" size={14} color={colors.white} /> : null}
      </View>
      <Txt size={14} style={{ flex: 1 }}>
        {text}
      </Txt>
    </Pressable>
  );
}
