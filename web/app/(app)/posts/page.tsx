"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Screen } from "@/components/Shell";
import { ButtonLink, Empty, LinkRow, Load, Pager, Rows, Section } from "@/components/ui";
import { canPublish, formatDay, localized } from "@/lib/format";
import { useMe } from "@/lib/session";
import { useApi } from "@/lib/use-api";
import type { Page as Paged, Post } from "@/lib/types";

export default function Page() {
  const t = useTranslations("posts");
  const locale = useLocale();
  const me = useMe();
  const [page, setPage] = useState(1);
  const state = useApi<Paged<Post>>(`/content/posts/?page=${page}`);

  return (
    <Screen title={t("title")}>
      <Section>
        {canPublish(me) ? (
          <div>
            <ButtonLink href="/posts/new">{t("new")}</ButtonLink>
          </div>
        ) : null}
        <Load state={state}>
          {(result) =>
            result.results.length === 0 ? (
              <Empty>{t("empty")}</Empty>
            ) : (
              <>
                <Rows>
                  {result.results.map((post) => (
                    <LinkRow
                      key={post.id}
                      href={`/posts/${post.id}`}
                      title={localized(post, locale).title}
                      detail={formatDay(post.created_at, locale)}
                    />
                  ))}
                </Rows>
                <Pager page={page} hasNext={Boolean(result.next)} onChange={setPage} />
              </>
            )
          }
        </Load>
      </Section>
    </Screen>
  );
}
