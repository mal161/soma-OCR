import { useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { BookOpen, Code2, LayoutDashboard, Menu, ScanText } from "lucide-react";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Logo } from "@/components/Logo";
import { config } from "@/lib/config";
import { useHealth } from "@/lib/health";
import { cn } from "@/lib/utils";

const REPO_URL = "https://github.com/mal161/soma-OCR";

function NavItem({ to, icon, children, external }: { to: string; icon: ReactNode; children: ReactNode; external?: boolean }) {
  const row = "flex h-8 items-center gap-2.5 rounded-md px-2 text-sm transition-colors";
  if (external) {
    return (
      <a href={to} className={cn(row, "text-muted-foreground hover:bg-accent hover:text-foreground")}>
        {icon}
        {children}
      </a>
    );
  }
  return (
    <NavLink
      to={to}
      end
      className={({ isActive }) =>
        cn(row, isActive ? "bg-accent font-medium text-foreground" : "text-muted-foreground hover:bg-accent hover:text-foreground")
      }
    >
      {icon}
      {children}
    </NavLink>
  );
}

function Status() {
  const health = useHealth();
  const label = health.state === "up" ? "Healthy" : health.state === "down" ? "Unreachable" : "Checking";
  return (
    <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground" role="status">
      <span className="flex items-center gap-2">
        <span
          aria-hidden
          className={cn(
            "size-2 rounded-full",
            health.state === "up" ? "bg-success" : health.state === "down" ? "bg-destructive" : "bg-muted-foreground/40",
          )}
        />
        {label}
      </span>
      <span className="font-mono tabular-nums">v{config.version}</span>
    </div>
  );
}

function Sidebar() {
  const icon = "size-4 shrink-0";
  return (
    <div className="flex h-full flex-col gap-6 px-3 py-4">
      <a href="/" className="flex h-8 items-center px-2" aria-label="soma-OCR home">
        <Logo />
      </a>
      <nav aria-label="Console" className="flex flex-col gap-0.5">
        <NavItem to="/" icon={<LayoutDashboard className={icon} strokeWidth={1.5} />}>
          Overview
        </NavItem>
        <NavItem to="/playground" icon={<ScanText className={icon} strokeWidth={1.5} />}>
          Playground
        </NavItem>
      </nav>
      <div className="flex flex-col gap-2">
        <p className="px-2 text-xs text-muted-foreground">Reference</p>
        <nav aria-label="Reference" className="flex flex-col gap-0.5">
          <NavItem to="/docs" external icon={<BookOpen className={icon} strokeWidth={1.5} />}>
            API docs
          </NavItem>
          <NavItem to={REPO_URL} external icon={<Code2 className={icon} strokeWidth={1.5} />}>
            Source code
          </NavItem>
        </nav>
      </div>
      <div className="mt-auto border-t px-2 pt-4">
        <Status />
      </div>
    </div>
  );
}

/** Supabase-style console frame: a quiet sidebar on desktop, a menu sheet on phones, content on the right. */
export function AppShell() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[240px_1fr]">
      <aside className="hidden border-r bg-sidebar md:block">
        <div className="sticky top-0 h-dvh">
          <Sidebar />
        </div>
      </aside>
      <header className="flex h-14 items-center justify-between border-b bg-sidebar px-4 md:hidden">
        <a href="/" aria-label="soma-OCR home">
          <Logo />
        </a>
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="Open menu">
              <Menu className="size-5" strokeWidth={1.5} />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-72 bg-sidebar p-0" onClick={() => setOpen(false)}>
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <Sidebar />
          </SheetContent>
        </Sheet>
      </header>
      <main key={pathname} className="min-w-0">
        <Outlet />
      </main>
    </div>
  );
}
