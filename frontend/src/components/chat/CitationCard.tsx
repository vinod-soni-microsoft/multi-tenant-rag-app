import React from "react";
import type { Citation } from "@/types/chat";

interface Props {
  citation: Citation;
}

const CitationCard: React.FC<Props> = ({ citation }) => (
  <div className="rounded border border-gray-300 bg-white p-2 text-sm text-gray-700">
    <p className="font-medium">{citation.filename}</p>
    <p className="mt-1 line-clamp-2 text-xs text-gray-500">{citation.snippet}</p>
  </div>
);

export default CitationCard;