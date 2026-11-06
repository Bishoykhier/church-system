import { SignedIn } from "@/components/Shell";

export default function Layout({ children }: { children: React.ReactNode }) {
  return <SignedIn>{children}</SignedIn>;
}
