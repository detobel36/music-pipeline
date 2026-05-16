"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { createCoreClient } from "@/components/api";
import { loadProfiles, loadSession, saveProfiles, saveSession, type SavedProfile } from "@/components/storage";
import type { TokenResponse, UserRecord } from "@/components/types";

type Session = TokenResponse & {
  password: string;
};

type AuthContextValue = {
  isReady: boolean;
  session: Session | null;
  profiles: SavedProfile[];
  login: (input: SavedProfile) => Promise<void>;
  createAccount: (input: SavedProfile) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<UserRecord | null>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function upsertProfile(profiles: SavedProfile[], profile: SavedProfile) {
  const next = profiles.filter((item) => item.id !== profile.id);
  next.unshift(profile);
  return next;
}

export function AuthProvider({ children }: Readonly<{ children: React.ReactNode }>) {
  const [isReady, setIsReady] = useState(false);
  const [session, setSession] = useState<Session | null>(null);
  const [profiles, setProfiles] = useState<SavedProfile[]>([]);

  useEffect(() => {
    setProfiles(loadProfiles());
    setSession(loadSession<Session>());
    setIsReady(true);
  }, []);

  async function login(input: SavedProfile) {
    const client = createCoreClient();
    const response = await client.POST("/auth/login", {
      body: { id: input.id, password: input.password },
    });

    if (response.error || !response.data) {
      throw new Error("Login failed");
    }

    const nextSession = { ...response.data, password: input.password };
    const nextProfiles = upsertProfile(loadProfiles(), input);
    setProfiles(nextProfiles);
    setSession(nextSession);
    saveProfiles(nextProfiles);
    saveSession(nextSession);
  }

  async function createAccount(input: SavedProfile) {
    const client = createCoreClient();
    const createResponse = await client.POST("/users", {
      body: { id: input.id, password: input.password, settings: {} },
    });

    if (createResponse.error) {
      throw new Error("Account creation failed");
    }

    await login(input);
  }

  function logout() {
    setSession(null);
    saveSession(null);
  }

  async function refreshUser() {
    if (!session) {
      return null;
    }

    const client = createCoreClient(session.access_token);
    const response = await client.GET("/users/{id}", {
      params: { path: { id: session.user_id } },
    });

    return response.data ?? null;
  }

  return (
    <AuthContext.Provider
      value={{
        isReady,
        session,
        profiles,
        login,
        createAccount,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
