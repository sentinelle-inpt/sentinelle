// Routes and layout (owner: M2).
import { Link, Navigate, NavLink, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import { token } from "../api/client";
import LoginPage from "../features/auth/LoginPage";
import ProjectsPage from "../features/projects/ProjectsPage";
import ProjectPage from "../features/projects/ProjectPage";
import WizardPage from "../features/wizard/WizardPage";

function RequireAuth() {
  return token.get() ? <Outlet /> : <Navigate to="/login" replace />;
}

function Shell() {
  const nav = useNavigate();
  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3">
          <Link to="/" className="flex items-center gap-2 font-semibold">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-indigo-600 text-sm text-white">S</span>
            Sentinelle
          </Link>
          <nav className="flex items-center gap-4 text-sm">
            <NavLink to="/" end className={({ isActive }) => (isActive ? "font-medium text-indigo-700" : "text-slate-600")}>Projects</NavLink>
            <button className="text-slate-500 hover:text-slate-800" onClick={() => { token.set(null); nav("/login"); }}>Log out</button>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-8"><Outlet /></main>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<Shell />}>
          <Route path="/" element={<ProjectsPage />} />
          <Route path="/projects/new" element={<WizardPage />} />
          <Route path="/projects/:projectId/*" element={<ProjectPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
