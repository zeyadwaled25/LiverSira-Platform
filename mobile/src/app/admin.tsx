import { Linking } from "react-native";
import { LanguageToggle } from "../components/LanguageToggle";
import { Button, Card, H2, Muted, Row, Screen } from "../components/ui";
import { useAuth } from "../lib/auth";
import { WEB_URL } from "../lib/config";
import { useI18n } from "../lib/i18n";

/** Administrators work on the web app; the phone only points them there. */
export default function Admin() {
  const { t } = useI18n();
  const { user, signOut } = useAuth();
  return (
    <Screen>
      <Card>
        <Row style={{ justifyContent: "space-between" }}>
          <H2>{t("m.adminTitle")}</H2>
          <LanguageToggle />
        </Row>
        <Muted>{user?.full_name}</Muted>
        <Muted>{t("m.adminText")}</Muted>
        <Button variant="primary" icon="external-link" title={t("m.openWeb")} onPress={() => Linking.openURL(`${WEB_URL}/admin`)} />
        <Button icon="log-out" title={t("auth.signOut")} onPress={() => signOut()} />
      </Card>
    </Screen>
  );
}
