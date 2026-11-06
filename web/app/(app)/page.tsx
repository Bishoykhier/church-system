"use client";

import { useLocale, useTranslations } from "next-intl";
import { Screen, STAFF_LINKS } from "@/components/Shell";
import { LinkRow, Rows, Section } from "@/components/ui";
import { displayName } from "@/lib/format";
import { canSee, useMe } from "@/lib/session";
import { useApi } from "@/lib/use-api";
import type { MyRecord } from "@/lib/types";

export default function Home() {
  const t = useTranslations("home");
  const nav = useTranslations("nav");
  const locale = useLocale();
  const me = useMe();
  // A staff account can exist without a record, so a missing one just means no name here.
  const record = useApi<MyRecord>("/register/me/");
  const staff = STAFF_LINKS.filter(([, screen]) => canSee(me, screen));
  const name = record.data ? displayName(record.data, locale) : "";

  return (
    <Screen title={name ? t("welcome", { name }) : t("welcomePlain")} tall drawOnLoad>
      <Section title={t("yours")}>
        <Rows>
          <LinkRow href="/record" title={nav("record")} />
          <LinkRow href="/family" title={nav("family")} />
          <LinkRow href="/sacraments" title={nav("sacraments")} />
          <LinkRow href="/settings" title={nav("settings")} />
        </Rows>
      </Section>
      {staff.length ? (
        <Section title={t("service")}>
          <Rows>
            {staff.map(([href, screen]) => (
              <LinkRow key={href} href={href} title={nav(screen)} />
            ))}
          </Rows>
        </Section>
      ) : null}
    </Screen>
  );
}
