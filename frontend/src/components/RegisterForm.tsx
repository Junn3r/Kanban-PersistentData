"use client";

import { useState, type FormEvent } from "react";
import { registerUser, type CurrentUser } from "@/lib/api";
import { ThemeToggle } from "@/components/ThemeToggle";

type RegisterFormProps = {
  onRegistered: (user: CurrentUser) => void;
  onSwitchToLogin?: () => void;
};

export const RegisterForm = ({ onRegistered, onSwitchToLogin }: RegisterFormProps) => {
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await registerUser({
        username: username.trim(),
        password,
        display_name: displayName.trim() || undefined,
        email: email.trim() || undefined,
      });
      onRegistered(user);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Registration failed.";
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
      <section className="w-full max-w-[460px] rounded-[8px] border border-[var(--stroke)] bg-[var(--surface-strong)] p-8 shadow-[var(--shadow)]">
        <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[var(--gray-text)]">
          Project Management
        </p>
        <h1 className="mt-3 font-display text-3xl font-semibold text-[var(--navy-dark)]">
          Create an account
        </h1>
        <form onSubmit={handleSubmit} className="mt-7 space-y-4">
          <div>
            <label
              htmlFor="reg-username"
              className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]"
            >
              Username
            </label>
            <input
              id="reg-username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              className="mt-2 w-full rounded-[8px] border border-[var(--stroke)] px-3 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
              autoComplete="username"
              required
            />
          </div>
          <div>
            <label
              htmlFor="reg-display"
              className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]"
            >
              Display name (optional)
            </label>
            <input
              id="reg-display"
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
              className="mt-2 w-full rounded-[8px] border border-[var(--stroke)] px-3 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
              autoComplete="name"
            />
          </div>
          <div>
            <label
              htmlFor="reg-email"
              className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]"
            >
              Email (optional)
            </label>
            <input
              id="reg-email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-2 w-full rounded-[8px] border border-[var(--stroke)] px-3 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
              autoComplete="email"
            />
          </div>
          <div>
            <label
              htmlFor="reg-password"
              className="text-xs font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]"
            >
              Password (min 8 chars)
            </label>
            <input
              id="reg-password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="mt-2 w-full rounded-[8px] border border-[var(--stroke)] px-3 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
              autoComplete="new-password"
              required
              minLength={8}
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
            {busy ? "Creating…" : "Create account"}
          </button>
        </form>
        {onSwitchToLogin ? (
          <p className="mt-5 text-center text-xs text-[var(--gray-text)]">
            Already have an account?{" "}
            <button
              type="button"
              onClick={onSwitchToLogin}
              className="font-semibold text-[var(--primary-blue)] hover:underline"
            >
              Sign in
            </button>
          </p>
        ) : null}
      </section>
    </main>
  );
};
