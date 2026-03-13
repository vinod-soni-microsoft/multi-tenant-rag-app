import React from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Provider } from "react-redux";
import store from "@/store/store";
import { AuthProvider } from "@/auth/AuthProvider";
import ErrorBoundary from "@/components/common/ErrorBoundary";
import AppShell from "@/components/layout/AppShell";
import ProtectedRoute from "@/auth/ProtectedRoute";
import LoginPage from "@/pages/LoginPage";
import ChatPage from "@/pages/ChatPage";
import UploadPage from "@/pages/UploadPage";
import DocumentsPage from "@/pages/DocumentsPage";
import SettingsPage from "@/pages/SettingsPage";
import ChatHistoryPage from "@/pages/ChatHistoryPage";

const App: React.FC = () => (
  <Provider store={store}>
    <AuthProvider>
      <ErrorBoundary>
        <BrowserRouter>
          <AppShell>
            <Routes>
              <Route path="/" element={<LoginPage />} />
              <Route
                path="/chat"
                element={
                  <ProtectedRoute>
                    <ChatPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/upload"
                element={
                  <ProtectedRoute>
                    <UploadPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/documents"
                element={
                  <ProtectedRoute>
                    <DocumentsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/settings"
                element={
                  <ProtectedRoute>
                    <SettingsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/chat-history"
                element={
                  <ProtectedRoute>
                    <ChatHistoryPage />
                  </ProtectedRoute>
                }
              />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </ErrorBoundary>
    </AuthProvider>
  </Provider>
);

export default App;