"use client";

import { useEffect, useState } from "react";
import { BoardWorkspace } from "@/components/BoardWorkspace";
import { LoginForm } from "@/components/LoginForm";
import { RegisterForm } from "@/components/RegisterForm";
import { fetchCurrentUser, logoutUser, type CurrentUser } from "@/lib/api";

type Mode = "login" | "register";

export const AuthenticatedApp = () => {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [mode, setMode] = useState<Mode>("login");
  const [bootstrapping, setBootstrapping] = useState(true);

  useEffect(() => {
    let active = true;
    fetchCurrentUser()
      .then((current) => {
        if (active) {
          setUser(current);
        }
      })
      .catch(() => {
        if (active) {
          setUser(null);
        }
      })
      .finally(() => {
        if (active) {
          setBootstrapping(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleLogout = async () => {
    try {
      await logoutUser();
    } finally {
      setUser(null);
      setMode("login");
    }
  };

  if (bootstrapping) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--surface)] px-6 py-12">
        <p className="text-sm font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
          Loading…
        </p>
      </main>
    );
  }

  if (!user) {
    if (mode === "register") {
      return (
        <RegisterForm
          onRegistered={setUser}
          onSwitchToLogin={() => setMode("login")}
        />
      );
    }
    return (
      <LoginForm
        onLogin={setUser}
        onSwitchToRegister={() => setMode("register")}
      />
    );
  }

  return <BoardWorkspace user={user} onLogout={handleLogout} />;
};
