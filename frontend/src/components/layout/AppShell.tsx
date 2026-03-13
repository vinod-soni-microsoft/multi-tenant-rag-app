import React from "react";
import Header from "./Header";
import Sidebar from "./Sidebar";

interface Props {
  children: React.ReactNode;
}

const AppShell: React.FC<Props> = ({ children }) => (
  <div className="flex h-screen flex-col bg-gray-50">
    <Header />
    <div className="flex flex-1 overflow-hidden">
      <Sidebar />
      <main className="flex flex-1 flex-col overflow-hidden">{children}</main>
    </div>
  </div>
);

export default AppShell;