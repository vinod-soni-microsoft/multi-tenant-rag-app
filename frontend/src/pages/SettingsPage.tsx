import React from "react";
import ThreadStoreToggle from "@/components/settings/ThreadStoreToggle";

const SettingsPage: React.FC = () => (
  <div className="flex flex-1 flex-col overflow-y-auto p-6">
    <h1 className="mb-6 text-2xl font-bold text-gray-900">Settings</h1>
    <div className="max-w-xl space-y-6">
      <ThreadStoreToggle />
    </div>
  </div>
);

export default SettingsPage;
