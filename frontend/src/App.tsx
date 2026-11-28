import { Navigate, Route, Routes } from "react-router-dom";
import HomeScreen from "./screens/HomeScreen";
import UploadScreen from "./screens/UploadScreen";
import ConfirmScreen from "./screens/ConfirmScreen";
import ReportScreen from "./screens/ReportScreen";

// Bản đồ route: Design.md §5.5. /app, /sample, /privacy và 404 là P1 (§0.1), chưa đăng ký.
export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomeScreen />} />
      <Route path="/upload" element={<UploadScreen />} />
      {/* Giữ đường dẫn cũ (D10) */}
      <Route path="/scan" element={<Navigate to="/upload" replace />} />
      <Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen />} />
      <Route path="/sessions/:sessionId/report" element={<ReportScreen />} />
    </Routes>
  );
}
