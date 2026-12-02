import { Navigate, Route, Routes } from "react-router-dom";
import HomeScreen from "./screens/HomeScreen";
import UploadScreen from "./screens/UploadScreen";
import ConfirmScreen from "./screens/ConfirmScreen";
import ReportScreen from "./screens/ReportScreen";
import HistoryScreen from "./screens/HistoryScreen";
import HistoryDetailScreen from "./screens/HistoryDetailScreen";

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
      {/* Tài khoản + lịch sử (ADR 0004) */}
      <Route path="/history" element={<HistoryScreen />} />
      <Route path="/history/:analysisId" element={<HistoryDetailScreen />} />
    </Routes>
  );
}
