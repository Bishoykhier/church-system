"use client";

import { useTranslations } from "next-intl";
import { useSyncExternalStore } from "react";
import { Screen } from "@/components/Shell";
import { ConfirmButton, Load, Ltr, Notice, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { canSee, useMe } from "@/lib/session";
import { useApi } from "@/lib/use-api";

const useOrigin = () =>
  useSyncExternalStore(
    () => () => {},
    () => window.location.origin,
    () => "",
  );

function ChurchLink() {
  const t = useTranslations("registrations");
  const origin = useOrigin();
  const state = useApi<{ link_token: string }>("/joining/settings/");

  return (
    <Section title={t("link")}>
      <p>{t("linkHint")}</p>
      <Load state={state}>
        {(settings) => (
          <>
            <p data-testid="church-link" style={{ overflowWrap: "anywhere" }}>
              <Ltr>{`${origin}/join/${settings.link_token}`}</Ltr>
            </p>
            <div>
              <ConfirmButton
                label={t("replace")}
                title={t("replaceTitle")}
                body={t("replaceBody")}
                confirm={t("replaceConfirm")}
                danger
                action={async () => {
                  await api.post("/joining/settings/replace-link/");
                  state.reload();
                }}
              />
            </div>
          </>
        )}
      </Load>
    </Section>
  );
}

export default function Page() {
  const t = useTranslations("registrations");
  const me = useMe();
  const state = useApi<{ registrations_paused: boolean }>("/joining/settings/registrations/");

  return (
    <Screen title={t("title")}>
      <Load state={state}>
        {({ registrations_paused: paused }) => (
          <>
            <Section title={t("state")}>
              <Notice tone={paused ? "error" : "success"}>{paused ? t("paused") : t("open")}</Notice>
              <div>
                {paused ? (
                  <ConfirmButton
                    label={t("resume")}
                    title={t("resumeTitle")}
                    body={t("resumeBody")}
                    confirm={t("resumeConfirm")}
                    action={async () => {
                      await api.post("/joining/settings/resume/");
                      state.reload();
                    }}
                  />
                ) : (
                  <ConfirmButton
                    label={t("pause")}
                    title={t("pauseTitle")}
                    body={t("pauseBody")}
                    confirm={t("pauseConfirm")}
                    danger
                    action={async () => {
                      await api.post("/joining/settings/pause/");
                      state.reload();
                    }}
                  />
                )}
              </div>
            </Section>
            {canSee(me, "joinRequests") ? <ChurchLink /> : null}
          </>
        )}
      </Load>
    </Screen>
  );
}
