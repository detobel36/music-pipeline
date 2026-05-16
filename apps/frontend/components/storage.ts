export type SavedProfile = {
  id: string;
  password: string;
  label?: string;
};

const PROFILES_KEY = "music-pipeline.profiles";
const SESSION_KEY = "music-pipeline.session";

export function loadProfiles(): SavedProfile[] {
  if (typeof window === "undefined") {
    return [];
  }

  try {
    const value = window.localStorage.getItem(PROFILES_KEY);
    return value ? (JSON.parse(value) as SavedProfile[]) : [];
  } catch {
    return [];
  }
}

export function saveProfiles(profiles: SavedProfile[]) {
  window.localStorage.setItem(PROFILES_KEY, JSON.stringify(profiles));
}

export function loadSession<T>() {
  if (typeof window === "undefined") {
    return null;
  }

  try {
    const value = window.localStorage.getItem(SESSION_KEY);
    return value ? (JSON.parse(value) as T) : null;
  } catch {
    return null;
  }
}

export function saveSession<T>(session: T | null) {
  if (session) {
    window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    return;
  }

  window.localStorage.removeItem(SESSION_KEY);
}
