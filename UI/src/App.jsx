import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from '@/context/AuthContext';
import { ProjectProvider } from '@/context/ProjectContext';
import GuestRoutes from '@/routes/GuestRoutes';
import ProtectedRoutes from '@/routes/ProtectedRoutes';
import Login from '@/pages/Auth/Login';
import Dashboard from '@/pages/Dashboard/Dashboard';
import ProjectsPage from '@/pages/Projects/ProjectsPage';
import StudentsPage from '@/pages/Students/StudentsPage';
import AuditLogsPage from '@/pages/AuditLogs/AuditLogsPage';
import Profile from '@/pages/Profile/Profile';
import Settings from '@/pages/Settings/Settings';
import BarcodeCorrectionPage from '@/pages/BarcodeCorrection/BarcodeCorrectionPage';
import MastersPage from '@/pages/Masters/MastersPage';
import '@/App.css';

function App() {
  const stage = (import.meta.env.VITE_STAGE || '').toLowerCase().trim();
  const basename = stage === 'prod' ? '/workportal' : '/';

  return (
    <AuthProvider>
      <ProjectProvider>
        <BrowserRouter>
          <Routes>
            {/* Guest Routes (e.g. /login) - auto redirects to /dashboard if logged in */}
            <Route element={<GuestRoutes />}>
              <Route path="/login" element={<Login />} />
            </Route>

            {/* Protected Routes (e.g. /dashboard, /projects, /students, /profile, /settings, /audit-logs) - redirects to /login if not logged in */}
            <Route element={<ProtectedRoutes />}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/projects" element={<ProjectsPage />} />
              <Route path="/students" element={<StudentsPage />} />
              <Route path="/Students" element={<Navigate to="/students" replace />} />
              <Route path="/barcode-correction" element={<BarcodeCorrectionPage />} />
              <Route path="/masters" element={<MastersPage />} />
              <Route path="/masters/:masterKey" element={<MastersPage />} />
              <Route path="/audit-logs" element={<AuditLogsPage />} />
              <Route path="/profile" element={<Profile />} />
              <Route path="/settings" element={<Settings />} />
            </Route>

            {/* Fallback Redirects */}
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </BrowserRouter>
      </ProjectProvider>
    </AuthProvider>
  );
}

export default App;
