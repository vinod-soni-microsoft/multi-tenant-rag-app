import React from "react";

/** Accepts both full DocumentMeta and lightweight RecentUpload records. */
interface DocItem {
  filename: string;
  chunk_count: number;
  /** Present on RecentUpload */
  document_id?: string;
  /** Present on full DocumentMeta */
  id?: string;
  size_bytes?: number;
  status?: string;
}

interface Props {
  documents: DocItem[];
  onDelete?: (filename: string) => void;
}

const DocumentList: React.FC<Props> = ({ documents, onDelete }) => {
  if (documents.length === 0) {
    return <p className="text-sm text-gray-500">No documents uploaded yet.</p>;
  }

  return (
    <ul className="divide-y divide-gray-200">
      {documents.map((doc) => (
        <li
          key={doc.document_id ?? doc.id ?? doc.filename}
          className="flex items-center justify-between py-3"
        >
          <div>
            <p className="font-medium">{doc.filename}</p>
            <p className="text-xs text-gray-500">
              {doc.chunk_count} chunks
              {doc.size_bytes != null &&
                ` · ${(doc.size_bytes / 1024).toFixed(1)} KB`}
              {doc.status && ` · ${doc.status}`}
            </p>
          </div>
          {onDelete && (
            <button
              onClick={() => onDelete(doc.filename)}
              className="text-sm text-red-500 hover:text-red-700"
            >
              Delete
            </button>
          )}
        </li>
      ))}
    </ul>
  );
};

export default DocumentList;