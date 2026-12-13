import { useState, type ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { Menu, MountainSnow, Search, ShieldCheck, X } from "lucide-react";
import { Button } from "@studio-ui/button";
import { Input } from "@studio-ui/input";
import { SECTIONS } from "../lib/api";

const PRIMARY_NAV = [
  { to: "/", label: "Home" },
  { to: "/destinations", label: "Destinations" },
  { to: "/trekking", label: "Trekking" },
  { to: "/culture", label: "Culture" },
  { to: "/history", label: "History" },
  { to: "/villages", label: "Villages" },
  { to: "/mountains", label: "Mountains" },
  { to: "/plants", label: "Himalayan Plants" },
  { to: "/flowers", label: "Flowers" },
  { to: "/stories", label: "Stories" },
  { to: "/videos", label: "Video Library" },
];

export function Layout({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const navigate = useNavigate();

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    setMenuOpen(false);
    navigate(q ? `/stories?q=${encodeURIComponent(q)}` : "/stories");
  };

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b border-border bg-card/90 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-3 shrink-0">
            <img src="/crest.svg" alt="" width={36} height={36} />
            <div>
              <span className="font-display text-xl tracking-tight block leading-none">
                Pahadnama
              </span>
              <span className="text-[10px] tracking-[0.26em] uppercase text-muted-foreground font-semibold">
                Uttarakhand Journal
              </span>
            </div>
          </Link>

          <form
            onSubmit={handleSearch}
            className="hidden md:flex items-center gap-2 max-w-xs w-full"
          >
            <div className="relative flex-1">
              <Search
                size={15}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
              />
              <Input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search Uttarakhand..."
                aria-label="Search articles"
                className="pl-9 h-9 text-sm"
              />
            </div>
          </form>

          <div className="flex items-center gap-2">
            <NavLink
              to="/videos"
              className="hidden sm:inline-flex text-sm font-medium px-3 py-1.5 rounded-md hover:bg-muted transition"
            >
              Video Library
            </NavLink>
            <Button
              variant="outline"
              size="icon"
              className="lg:hidden"
              aria-label={menuOpen ? "Close menu" : "Open menu"}
              onClick={() => setMenuOpen((v) => !v)}
            >
              {menuOpen ? <X size={18} /> : <Menu size={18} />}
            </Button>
          </div>
        </div>

        {/* Desktop category bar */}
        <nav
          aria-label="Primary sections"
          className="hidden lg:block border-t border-border/60 bg-background/60"
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center gap-1 overflow-x-auto py-1.5">
            {PRIMARY_NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `px-3 py-1.5 rounded-md text-xs font-medium whitespace-nowrap transition ${
                    isActive
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:text-foreground hover:bg-muted"
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </div>
        </nav>

        {/* Mobile/Tablet drawer */}
        {menuOpen && (
          <div className="lg:hidden border-t border-border bg-card px-4 py-4 grid gap-3">
            <form onSubmit={handleSearch} className="flex gap-2">
              <Input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search Uttarakhand..."
                aria-label="Search articles"
              />
              <Button type="submit" size="sm">
                Search
              </Button>
            </form>
            <nav className="grid grid-cols-2 sm:grid-cols-3 gap-1.5">
              {PRIMARY_NAV.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    `px-3 py-2 rounded-md text-sm font-medium ${
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "hover:bg-muted text-foreground"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </div>
        )}
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-border bg-card mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 grid md:grid-cols-3 gap-8">
          <div>
            <div className="flex items-center gap-2.5 mb-3">
              <MountainSnow size={20} className="text-primary" />
              <span className="font-display text-lg">Pahadnama</span>
            </div>
            <p className="text-sm text-muted-foreground leading-relaxed">
              An editorial archive dedicated to Uttarakhand’s landscapes,
              communities, flora, and living heritage. Every published story and
              film is reviewed in AI Studio with verified sources and clear
              credits.
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3">
              Explore Sections
            </h3>
            <div className="grid grid-cols-2 gap-1.5 text-sm">
              {SECTIONS.map((s) => (
                <Link
                  key={s.slug}
                  to={`/${s.slug}`}
                  className="text-muted-foreground hover:text-foreground"
                >
                  {s.label}
                </Link>
              ))}
              <Link
                to="/videos"
                className="text-muted-foreground hover:text-foreground"
              >
                Video Library
              </Link>
            </div>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3 flex items-center gap-1.5">
              <ShieldCheck size={14} className="text-primary" /> Editorial
              Standards
            </h3>
            <p className="text-sm text-muted-foreground leading-relaxed">
              Only approved research, verified citations, rights-cleared
              visuals, and reviewed travel advisories appear on Pahadnama.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
