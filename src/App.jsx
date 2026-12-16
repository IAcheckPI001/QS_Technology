

import "./i18n";
import { Suspense, lazy } from "react";
import { BrowserRouter as Router, Routes, Route } from "react-router-dom";

import WorkspaceApp from './workspace/WorkspaceApp.jsx';
import ScrollToTop from "./hooks/scrollToTop.jsx";

// Bản Workspace cũ chỉ tải khi vào /legacy, không nằm trong lần tải đầu của `/`.
const SupportWorkspace = lazy(() => import('./pages/SupportWorkspace.jsx'));

// QS AI Workspace mới ở `/` (FRONTEND_REQUIREMENTS.md mục 18); bản Workspace cũ tạm ở `/legacy`,
// xoá ở giai đoạn 6.
function App(){
  return (
    <Router basename={import.meta.env.BASE_URL.replace(/\/$/, '') || '/'}>
      <ScrollToTop />
      <Routes>
        <Route path="/legacy/*" element={<Suspense fallback={null}><SupportWorkspace /></Suspense>} />
        <Route path="/*" element={<WorkspaceApp />} />
      </Routes>
    </Router>
  )

}

export default App
