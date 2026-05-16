"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-context";

export default function HomePage() {
  const router = useRouter();
  const { session } = useAuth();

  useEffect(() => {
    router.replace(session ? "/dashboard" : "/login");
  }, [router, session]);

  return null;
}
