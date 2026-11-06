"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { canSee, SessionProvider, type StaffScreen } from "@/lib/session";
import { useApi } from "@/lib/use-api";
import type { Me } from "@/lib/types";
import { Arch } from "./Arch";
import { LanguageSwitch } from "./LanguageSwitch";
import { Notice, errorMessage } from "./ui";
import styles from "./Shell.module.css";

export const MEMBER_LINKS = [
  ["/", "home"],
  ["/posts", "posts"],
  ["/schedule", "schedule"],
  ["/bible", "bible"],
  ["/record", "record"],
  ["/family", "family"],
  ["/sacraments", "sacraments"],
] as const;

export const STAFF_LINKS: readonly (readonly [string, StaffScreen])[] = [
  ["/vouching", "vouching"],
  ["/register", "register"],
  ["/families", "families"],
  ["/change-requests", "changeRequests"],
  ["/join-requests", "joinRequests"],
  ["/assisted", "assisted"],
  ["/invitations", "invitations"],
  ["/registrations", "registrations"],
];

const isActive = (path: string, href: string) =>
  href === "/" ? path === "/" : path === href || path.startsWith(`${href}/`);

function SidePanel({ me, path }: { me: Me; path: string }) {
  const t = useTranslations("nav");
  const staff = STAFF_LINKS.filter(([, screen]) => canSee(me, screen));
  const item = (href: string, label: string) => (
    <li key={href}>
      <Link href={href} aria-current={isActive(path, href) ? "page" : undefined}>
        {label}
      </Link>
    </li>
  );
  return (
    <nav className={styles.side} aria-label={t("label")}>
      <ul>{MEMBER_LINKS.map(([href, key]) => item(href, t(key)))}</ul>
      {staff.length ? <ul>{staff.map(([href, key]) => item(href, t(key)))}</ul> : null}
      <ul>{item("/settings", t("settings"))}</ul>
      <LanguageSwitch />
    </nav>
  );
}

function BottomBar({ path }: { path: string }) {
  const t = useTranslations("nav");
  const links = [
    ["/", t("home")],
    ["/posts", t("posts")],
    ["/schedule", t("schedule")],
    ["/bible", t("bibleShort")],
    ["/more", t("more")],
  ];
  return (
    <nav className={styles.bottom} aria-label={t("label")}>
      {links.map(([href, label]) => (
        <Link key={href} href={href} aria-current={isActive(path, href) ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}

export function SignedIn({ children }: { children: React.ReactNode }) {
  const t = useTranslations();
  const router = useRouter();
  const path = usePathname();
  // Someone arriving signed out was never in a session, so they get no "session ended" message.
  const state = useApi<Me>("/auth/me/", undefined, "/sign-in");

  useEffect(() => {
    if (state.data && state.data.status !== "active") router.replace("/sign-in");
  }, [state.data, router]);

  if (state.error) {
    return (
      <main className={styles.public}>
        <Arch title={t("app.name")} />
        <div className={styles.column}>
          <Notice tone="error">{errorMessage(state.error, t)}</Notice>
        </div>
      </main>
    );
  }
  if (!state.data) return <p role="status">{t("common.loading")}</p>;

  return (
    <SessionProvider value={state.data}>
      <div className={styles.frame}>
        <SidePanel me={state.data} path={path} />
        <main className={styles.main}>{children}</main>
        <BottomBar path={path} />
      </div>
    </SessionProvider>
  );
}

/** One screen: the arch holding its title, with plain content beneath. */
export function Screen({
  title,
  lead,
  tall,
  drawOnLoad,
  wide,
  children,
}: {
  title: string;
  lead?: string;
  tall?: boolean;
  drawOnLoad?: boolean;
  wide?: boolean;
  children: React.ReactNode;
}) {
  return (
    <>
      <Arch title={title} lead={lead} tall={tall} drawOnLoad={drawOnLoad} />
      <div className={wide ? styles.wide : styles.column}>{children}</div>
    </>
  );
}

export function PublicScreen({
  title,
  lead,
  children,
}: {
  title: string;
  lead?: string;
  children: React.ReactNode;
}) {
  return (
    <main className={styles.public}>
      <div className={styles.publicBar}>
        <LanguageSwitch />
      </div>
      <Arch title={title} lead={lead} tall />
      <div className={styles.column}>{children}</div>
    </main>
  );
}
