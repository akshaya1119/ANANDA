import { useState } from 'react';
import {
  X,
  Upload,
  FileSpreadsheet,
  ClipboardPaste,
  CheckCircle2,
  AlertTriangle,
  Download,
  RefreshCw,
  ArrowRight,
} from 'lucide-react';
import API from '@/services/api';

export default function ImportMasterModal({ master, onClose, onImported }) {
  const [inputTab, setInputTab] = useState('file'); // 'file' | 'paste'
  const [selectedFile, setSelectedFile] = useState(null);
  const [rawText, setRawText] = useState('');
  const [mode, setMode] = useState('upsert'); // 'upsert' | 'insert_skip'

  const [previewLoading, setPreviewLoading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [previewData, setPreviewData] = useState(null);
  const [importResult, setImportResult] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  const handleDownloadTemplate = async (fmt) => {
    try {
      const res = await API.get(`/masters/${master.key}/template?format=${fmt}`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${master.key}_template.${fmt}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err.response?.data?.Message || 'Failed to download template.');
    }
  };

  const handleLoadSamplePaste = () => {
    if (!master.fields?.length) return;
    const headers = master.fields.map((f) => f.name).join('\t');
    const sample = master.sampleRow
      ? master.fields
          .map((f) => {
            const v = master.sampleRow[f.name];
            return v === null || v === undefined ? 'NULL' : String(v);
          })
          .join('\t')
      : '';
    setRawText(sample ? `${headers}\n${sample}` : headers);
    setPreviewData(null);
    setImportResult(null);
    setErrorMsg('');
  };

  const buildFormData = (includeMode = false) => {
    const fd = new FormData();
    if (inputTab === 'file') {
      if (!selectedFile) {
        throw new Error('Please choose a CSV, TSV, or Excel (.xlsx) file.');
      }
      fd.append('file', selectedFile);
    } else {
      if (!rawText.trim()) {
        throw new Error('Please paste tab-separated or comma-separated rows.');
      }
      fd.append('raw_text', rawText);
    }
    if (includeMode) {
      fd.append('mode', mode);
    }
    return fd;
  };

  const handlePreview = async () => {
    setErrorMsg('');
    setImportResult(null);
    setPreviewLoading(true);
    try {
      const fd = buildFormData(false);
      const res = await API.post(`/masters/${master.key}/import/preview`, fd);
      setPreviewData(res.data);
    } catch (err) {
      setPreviewData(null);
      setErrorMsg(
        err.response?.data?.Message || err.message || 'Failed to parse import data.'
      );
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleImport = async () => {
    setErrorMsg('');
    setImporting(true);
    try {
      const fd = buildFormData(true);
      const res = await API.post(`/masters/${master.key}/import`, fd);
      setImportResult(res.data);
      if (onImported) {
        onImported();
      }
    } catch (err) {
      setErrorMsg(err.response?.data?.Message || err.message || 'Import failed.');
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
      <div className="bg-white rounded-xl border border-slate-200 shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50/70">
          <div>
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <FileSpreadsheet size={18} className="text-indigo-600" />
              Import Data — {master.title}
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Table: <code className="font-mono text-indigo-700">{master.tableName}</code> &bull; Primary Key:{' '}
              <code className="font-mono text-slate-700">{master.pkField}</code> &bull; {master.fields.length} columns
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 transition-colors cursor-pointer"
          >
            <X size={18} />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto space-y-5 flex-1">
          {/* Template Download Banner */}
          <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-lg bg-indigo-50/70 border border-indigo-200/80">
            <div className="text-xs text-indigo-950">
              <span className="font-semibold">Need a sample format?</span> Download a pre-formatted template with exact headers and sample data.
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => handleDownloadTemplate('xlsx')}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-white border border-indigo-200 text-indigo-700 hover:bg-indigo-100/60 text-xs font-semibold transition-colors cursor-pointer"
              >
                <Download size={14} /> Excel (.xlsx)
              </button>
              <button
                type="button"
                onClick={() => handleDownloadTemplate('csv')}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-white border border-indigo-200 text-indigo-700 hover:bg-indigo-100/60 text-xs font-semibold transition-colors cursor-pointer"
              >
                <Download size={14} /> CSV (.csv)
              </button>
            </div>
          </div>

          {/* Input Source Tabs */}
          <div className="flex items-center justify-between flex-wrap gap-3">
            <div className="inline-flex rounded-lg bg-slate-100 p-1 border border-slate-200">
              <button
                type="button"
                onClick={() => {
                  setInputTab('file');
                  setPreviewData(null);
                  setImportResult(null);
                  setErrorMsg('');
                }}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-md text-xs font-semibold transition-all cursor-pointer ${
                  inputTab === 'file'
                    ? 'bg-white text-indigo-700 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Upload size={14} /> Upload File (.xlsx / .csv / .tsv)
              </button>
              <button
                type="button"
                onClick={() => {
                  setInputTab('paste');
                  setPreviewData(null);
                  setImportResult(null);
                  setErrorMsg('');
                }}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-md text-xs font-semibold transition-all cursor-pointer ${
                  inputTab === 'paste'
                    ? 'bg-white text-indigo-700 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <ClipboardPaste size={14} /> Paste from Excel / SSMS
              </button>
            </div>

            {/* Duplicate / Conflict Mode */}
            <div className="flex items-center gap-2 text-xs">
              <span className="font-semibold text-slate-600">If PK exists:</span>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="px-2.5 py-1.5 rounded-md border border-slate-300 bg-white text-slate-800 font-medium focus:outline-none focus:border-indigo-500"
              >
                <option value="upsert">Upsert (Insert new & Update existing)</option>
                <option value="insert_skip">Insert Only (Skip existing)</option>
              </select>
            </div>
          </div>

          {/* Upload or Paste Area */}
          {inputTab === 'file' ? (
            <label className="flex flex-col items-center justify-center p-8 border-2 border-dashed border-slate-300 hover:border-indigo-400 rounded-xl bg-slate-50/70 hover:bg-indigo-50/30 transition-colors cursor-pointer">
              <Upload size={28} className="text-indigo-500 mb-2" />
              <span className="text-sm font-semibold text-slate-800">
                {selectedFile ? selectedFile.name : 'Click to select an Excel (.xlsx), CSV, or TSV file'}
              </span>
              <span className="text-xs text-slate-500 mt-1">
                {selectedFile
                  ? `${(selectedFile.size / 1024).toFixed(1)} KB selected`
                  : 'First row must contain column headers (case-insensitive). "NULL" values are handled automatically.'}
              </span>
              <input
                type="file"
                accept=".xlsx,.xlsm,.csv,.tsv,.txt"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0] || null;
                  setSelectedFile(f);
                  setPreviewData(null);
                  setImportResult(null);
                  setErrorMsg('');
                }}
              />
            </label>
          ) : (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-600">
                  Paste tab-separated or comma-separated rows including header row:
                </span>
                <button
                  type="button"
                  onClick={handleLoadSamplePaste}
                  className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 cursor-pointer"
                >
                  Load Sample Row
                </button>
              </div>
              <textarea
                rows={7}
                value={rawText}
                onChange={(e) => {
                  setRawText(e.target.value);
                  setPreviewData(null);
                  setImportResult(null);
                }}
                placeholder={`Paste header row and data rows here...\nExample:\n${master.fields.slice(0, 6).map((f) => f.name).join('\t')}`}
                className="w-full p-3 rounded-lg border border-slate-300 font-mono text-xs text-slate-800 bg-slate-50 focus:bg-white focus:outline-none focus:border-indigo-500"
              />
            </div>
          )}

          {/* Error Banner */}
          {errorMsg && (
            <div className="p-3.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-start gap-2">
              <AlertTriangle size={16} className="shrink-0 mt-0.5 text-rose-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Preview Results */}
          {previewData && !importResult && (
            <div className="space-y-3 p-4 rounded-xl border border-slate-200 bg-slate-50">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-3 text-xs">
                  <span className="px-2.5 py-1 rounded-full bg-indigo-100 text-indigo-800 font-semibold">
                    {previewData.totalRows} rows detected
                  </span>
                  <span className="px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                    {previewData.matchedColumns.length} matched columns
                  </span>
                  {previewData.unmappedColumns?.length > 0 && (
                    <span className="px-2.5 py-1 rounded-full bg-amber-100 text-amber-800 font-semibold">
                      {previewData.unmappedColumns.length} ignored columns
                    </span>
                  )}
                  {previewData.errorCount > 0 && (
                    <span className="px-2.5 py-1 rounded-full bg-rose-100 text-rose-800 font-semibold">
                      {previewData.errorCount} row warnings
                    </span>
                  )}
                </div>
                <span className="text-[11px] uppercase font-semibold text-slate-500">
                  Format: {previewData.format}
                </span>
              </div>

              {previewData.unmappedColumns?.length > 0 && (
                <p className="text-[11px] text-amber-800">
                  Unmapped columns (will be skipped): {previewData.unmappedColumns.join(', ')}
                </p>
              )}

              {previewData.rowErrors?.length > 0 && (
                <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 max-h-28 overflow-y-auto text-[11px] text-rose-800 space-y-1">
                  {previewData.rowErrors.map((re, idx) => (
                    <div key={idx}>
                      <span className="font-semibold">Row {re.row}:</span> {re.errors.join('; ')}
                    </div>
                  ))}
                </div>
              )}

              {previewData.previewRows?.length > 0 && (
                <div className="overflow-x-auto border border-slate-200 rounded-lg bg-white max-h-56">
                  <table className="w-full text-left border-collapse text-[11px]">
                    <thead className="bg-slate-100 sticky top-0">
                      <tr>
                        {previewData.matchedColumns.slice(0, 12).map((col) => (
                          <th key={col} className="px-2.5 py-2 font-semibold text-slate-700 border-b border-slate-200 whitespace-nowrap">
                            {col}
                          </th>
                        ))}
                        {previewData.matchedColumns.length > 12 && (
                          <th className="px-2.5 py-2 font-semibold text-slate-400 border-b border-slate-200 whitespace-nowrap">
                            +{previewData.matchedColumns.length - 12} more
                          </th>
                        )}
                      </tr>
                    </thead>
                    <tbody>
                      {previewData.previewRows.map((row, rIdx) => (
                        <tr key={rIdx} className="border-b border-slate-100 last:border-0">
                          {previewData.matchedColumns.slice(0, 12).map((col) => (
                            <td key={col} className="px-2.5 py-1.5 text-slate-700 whitespace-nowrap max-w-[180px] truncate">
                              {row[col] === null || row[col] === undefined ? (
                                <span className="text-slate-400 italic">NULL</span>
                              ) : (
                                String(row[col])
                              )}
                            </td>
                          ))}
                          {previewData.matchedColumns.length > 12 && (
                            <td className="px-2.5 py-1.5 text-slate-400">...</td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Import Result Summary */}
          {importResult && (
            <div className="p-4 rounded-xl border border-emerald-200 bg-emerald-50/70 space-y-3">
              <div className="flex items-center gap-2 text-emerald-900 font-bold text-sm">
                <CheckCircle2 size={18} className="text-emerald-600" />
                Import Completed
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-center">
                <div className="p-2.5 rounded-lg bg-white border border-slate-200">
                  <div className="text-[11px] text-slate-500 font-medium">Total Rows</div>
                  <div className="text-lg font-bold text-slate-900">{importResult.totalRows}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white border border-emerald-200">
                  <div className="text-[11px] text-emerald-700 font-medium">Inserted</div>
                  <div className="text-lg font-bold text-emerald-700">{importResult.inserted}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white border border-indigo-200">
                  <div className="text-[11px] text-indigo-700 font-medium">Updated</div>
                  <div className="text-lg font-bold text-indigo-700">{importResult.updated}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white border border-amber-200">
                  <div className="text-[11px] text-amber-700 font-medium">Skipped</div>
                  <div className="text-lg font-bold text-amber-700">{importResult.skipped}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white border border-rose-200">
                  <div className="text-[11px] text-rose-700 font-medium">Failed</div>
                  <div className="text-lg font-bold text-rose-700">{importResult.failed}</div>
                </div>
              </div>
              {importResult.errors?.length > 0 && (
                <div className="p-2.5 rounded-lg bg-white border border-rose-200 max-h-32 overflow-y-auto text-[11px] text-rose-800 space-y-1">
                  {importResult.errors.map((errItem, idx) => (
                    <div key={idx}>
                      <span className="font-semibold">Row {errItem.row}:</span> {errItem.errors.join('; ')}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex items-center justify-end gap-2.5">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-100 text-xs font-semibold cursor-pointer"
          >
            {importResult ? 'Done' : 'Cancel'}
          </button>

          {!importResult && (
            <>
              <button
                type="button"
                onClick={handlePreview}
                disabled={previewLoading || importing}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-indigo-300 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 text-xs font-semibold disabled:opacity-50 cursor-pointer"
              >
                {previewLoading ? <RefreshCw size={14} className="animate-spin" /> : null}
                Preview & Validate
              </button>

              <button
                type="button"
                onClick={handleImport}
                disabled={importing || previewLoading}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-sm disabled:opacity-50 cursor-pointer"
              >
                {importing ? <RefreshCw size={14} className="animate-spin" /> : <ArrowRight size={14} />}
                {previewData ? `Import ${previewData.totalRows} Rows` : 'Import Now'}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
