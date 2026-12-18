import { Link, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { RequireAuth } from "./components/ui";
import Home from "./pages/Home";
import PlanRoute from "./pages/PlanRoute";
import Campus3D from "./pages/Campus3D";
import Closures from "./pages/Closures";
import Account from "./pages/Account";
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import { ForgotPassword, ResetPassword } from "./pages/auth/PasswordReset";
import AdminOverview from "./pages/admin/AdminOverview";
import AdminReports from "./pages/admin/AdminReports";
import AdminClosures from "./pages/admin/AdminClosures";
import AdminUsers from "./pages/admin/AdminUsers";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password/:uid/:token" element={<ResetPassword />} />
      <Route element={<Layout />}>
        <Route path="/" element={<Home />} />
        <Route path="/plan" element={<PlanRoute />} />
        <Route path="/campus-3d" element={<Campus3D />} />
        <Route path="/closures" element={<Closures />} />
        <Route path="/account" element={<RequireAuth><Account /></RequireAuth>} />
        <Route path="/dashboard" element={<RequireAuth admin><AdminOverview /></RequireAuth>} />
        <Route path="/dashboard/reports" element={<RequireAuth admin><AdminReports /></RequireAuth>} />
        <Route path="/dashboard/closures" element={<RequireAuth admin><AdminClosures /></RequireAuth>} />
        <Route path="/dashboard/users" element={<RequireAuth admin><AdminUsers /></RequireAuth>} />
        <Route path="*" element={<div className="card max-w-lg p-8"><h1 className="text-2xl font-bold">Page not found</h1><p className="mt-2"><Link to="/" className="font-bold text-navy-600 hover:underline">Go to the home page</Link></p></div>} />
      </Route>
    </Routes>
  );
}
