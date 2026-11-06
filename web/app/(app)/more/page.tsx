"use client";

import { useTranslations } from "next-intl";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { Screen, STAFF_LINKS } from "@/components/Shell";
import { LinkRow, Rows, Section } from "@/components/ui";
import { canSee, useMe } from "@/lib/session";

export default function Page() {
  const t = useTranslations("nav");
  const more = useTranslations("more");
  const me = useMe();
  return (
    <Screen title={more("title")}>
      <Section>
        <Rows>
          <LinkRow href="/record" title={t("record")} />
          <LinkRow href="/family" title={t("family")} />
          <LinkRow href="/sacraments" title={t("sacraments")} />
          {STAFF_LINKS.filter(([, screen]) => canSee(me, screen)).map(([href, screen]) => (
            <LinkRow key={href} href={href} title={t(screen)} />
          ))}
          <LinkRow href="/settings" title={t("settings")} />
        </Rows>
        <div>
          <LanguageSwitch />
        </div>
      </Section>
    </Screen>
  );
}
