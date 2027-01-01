import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Overview from "./pages/Overview.jsx";
import Rankings from "./pages/Rankings.jsx";
import Simulator from "./pages/Simulator.jsx";
import Policy from "./pages/Policy.jsx";
import Optimization from "./pages/Optimization.jsx";
import Login from "./pages/Login.jsx";
import EmployeeDashboard from "./pages/EmployeeDashboard.jsx";
import AdminDashboard from "./pages/AdminDashboard.jsx";
import { ThemeProvider } from "./components/ThemeProvider.jsx";
import { Layout } from "./components/Layout.jsx";
import "./styles.css";

function AuthenticatedRoute({ children, adminOnly = false }) {
  const token = localStorage.getItem("token");
  const userStr = localStorage.getItem("user");

  if (!token || !userStr) {
    return <Login />;
  }

  const user = JSON.parse(userStr);

  if (adminOnly && user.role !== "admin") {
    return <Navigate to="/" replace />;
  }

  if (!adminOnly && user.role !== "employee") {
    return <Navigate to="/admin" replace />;
  }

  return children;
}

function AppRoutes() {
  return (
    <BrowserRouter basename="/dashboard">
      <ThemeProvider>
        <Layout>
          <Routes>
            {/* Login route - always show login screen */}
            <Route path="/login" element={<Login />} />
            <Route path="/" element={<Login />} />

            {/* Authenticated routes */}
            <Route path="/overview" element={
              <AuthenticatedRoute><Overview /></AuthenticatedRoute>
            } />
            <Route path="/rankings" element={
              <AuthenticatedRoute><Rankings /></AuthenticatedRoute>
            } />
            <Route path="/simulator" element={
              <AuthenticatedRoute><Simulator /></AuthenticatedRoute>
            } />
            <Route path="/policy" element={
              <AuthenticatedRoute><Policy /></AuthenticatedRoute>
            } />
            <Route path="/optimization" element={
              <AuthenticatedRoute><Optimization /></AuthenticatedRoute>
            } />

            {/* Employee Dashboard - for employees only */}
            <Route path="/employee" element={
              <AuthenticatedRoute><EmployeeDashboard /></AuthenticatedRoute>
            } />

            {/* Admin Dashboard - for admins only */}
            <Route path="/admin" element={
              <AuthenticatedRoute adminOnly><AdminDashboard /></AuthenticatedRoute>
            } />

            {/* Employee detail view for admin */}
            <Route path="/employee/:id" element={
              <AuthenticatedRoute adminOnly><AdminDashboard /></AuthenticatedRoute>
            } />
          </Routes>
        </Layout>
      </ThemeProvider>
    </BrowserRouter>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <AppRoutes />
  </React.StrictMode>
);