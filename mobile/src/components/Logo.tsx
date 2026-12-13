import { View } from "react-native";
import Svg, { Path, Rect } from "react-native-svg";
import { colors } from "../lib/theme";
import { Row, Txt } from "./ui";

/** The LiverSira mark, the same drawing as the web app's logo, and the name. */
export function LogoMark({ size = 32 }: { size?: number }) {
  return (
    // Hidden from screen readers on the wrapper: on the web, react-native-svg hands its props to the
    // DOM, where React warns about accessibilityElementsHidden.
    <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Svg width={size} height={size} viewBox="0 0 32 32">
        <Rect width="32" height="32" rx="8" fill={colors.action} />
        <Path d="M8 17.5c0-5.5 5.5-9 12-8.3 3.7.4 5.6 2.8 4.7 5.6-1 3.7-5.6 6.5-10.2 7.4-3.8.7-6.5-.9-6.5-4.7z" fill="#fff" />
      </Svg>
    </View>
  );
}

export function Logo({ size = 32 }: { size?: number }) {
  return (
    <Row gap={10}>
      <LogoMark size={size} />
      <Txt weight="bold" size={Math.round(size * 0.6)} ltr>
        LiverSira AI
      </Txt>
    </Row>
  );
}
