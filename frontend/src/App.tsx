import { Navigate, Route, Routes } from "react-router-dom";
import ScanScreen from "./screens/ScanScreen";
import ConfirmScreen from "./screens/ConfirmScreen";
import ReportScreen from "./screens/ReportScreen";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/scan" replace />} />
      <Route path="/scan" element={<ScanScreen />} />
      <Route path="/sessions/:sessionId/confirm" element={<ConfirmScreen />} />
      <Route path="/sessions/:sessionId/report" element={<ReportScreen />} />
    </Routes>
  );
}
