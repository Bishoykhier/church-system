import { SignIn } from "./SignIn";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | undefined>>;
}) {
  const { expired } = await searchParams;
  return <SignIn expired={expired === "1"} />;
}
