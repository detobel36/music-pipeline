"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-context";
import { AppShell } from "@/components/shell";

export function RequireAuth({ children }: Readonly<{ children: React.ReactNode }>) {
  const { session, isReady } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (isReady && !session) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [isReady, pathname, router, session]);

  if (!isReady || !session) {
    return null;
  }

  return <AppShell>{children}</AppShell>;
}
