"use client";

import { AuthProvider } from "@/components/auth-context";
import { JobsProvider } from "@/components/jobs-context";

export function AppProviders({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <AuthProvider>
      <JobsProvider>{children}</JobsProvider>
    </AuthProvider>
  );
}
