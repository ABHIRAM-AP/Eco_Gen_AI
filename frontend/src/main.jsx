import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Overview from "./pages/Overview.jsx";
import Rankings from "./pages/Rankings.jsx";
import Simulator from "./pages/Simulator.jsx";
import Policy from "./pages/Policy.jsx";
import Optimization from "./pages/Optimization.jsx";
import { ThemeProvider } from "./components/ThemeProvider.jsx";
import { Layout } from "./components/Layout.jsx";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ThemeProvider>
      <BrowserRouter basename="/dashboard">
        <Layout>
          <Routes>
            <Route path="/" element={<Navigate to="/overview" replace />} />
            <Route path="/overview" element={<Overview />} />
            <Route path="/rankings" element={<Rankings />} />
            <Route path="/simulator" element={<Simulator />} />
            <Route path="/policy" element={<Policy />} />
            <Route path="/optimization" element={<Optimization />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </ThemeProvider>
  </React.StrictMode>
);
