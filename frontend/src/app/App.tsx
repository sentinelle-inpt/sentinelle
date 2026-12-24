// Routes. Pages load on demand.
import { lazy, Suspense } from "react";
import { Direction } from "radix-ui";
import { useTranslation } from "react-i18next";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { token } from "../api/client";
import ErrorBoundary from "../components/ErrorBoundary";
import { currentLanguage } from "../i18n";
import Shell from "./Shell";

const LoginPage = lazy(() => import("../features/auth/LoginPage"));
const Landing = lazy(() => import("./Landing"));
const HomePage = lazy(() => import("../features/home/HomePage"));
const ProjectsPage = lazy(() => import("../features/projects/ProjectsPage"));
const ProjectPage = lazy(() => import("../features/projects/ProjectPage"));
const StartPage = lazy(() => import("../features/plan/StartPage"));
const PlanPage = lazy(() => import("../features/plan/PlanPage"));
const WizardPage = lazy(() => import("../features/wizard/WizardPage"));

function RequireAuth() {
  const { pathname } = useLocation();
  if (token.get()) return <Outlet />;
  return pathname === "/" ? <Landing /> : <Navigate to="/login" replace />;     // visitors see the public page
}

export default function App() {
  useTranslation();                       // re-render when the language, hence the direction, changes
  return (
    <Direction.Provider dir={currentLanguage().dir}>
      <ErrorBoundary>
        <Suspense fallback={null}>
          <Routes>
            <Route path="/login" element={<LoginPage key="login" />} />
            <Route path="/register" element={<LoginPage key="register" register />} />
            <Route element={<RequireAuth />}>
              <Route element={<Shell />}>
                <Route path="/" element={<HomePage />} />
                <Route path="/projects" element={<ProjectsPage />} />
                <Route path="/projects/new" element={<StartPage />} />
                <Route path="/projects/new/plan/:runId" element={<PlanPage />} />
                <Route path="/projects/new/manual" element={<WizardPage />} />
                <Route path="/projects/:projectId/*" element={<ProjectPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </ErrorBoundary>
    </Direction.Provider>
  );
}
