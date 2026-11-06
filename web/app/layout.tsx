import type { Metadata } from "next";
import { Noto_Naskh_Arabic, Readex_Pro, Reem_Kufi } from "next/font/google";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import "./globals.css";

// next/font stores these with the site, so members' browsers never contact Google.
const display = Reem_Kufi({
  variable: "--font-display",
  subsets: ["arabic", "latin"],
});

const text = Readex_Pro({
  variable: "--font-text",
  subsets: ["arabic", "latin"],
});

// Only for scripture, where Naskh carries Arabic's vowel marks far better than a screen font.
const scripture = Noto_Naskh_Arabic({
  variable: "--font-scripture",
  subsets: ["arabic"],
});

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("app");
  return { title: t("name"), robots: { index: false, follow: false } };
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const locale = await getLocale();
  return (
    <html
      lang={locale}
      dir={locale === "ar" ? "rtl" : "ltr"}
      className={`${display.variable} ${text.variable} ${scripture.variable}`}
    >
      <body>
        <NextIntlClientProvider>{children}</NextIntlClientProvider>
      </body>
    </html>
  );
}
