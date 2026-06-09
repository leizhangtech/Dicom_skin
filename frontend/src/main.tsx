import React from "react";
import ReactDOM from "react-dom/client";
import {
  FileText,
  Filter,
  FolderOpen,
  Image as ImageIcon,
  Maximize2,
  Pencil,
  RefreshCcw,
  Save,
  Search,
  Upload,
} from "lucide-react";
import "./styles.css";

type DicomFile = {
  file_name: string;
  size_bytes: number;
  modified_time: number;
};

type MetadataRow = {
  path: string;
  tag: string;
  group: string;
  keyword: string;
  name: string;
  vr: string;
  vm: number | string;
  is_private: boolean;
  value: string;
  depth: number;
};

type Summary = {
  patient_id: string;
  patient_name: string;
  modality: string;
  laterality: string;
  study_date: string;
  study_time: string;
  anatomic_region_code: string;
  anatomic_region_scheme: string;
  anatomic_region: string;
  final_diagnosis_code: string;
  final_diagnosis_scheme: string;
  final_diagnosis: string;
  rows: number;
  columns: number;
  photometric_interpretation: string;
  sop_class_uid: string;
};

type InspectResponse = {
  file_name: string;
  summary: Summary;
  image: {
    mime_type: string;
    data_url: string;
  };
  metadata: MetadataRow[];
};

type FilterMode = "all" | "standard" | "private" | "sequences";
type PageMode = "viewer" | "editor";

type EditorOption = {
  label: string;
  code: string;
  scheme?: string;
  meaning?: string;
};

type EditorOptions = {
  text_editable_tags: Record<string, string>;
  final_diagnosis: EditorOption[];
  laterality: EditorOption[];
  anatomic_region: EditorOption[];
};

const API_BASE = "";
const TEXT_UNSAFE_VRS = new Set(["OB", "OD", "OF", "OL", "OV", "OW", "SQ", "UN"]);

function isTextEditableRow(row: MetadataRow) {
  return row.depth === 0 && row.tag !== "(7FE0,0010)" && !TEXT_UNSAFE_VRS.has(row.vr);
}

function formatBytes(bytes: number) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let index = 0;
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index += 1;
  }
  return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      // keep status text
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

function SummaryPanel({ summary }: { summary: Summary }) {
  const items = [
    ["Patient ID", summary.patient_id],
    ["Final diagnosis", `${summary.final_diagnosis_code} ${summary.final_diagnosis}`.trim()],
    ["Anatomic region", `${summary.anatomic_region_code} ${summary.anatomic_region}`.trim()],
    ["Laterality", summary.laterality],
    ["Modality", summary.modality],
    ["Study date", summary.study_date],
    ["Image size", summary.rows && summary.columns ? `${summary.columns} x ${summary.rows}` : ""],
    ["Photometric", summary.photometric_interpretation],
  ];

  return (
    <aside className="summary-panel">
      <div className="panel-title">
        <FileText size={18} />
        <span>Clinical Summary</span>
      </div>
      <dl>
        {items.map(([label, value]) => (
          <div key={label} className="summary-row">
            <dt>{label}</dt>
            <dd>{value || "-"}</dd>
          </div>
        ))}
      </dl>
    </aside>
  );
}

function MetadataTable({
  rows,
  query,
  filterMode,
  pageMode,
  canEdit,
  editorOptions,
  onTextEdit,
}: {
  rows: MetadataRow[];
  query: string;
  filterMode: FilterMode;
  pageMode: PageMode;
  canEdit: boolean;
  editorOptions: EditorOptions | null;
  onTextEdit: (row: MetadataRow) => void;
}) {
  const normalizedQuery = query.trim().toLowerCase();
  const filteredRows = rows.filter((row) => {
    if (filterMode === "standard" && row.is_private) return false;
    if (filterMode === "private" && !row.is_private) return false;
    if (filterMode === "sequences" && row.vr !== "SQ") return false;
    if (!normalizedQuery) return true;
    return [row.tag, row.keyword, row.name, row.path, row.value, row.vr]
      .join(" ")
      .toLowerCase()
      .includes(normalizedQuery);
  });

  return (
    <section className="metadata-section">
      <div className="table-meta">
        <span>{filteredRows.length} tags</span>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Tag</th>
              <th>Keyword</th>
              <th>Name</th>
              <th>VR</th>
              <th>VM</th>
              <th>Path</th>
              <th>Value</th>
            </tr>
          </thead>
          <tbody>
            {filteredRows.map((row, index) => (
              <tr key={`${row.path}-${index}`} className={row.vr === "SQ" ? "sequence-row" : ""}>
                <td>{row.tag}</td>
                <td>{row.keyword || "-"}</td>
                <td style={{ paddingLeft: `${12 + row.depth * 16}px` }}>{row.name}</td>
                <td>{row.vr}</td>
                <td>{row.vm}</td>
                <td>{row.path}</td>
                <td>
                  <div className="value-cell">
                    <span>{row.value}</span>
                    {pageMode === "editor" &&
                      canEdit &&
                      isTextEditableRow(row) && (
                        <button className="edit-mini" onClick={() => onTextEdit(row)} title="Edit value">
                          <Pencil size={14} />
                        </button>
                      )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function App() {
  const [files, setFiles] = React.useState<DicomFile[]>([]);
  const [selectedFile, setSelectedFile] = React.useState("");
  const [directoryId, setDirectoryId] = React.useState("default");
  const [directoryPath, setDirectoryPath] = React.useState("");
  const [folderInput, setFolderInput] = React.useState("output_derm_dicom");
  const [inspectResult, setInspectResult] = React.useState<InspectResponse | null>(null);
  const [editorOptions, setEditorOptions] = React.useState<EditorOptions | null>(null);
  const [pageMode, setPageMode] = React.useState<PageMode>("viewer");
  const [query, setQuery] = React.useState("");
  const [filterMode, setFilterMode] = React.useState<FilterMode>("all");
  const [fitImage, setFitImage] = React.useState(true);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState("");

  const loadFiles = React.useCallback(async (targetDirectoryId = directoryId) => {
    const params = targetDirectoryId === "default" ? "" : `?directory_id=${encodeURIComponent(targetDirectoryId)}`;
    const data = await fetchJson<{ directory_id: string; directory_path: string; files: DicomFile[] }>(
      `${API_BASE}/api/dicoms${params}`,
    );
    setFiles(data.files);
    setDirectoryId(data.directory_id);
    setDirectoryPath(data.directory_path);
  }, [directoryId]);

  React.useEffect(() => {
    loadFiles("default").catch((err) => setError(err.message));
    fetchJson<EditorOptions>(`${API_BASE}/api/editor/options`)
      .then(setEditorOptions)
      .catch((err) => setError(err.message));
  }, [loadFiles]);

  async function inspectFile(fileName: string) {
    setLoading(true);
    setError("");
    try {
      const params = directoryId === "default" ? "" : `?directory_id=${encodeURIComponent(directoryId)}`;
      const data = await fetchJson<InspectResponse>(`${API_BASE}/api/dicoms/${encodeURIComponent(fileName)}${params}`);
      setInspectResult(data);
      setSelectedFile(fileName);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not inspect DICOM");
    } finally {
      setLoading(false);
    }
  }

  async function loadFolder() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchJson<{ directory_id: string; directory_path: string; files: DicomFile[] }>(
        `${API_BASE}/api/dicoms/directory`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path: folderInput }),
        },
      );
      setDirectoryId(data.directory_id);
      setDirectoryPath(data.directory_path);
      setFiles(data.files);
      setSelectedFile("");
      setInspectResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load DICOM folder");
    } finally {
      setLoading(false);
    }
  }

  async function browseFolder() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchJson<{ directory_id: string; directory_path: string; files: DicomFile[] }>(
        `${API_BASE}/api/folders/pick-dicom-folder`,
      );
      setDirectoryId(data.directory_id);
      setDirectoryPath(data.directory_path);
      setFolderInput(data.directory_path);
      setFiles(data.files);
      setSelectedFile("");
      setInspectResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not browse DICOM folder");
    } finally {
      setLoading(false);
    }
  }

  async function uploadFile(file: File) {
    setLoading(true);
    setError("");
    const formData = new FormData();
    formData.append("file", file);
    try {
      const data = await fetchJson<InspectResponse>(`${API_BASE}/api/dicom/inspect`, {
        method: "POST",
        body: formData,
      });
      setInspectResult(data);
      setSelectedFile("");
      setPageMode("viewer");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not upload DICOM");
    } finally {
      setLoading(false);
    }
  }

  async function saveMetadataEdit(payload: Record<string, string>) {
    if (!selectedFile) {
      setError("Uploaded files can be viewed but cannot be written back. Select a file from Output Files to edit.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await fetchJson<InspectResponse>(
        `${API_BASE}/api/dicoms/${encodeURIComponent(selectedFile)}/metadata${
          directoryId === "default" ? "" : `?directory_id=${encodeURIComponent(directoryId)}`
        }`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        },
      );
      setInspectResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update DICOM metadata");
    } finally {
      setLoading(false);
    }
  }

  function confirmTextEdit(row: MetadataRow) {
    const nextValue = window.prompt(`Edit ${row.keyword || row.tag}`, row.value);
    if (nextValue === null || nextValue === row.value) return;
    const confirmed = window.confirm(
      `Confirm metadata update?\n\nFile: ${selectedFile}\nTag: ${row.tag} ${row.name}\nOld value: ${row.value}\nNew value: ${nextValue}`,
    );
    if (!confirmed) return;
    saveMetadataEdit({ edit_type: "text", tag: row.tag, value: nextValue });
  }

  function confirmChoiceEdit(field: string, label: string, value: string) {
    const confirmed = window.confirm(
      `Confirm metadata update?\n\nFile: ${selectedFile}\nField: ${label}\nNew value: ${value}`,
    );
    if (!confirmed) return;
    saveMetadataEdit({ edit_type: "choice", field, value });
  }

  const activeName = inspectResult?.file_name || "No DICOM selected";
  const canEdit = pageMode === "editor" && Boolean(selectedFile);

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div>
          <h1>{pageMode === "editor" ? "DICOM Editor" : "DICOM Viewer"}</h1>
          <p>{activeName}</p>
        </div>
        <div className="top-actions">
          <div className="segmented page-switch" aria-label="Page mode">
            <button className={pageMode === "viewer" ? "active" : ""} onClick={() => setPageMode("viewer")}>
              Viewer
            </button>
            <button className={pageMode === "editor" ? "active" : ""} onClick={() => setPageMode("editor")}>
              Editor
            </button>
          </div>
          <button className="icon-button" onClick={() => loadFiles().catch((err) => setError(err.message))}>
            <RefreshCcw size={18} />
            Refresh
          </button>
        </div>
      </header>

      <main className="workspace">
        <aside className="file-panel">
          <label className="upload-target">
            <Upload size={22} />
            <span>Upload DICOM</span>
            <input
              type="file"
              accept=".dcm,application/dicom"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) uploadFile(file);
                event.currentTarget.value = "";
              }}
            />
          </label>

          <div className="folder-picker">
            <div className="panel-title compact">
              <FolderOpen size={17} />
              <span>DICOM Folder</span>
            </div>
            <div className="folder-controls">
              <input
                value={folderInput}
                onChange={(event) => setFolderInput(event.target.value)}
                placeholder="output_derm_dicom"
              />
              <button className="icon-button subtle" onClick={browseFolder}>
                Browse
              </button>
              <button className="icon-button subtle" onClick={loadFolder}>
                Load
              </button>
            </div>
            <small title={directoryPath}>{directoryPath || "Default: output_derm_dicom"}</small>
          </div>

          <div className="panel-title compact">
            <FileText size={17} />
            <span>DICOM Files</span>
          </div>
          <div className="file-list">
            {files.length === 0 && <div className="empty-file-list">No DICOM files found.</div>}
            {files.map((file) => (
              <button
                key={file.file_name}
                className={`file-item ${selectedFile === file.file_name ? "active" : ""}`}
                onClick={() => inspectFile(file.file_name)}
              >
                <span>{file.file_name}</span>
                <small>{formatBytes(file.size_bytes)}</small>
              </button>
            ))}
          </div>
        </aside>

        <section className="viewer-column">
          {error && <div className="error-banner">{error}</div>}
          <div className="image-toolbar">
            <div className="panel-title compact">
              <ImageIcon size={17} />
              <span>Image Preview</span>
            </div>
            <button className="icon-button subtle" onClick={() => setFitImage((value) => !value)}>
              <Maximize2 size={17} />
              {fitImage ? "Actual" : "Fit"}
            </button>
          </div>
          <div className={`image-stage ${fitImage ? "fit" : "actual"}`}>
            {loading && <div className="empty-state">Loading DICOM...</div>}
            {!loading && inspectResult?.image?.data_url && (
              <img src={inspectResult.image.data_url} alt={`DICOM preview for ${inspectResult.file_name}`} />
            )}
            {!loading && !inspectResult && <div className="empty-state">Select or upload a DICOM file</div>}
          </div>
        </section>

        {inspectResult ? <SummaryPanel summary={inspectResult.summary} /> : <aside className="summary-panel empty" />}
      </main>

      {pageMode === "editor" && inspectResult && (
        <section className="editor-card">
          <div className="panel-title compact">
            <Save size={17} />
            <span>DICOM Editor</span>
          </div>
          {!selectedFile && (
            <div className="editor-warning">
              Uploaded files are read-only in this viewer. Select a file from Output Files to write metadata changes.
            </div>
          )}
          <div className="editor-fields">
            <label>
              <span>Final Diagnosis ICD-11</span>
              <select
                disabled={!canEdit}
                value={inspectResult.summary.final_diagnosis_code}
                onChange={(event) => confirmChoiceEdit("final_diagnosis", "Final Diagnosis ICD-11", event.target.value)}
              >
                {editorOptions?.final_diagnosis.map((option) => (
                  <option key={option.code} value={option.code}>
                    {option.code} - {option.meaning}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Anatomic Region</span>
              <select
                disabled={!canEdit}
                value={inspectResult.summary.anatomic_region_code}
                onChange={(event) => confirmChoiceEdit("anatomic_region", "Anatomic Region", event.target.value)}
              >
                {editorOptions?.anatomic_region.map((option) => (
                  <option key={option.code} value={option.code}>
                    {option.code} - {option.meaning}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Laterality</span>
              <select
                disabled={!canEdit}
                value={inspectResult.summary.laterality}
                onChange={(event) => confirmChoiceEdit("laterality", "Laterality", event.target.value)}
              >
                {editorOptions?.laterality.map((option) => (
                  <option key={option.code} value={option.code}>
                    {option.code} - {option.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>
      )}

      <section className="metadata-card">
        <div className="metadata-controls">
          <div className="search-box">
            <Search size={17} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search tags, values, paths"
            />
          </div>
          <div className="segmented" aria-label="Metadata filter">
            {(["all", "standard", "private", "sequences"] as FilterMode[]).map((mode) => (
              <button
                key={mode}
                className={filterMode === mode ? "active" : ""}
                onClick={() => setFilterMode(mode)}
              >
                {mode === "all" ? "All" : mode === "standard" ? "Standard" : mode === "private" ? "Private" : "SQ"}
              </button>
            ))}
          </div>
          <div className="filter-label">
            <Filter size={16} />
            <span>{inspectResult?.metadata.length || 0} total</span>
          </div>
        </div>
        {inspectResult ? (
          <MetadataTable
            rows={inspectResult.metadata}
            query={query}
            filterMode={filterMode}
            pageMode={pageMode}
            canEdit={Boolean(selectedFile)}
            editorOptions={editorOptions}
            onTextEdit={confirmTextEdit}
          />
        ) : (
          <div className="empty-table">Metadata will appear after a DICOM file is loaded.</div>
        )}
      </section>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(<App />);
