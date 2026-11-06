"use client";

import { useLocale, useTranslations } from "next-intl";
import { Screen, STAFF_LINKS } from "@/components/Shell";
import { Empty, LinkRow, Load, Rows, Section } from "@/components/ui";
import { displayName, formatDay, formatTime, joined, localized } from "@/lib/format";
import { canSee, useMe } from "@/lib/session";
import { useApi } from "@/lib/use-api";
import type { MyRecord, Occurrence, Page, Post } from "@/lib/types";

function NextLiturgy() {
  const t = useTranslations("home");
  const locale = useLocale();
  const state = useApi<Occurrence[]>("/content/schedule/upcoming/");
  return (
    <Section title={t("nextLiturgy")}>
      <Load state={state}>
        {(rows) => {
          const next = rows.find((row) => row.kind === "liturgy");
          return next ? (
            <Rows>
              <LinkRow
                href="/schedule"
                title={joined([formatDay(next.date, locale), formatTime(next.start_time, locale)], locale)}
                detail={joined([localized(next, locale).title, next.place], locale)}
              />
            </Rows>
          ) : (
            <Empty>{t("noLiturgy")}</Empty>
          );
        }}
      </Load>
    </Section>
  );
}

function LatestPosts() {
  const t = useTranslations("home");
  const locale = useLocale();
  const state = useApi<Page<Post>>("/content/posts/");
  return (
    <Section title={t("latestPosts")}>
      <Load state={state}>
        {({ results }) =>
          results.length === 0 ? (
            <Empty>{t("noPosts")}</Empty>
          ) : (
            <Rows>
              {results.slice(0, 3).map((post) => (
                <LinkRow
                  key={post.id}
                  href={`/posts/${post.id}`}
                  title={localized(post, locale).title}
                  detail={formatDay(post.created_at, locale)}
                />
              ))}
            </Rows>
          )
        }
      </Load>
    </Section>
  );
}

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
      <NextLiturgy />
      <LatestPosts />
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
