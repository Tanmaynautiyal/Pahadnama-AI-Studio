import Workflow, { Alerts } from "./Workflow";
import { AuthProvider } from "./stores/auth";
import { lazy, Suspense, useState } from "react";
import { HashRouter, NavLink, Routes, Route, Navigate } from "react-router-dom";
import { authService } from "./lib/api/services";
import { useEffect } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster, toast } from "sonner";
import { MotionConfig, motion } from "framer-motion";
import {
  ArrowRight,
  LayoutDashboard,
  Sparkles,
  Compass,
  FilePenLine,
  Clapperboard,
  Images,
  CalendarDays,
  Send,
  ChartColumn,
  Settings,
  Menu,
  SunMoon,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  LogOut,
  MountainSnow,
} from "lucide-react";
import { useAuth, authErrorMessage } from "./stores/session";
import { useTheme } from "./stores/theme";
import { Button } from "./components/ui/button";
import { Input, Field, Select } from "./components/ui/input";
import { Card } from "./components/ui/card";
import { Modal, Loader, Library, Dashboard } from "./Studio";
import type { Kind } from "./lib/workspace";
import "./App.css";

const Production = lazy(() => import("./Production"));
const AI = lazy(() => import("./AI"));
const Analytics = lazy(() => import("./Analytics"));
const pages = [
  ["Overview", LayoutDashboard, ""],
  ["AI Studio", Sparkles, "generation-jobs"],
  ["Topic Research", Compass, "topics"],
  ["Script Editor", FilePenLine, "scripts"],
  ["Video Generator", Clapperboard, "videos"],
  ["Media Library", Images, "media-assets"],
  ["Content Calendar", CalendarDays, "calendar"],
  ["Publishing", Send, "scheduled-posts"],
  ["Analytics", ChartColumn, "analytics"],
  ["Settings", Settings, "settings"],
] as const;
function Brand() {
  return (
    <div className="flex gap-3 items-center">
      <img width="46" height="46" src="/crest.svg" alt="" />
      <div className="font-display text-[21px] leading-none">
        Wandering Uttarakhand
        <span className="block mt-1.5 text-[10px] tracking-[.28em] font-sans font-semibold">
          AI STUDIO
        </span>
      </div>
    </div>
  );
}
function SignIn() {
  const [registration, allow] = useState(false);
  useEffect(() => {
    authService
      .registration()
      .then((v) => allow(v.registration))
      .catch(() => allow(false));
  }, []);
  const [signup, set] = useState(false),
    [visible, show] = useState(false),
    [busy, wait] = useState(false),
    [error, report] = useState("");
  const auth = useAuth();
  return (
    <main className="entry">
      <section className="landscape">
        <div>
          <div className="eyebrow flex items-center gap-3">
            <MountainSnow /> Uttarakhand · India
          </div>
          <h2>
            Stories from
            <br />
            the Himalayas.
          </h2>
        </div>
      </section>
      <section className="gate">
        <div className="w-full max-w-[390px]">
          <Brand />
          <motion.form
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className="grid gap-5 mt-12"
            onSubmit={async (e) => {
              e.preventDefault();
              const data = new FormData(e.currentTarget),
                email = String(data.get("email")),
                password = String(data.get("password"));
              wait(true);
              report("");
              try {
                if (signup)
                  await auth.register(
                    email,
                    password,
                    String(data.get("name")).trim(),
                  );
                else await auth.login(email, password);
              } catch (err) {
                report(authErrorMessage(err));
              } finally {
                wait(false);
              }
            }}
          >
            <div className="mb-3">
              <h1>{signup ? "Create an account" : "Welcome back"}</h1>
              <p>
                {signup
                  ? "New accounts start with viewer access."
                  : "Sign in to your creative workspace."}
              </p>
            </div>
            {signup && (
              <Field label="Full name" htmlFor="name">
                <Input
                  id="name"
                  name="name"
                  autoComplete="name"
                  pattern=".*\S.*"
                  required
                />
              </Field>
            )}
            <Field label="Email address" htmlFor="email">
              <div className="control">
                <Mail />
                <Input
                  name="email"
                  type="email"
                  id="email"
                  autoComplete="email"
                  placeholder="you@example.com"
                  required
                />
              </div>
            </Field>
            <Field label="Password" htmlFor="password">
              <div className="control">
                <LockKeyhole />
                <Input
                  id="password"
                  name="password"
                  className="pr-12"
                  placeholder={
                    signup ? "At least 8 characters" : "Enter your password"
                  }
                  type={visible ? "text" : "password"}
                  required
                  minLength={signup ? 8 : 1}
                  maxLength={128}
                  autoComplete={signup ? "new-password" : "current-password"}
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={visible ? "Hide password" : "Show password"}
                  onClick={() => show(!visible)}
                >
                  {visible ? <EyeOff /> : <Eye />}
                </Button>
              </div>
            </Field>
            {error && <div role="alert">{error}</div>}
            <Button size="lg" className="mt-2" loading={busy}>
              {signup ? "Create account" : "Sign in"} <ArrowRight />
            </Button>
            {registration && (
              <p className="text-center text-sm mt-2">
                {signup ? "Already registered?" : "New to Wandering Uttarakhand?"}{" "}
                <button
                  className="link"
                  disabled={busy}
                  type="button"
                  onClick={() => {
                    set(!signup);
                    report("");
                    show(false);
                  }}
                >
                  {signup ? "Sign in" : "Create account"}
                </button>
              </p>
            )}
          </motion.form>
        </div>
      </section>
    </main>
  );
}
function Session() {
  const { user } = useAuth();
  return <Workspace key={user?.id ?? "anonymous"} />;
}
function Workspace() {
  const { user, status, logout, logoutAll } = useAuth(),
    theme = useTheme();
  const [drawer, open] = useState(false);
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: 1, staleTime: 15000 } },
      }),
  );
  const toggle = (
    <Button
      variant="outline"
      size="icon"
      aria-label="Toggle theme"
      onClick={theme.toggle}
    >
      <SunMoon />
    </Button>
  );
  if (status === "loading") return <Loader />;
  if (!user)
    return (
      <>
        <div className="absolute right-5 top-5 z-10 bg-card rounded-md">
          {toggle}
        </div>
        <SignIn />
      </>
    );
  const exit = async (all = false) => {
    open(false);
    client.clear();
    try {
      await (all ? logoutAll() : logout());
    } catch {
      toast.error("Signed out locally. Server revocation failed.");
    }
  };
  const nav = (
    <nav>
      <Brand />
      {pages.map(([label, Icon, path], i) => (
        <div key={path}>
          {[0, 1, 6, 9].includes(i) && (
            <div className="eyebrow">
              {
                (
                  {
                    0: "Workspace",
                    1: "Create",
                    6: "Manage",
                    9: "Preferences",
                  } as Record<number, string>
                )[i]
              }
            </div>
          )}
          <NavLink end to={"/" + path} onClick={() => open(false)}>
            <Icon />
            {label}
          </NavLink>
        </div>
      ))}
      <div className="mt-auto pt-6">
        <Button variant="ghost" onClick={() => exit()}>
          <LogOut /> Sign out
        </Button>
      </div>
    </nav>
  );
  return (
    <QueryClientProvider client={client}>
      <aside>{nav}</aside>
      {drawer && (
        <Modal name="Navigation" close={() => open(false)} drawer>
          {nav}
        </Modal>
      )}
      <div className="workspace">
        <header>
          <Button
            className="lg:hidden"
            variant="ghost"
            size="icon"
            aria-label="Open navigation"
            onClick={() => open(true)}
          >
            <Menu />
          </Button>
          <span className="mr-auto text-sm font-medium">
            {user.role === "viewer" ? "Viewer · Read only" : "Studio workspace"}
          </span>
          <Alerts />
          {toggle}
          <NavLink to="/settings" aria-label="Profile" className="avatar">
            {user.full_name.slice(0, 1).toUpperCase()}
          </NavLink>
        </header>
        <main className="content">
          <Suspense fallback={<Loader />}>
            <Routes>
              {pages.map(([label, , path]) => (
                <Route
                  key={path}
                  path={"/" + path}
                  element={
                    <motion.section
                      key={path}
                      initial={{ opacity: 0, y: 4 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.18 }}
                    >
                      {path === "settings" ? (
                        <>
                          <h1>Settings</h1>
                          <Card className="grid gap-5 p-6 my-6">
                            <h2>{user.full_name}</h2>
                            <p>
                              {user.email} · {user.role}
                            </p>
                            <Field label="Appearance" htmlFor="theme">
                              <Select
                                id="theme"
                                value={theme.preference}
                                onChange={(e) =>
                                  theme.setPreference(
                                    e.target.value as typeof theme.preference,
                                  )
                                }
                              >
                                {["system", "light", "dark"].map((v) => (
                                  <option key={v}>{v}</option>
                                ))}
                              </Select>
                            </Field>
                            <div className="flex gap-2 flex-wrap">
                              <Button onClick={() => exit()}>Sign out</Button>
                              <Button
                                variant="outline"
                                onClick={() => exit(true)}
                              >
                                Sign out everywhere
                              </Button>
                            </div>
                          </Card>
                          <AI section="settings" />
                          <Workflow settings />
                        </>
                      ) : path === "scheduled-posts" ? (
                        <Workflow />
                      ) : path === "videos" || path === "media-assets" ? (
                        <Production library={path === "media-assets"} />
                      ) : path === "generation-jobs" ? (
                        <AI section="studio" />
                      ) : path === "analytics" ? (
                        <Analytics />
                      ) : path === "" ? (
                        <Dashboard analytics={false} />
                      ) : (
                        <>
                          <Library
                            label={label}
                            calendar={path === "calendar"}
                            kind={
                              path === "calendar"
                                ? "scheduled-posts"
                                : (path as Kind)
                            }
                          />
                          {path === "topics" && <AI section="research" />}
                        </>
                      )}
                    </motion.section>
                  }
                />
              ))}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </main>
      </div>
    </QueryClientProvider>
  );
}
export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <HashRouter>
        <AuthProvider>
          <Session />
          <Toaster richColors />
        </AuthProvider>
      </HashRouter>
    </MotionConfig>
  );
}
