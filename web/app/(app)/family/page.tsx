"use client";

import { useLocale, useTranslations } from "next-intl";
import { Screen } from "@/components/Shell";
import { Empty, Load, Ltr, Row, Rows, Section } from "@/components/ui";
import { displayName } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { Relative } from "@/lib/types";

export default function Page() {
  const t = useTranslations("family");
  const locale = useLocale();
  const state = useApi<Relative[]>("/register/me/family/");

  return (
    <Screen title={t("title")}>
      <Section>
        <p>{t("lead")}</p>
        <Load state={state}>
          {(relatives) =>
            relatives.length === 0 ? (
              <Empty>{t("empty")}</Empty>
            ) : (
              <Rows>
                {relatives.map((person) => (
                  <Row
                    key={person.id}
                    title={displayName(person, locale)}
                    detail={
                      <>
                        {person.phone ? (
                          <div>
                            <Ltr>{person.phone}</Ltr>
                          </div>
                        ) : null}
                        {person.email ? (
                          <div>
                            <Ltr>{person.email}</Ltr>
                          </div>
                        ) : null}
                        {person.address ? <div>{person.address}</div> : null}
                      </>
                    }
                  />
                ))}
              </Rows>
            )
          }
        </Load>
      </Section>
    </Screen>
  );
}
