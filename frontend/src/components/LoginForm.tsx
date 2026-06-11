"use client";

import { useState, type FormEvent } from "react";
import { loginUser, type CurrentUser } from "@/lib/api";
import { ThemeToggle } from "@/components/ThemeToggle";

type LoginFormProps = {
  onLogin: (user: CurrentUser) => void;
  onSwitchToRegister?: () => void;
};

export const LoginForm = ({ onLogin, onSwitchToRegister }: LoginFormProps) => {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await loginUser(username.trim(), password);
      onLogin(user);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Login failed.";
      setError(message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="relative flex min-h-screen items-center justify-center bg-[var(--surface)] px-6 py-12">
      <div className="absolute right-5 top-5">
        <ThemeToggle />
      </div>
      <section className="w-full max-w-[420px] rounded-[8px] border border-[var(--stroke)] bg-[var(--surface-strong)] p-8 shadow-[var(--shadow)]">
        <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[var(--gray-text)]">
          Project Management
        </p>
        <h1 className="mt-3 font-display text-3xl font-semibold text-[var(--navy-dark)]">
          Sign in
        </h1>
        <form onSubmit={handleSubmit} className="mt-8 space-y-4">
          <div>
            <label
              htmlFor="username"
              className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]"
            >
              Username
            </label>
            <input
              id="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              className="mt-2 w-full rounded-[8px] border border-[var(--stroke)] px-3 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
              autoComplete="username"
              required
            />
          </div>
          <div>
            <label
              htmlFor="password"
              className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]"
            >
              Password
            </label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="mt-2 w-full rounded-[8px] border border-[var(--stroke)] px-3 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
              autoComplete="current-password"
              required
            />
          </div>
          {error ? (
            <p role="alert" className="text-sm font-medium text-[var(--secondary-purple)]">
              {error}
            </p>
          ) : null}
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-[8px] bg-[var(--secondary-purple)] px-4 py-3 text-sm font-semibold uppercase tracking-wide text-white transition hover:brightness-110 disabled:opacity-60"
          >
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
        {onSwitchToRegister ? (
          <p className="mt-5 text-center text-xs text-[var(--gray-text)]">
            Need an account?{" "}
            <button
              type="button"
              onClick={onSwitchToRegister}
              className="font-semibold text-[var(--primary-blue)] hover:underline"
            >
              Create one
            </button>
          </p>
        ) : null}
        <p className="mt-4 text-center text-[11px] text-[var(--gray-text)]">
          Demo account: <code>user</code> / <code>password</code>
        </p>
      </section>
    </main>
  );
};
