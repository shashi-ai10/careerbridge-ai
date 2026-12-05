import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, getToken, setToken } from "./api";

export interface UserInfo {
  id: number;
  email: string;
  full_name: string;
  role: "student" | "mentor" | "admin";
  consent_given: boolean;
  consent_version: string | null;
  consent_given_at: string | null;
  is_test_fixture: boolean;
}

export interface ProfileInfo {
  headline: string;
  career_goals: string;
  target_role_title: string;
  target_onet_soc: string | null;
  target_esco_uri: string | null;
  education_summary: string;
  graduation_year: number | null;
  preferred_locations: string[];
}

interface AuthContextValue {
  user: UserInfo | null;
  profile: ProfileInfo | null;
  loading: boolean;
  refreshMe: () => Promise<void>;
  setSession: (token: string, user: UserInfo) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  profile: null,
  loading: true,
  refreshMe: async () => {},
  setSession: async () => {},
  logout: () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [profile, setProfile] = useState<ProfileInfo | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshMe = async () => {
    const tok = getToken();
    if (!tok) {
      setUser(null);
      setProfile(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiFetch<{ user: UserInfo; profile: ProfileInfo }>("/auth/me");
      setUser(data.user);
      setProfile(data.profile);
    } catch {
      setToken(null);
      setUser(null);
      setProfile(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refreshMe();
  }, []);

  const setSession = async (token: string, nextUser: UserInfo) => {
    setToken(token);
    setUser(nextUser);
    await refreshMe();
  };

  const logout = () => {
    setToken(null);
    setUser(null);
    setProfile(null);
  };

  return (
    <AuthContext.Provider value={{ user, profile, loading, refreshMe, setSession, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
