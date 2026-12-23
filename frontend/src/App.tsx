import { Routes, Route, Navigate } from 'react-router-dom';
import { AppShell } from '@/layout/AppShell';
import { ProfilePage } from '@/pages/ProfilePage';
import { HomePage, HistoryPage } from '@/pages/HomePage';
import { LoginPage } from '@/pages/LoginPage';
import { NewProjectPage } from '@/pages/NewProjectPage';
import { BlankReportPage } from '@/pages/BlankReportPage';
import { ProjectPreviewPage } from '@/pages/ProjectPreviewPage';

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/project/new" element={<NewProjectPage />} />
        <Route path="/project/new/blank" element={<BlankReportPage />} />
        <Route path="/project/:projectId/resume" element={<NewProjectPage />} />
        <Route path="/project/:projectId/edit" element={<BlankReportPage />} />
        <Route path="/project/:projectId" element={<ProjectPreviewPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
