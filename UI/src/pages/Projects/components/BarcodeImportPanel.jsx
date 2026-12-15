import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Upload,
  FileCode,
  Eye,
  AlertCircle,
  CheckCircle2,
  Search,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-react';
import API from '@/services/api';

const FALLBACK_PRESETS = [
  {
    key: 'NEP_FLAP',
    label: 'NEP_FLAP (Barcode @41, Paper @41, RollNo @52)',
    description: 'Standard NEP flap layout: BARCODE(41,11), PAPER_CODE(41,6), ROLLNO(52,12)',
    barcode_start: 41,
    barcode_length: 11,
    paper_code_start: 41,
    paper_code_length: 6,
    rollno_start: 52,
    rollno_length: 12,
    min_line_length: 63,
  },
  {
    key: 'DATA_94',
    label: 'DATA_94 (Barcode @41, Paper @71, RollNo @77)',
    description: '94+ char layout: BARCODE(41,11), PAPER_CODE(71,6), ROLLNO(77,12)',
    barcode_start: 41,
    barcode_length: 11,
    paper_code_start: 71,
    paper_code_length: 6,
    rollno_start: 77,
    rollno_length: 12,
    min_line_length: 88,
  },
  {
    key: 'DATA_102',
    label: 'DATA_102 (Barcode @41, Paper @80, RollNo @86)',
    description: '102+ char layout: BARCODE(41,11), PAPER_CODE(80,6), ROLLNO(86,12)',
    barcode_start: 41,
    barcode_length: 11,
    paper_code_start: 80,
    paper_code_length: 6,
    rollno_start: 86,
    rollno_length: 12,
    min_line_length: 97,
  },
  {
    key: 'DATA_131',
    label: 'DATA_131 (Barcode @41, Paper @109, RollNo @115)',
    description: '131+ char layout: BARCODE(41,11), PAPER_CODE(109,6), ROLLNO(115,12)',
    barcode_start: 41,
    barcode_length: 11,
    paper_code_start: 109,
    paper_code_length: 6,
    rollno_start: 115,
    rollno_length: 12,
    min_line_length: 126,
  },
];

function RawSlicePreview({ text, fmt }) {
  const bStart = Math.max(0, Number(fmt.barcode_start || 1) - 1);
  const bEnd = bStart + Math.max(0, Number(fmt.barcode_length || 0));
  const pStart = Math.max(0, Number(fmt.paper_code_start || 1) - 1);
  const pEnd = pStart + Math.max(0, Number(fmt.paper_code_length || 0));
  const rStart = Math.max(0, Number(fmt.rollno_start || 1) - 1);
  const rEnd = rStart + Math.max(0, Number(fmt.rollno_length || 0));

  const chars = Array.from(text || '');
  return (
    <span className="font-mono text-[11px] whitespace-pre">
      {chars.map((ch, idx) => {
        const inBarcode = idx >= bStart && idx < bEnd;
        const inPaper = idx >= pStart && idx < pEnd;
        const inRoll = idx >= rStart && idx < rEnd;
        let cls = 'text-slate-500';
        if (inPaper && inBarcode) {
          cls = 'bg-emerald-100 text-emerald-900 font-bold border-b-2 border-indigo-600';
        } else if (inPaper) {
          cls = 'bg-emerald-100 text-emerald-900 font-bold';
        } else if (inBarcode) {
          cls = 'bg-indigo-100 text-indigo-900 font-bold';
        } else if (inRoll) {
          cls = 'bg-amber-100 text-amber-900 font-bold';
        }
        return (
          <span key={idx} className={cls}>
            {ch}
          </span>
        );
      })}
    </span>
  );
}

export default function BarcodeImportPanel({ project }) {
  const projectId = project?.ID;
  const [presets, setPresets] = useState(FALLBACK_PRESETS);
  const [selectedPresetKey, setSelectedPresetKey] = useState('NEP_FLAP');
  const [formatConfig, setFormatConfig] = useState({
    preset: 'NEP_FLAP',
    barcode_start: 41,
    barcode_length: 11,
    paper_code_start: 41,
    paper_code_length: 6,
    rollno_start: 52,
    rollno_length: 12,
  });

  const [datFile, setDatFile] = useState(null);
  const [previewData, setPreviewData] = useState(null);
  const [previewFilter, setPreviewFilter] = useState('ALL');
  const [importSummary, setImportSummary] = useState(null);

  const [barcodes, setBarcodes] = useState([]);
  const [totalBarcodes, setTotalBarcodes] = useState(0);
  const [search, setSearch] = useState('');

  const [previewing, setPreviewing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadFormatsAndBarcodes = useCallback(async () => {
    if (!projectId) return;
    try {
      const [fmtRes, bcRes] = await Promise.all([
        API.get(`/projects/${projectId}/barcodes/dat-formats`),
        API.get(`/projects/${projectId}/barcodes`, {
          params: { search: search || undefined, pageSize: 100 },
        }),
      ]);
      if (Array.isArray(fmtRes.data?.Presets) && fmtRes.data.Presets.length > 0) {
        setPresets(fmtRes.data.Presets);
      }
      if (fmtRes.data?.ProjectDefault) {
        const def = fmtRes.data.ProjectDefault;
        const pKey = def.preset || 'NEP_FLAP';
        setSelectedPresetKey(pKey);
        setFormatConfig({
          preset: pKey,
          barcode_start: def.barcode_start ?? 41,
          barcode_length: def.barcode_length ?? 11,
          paper_code_start: def.paper_code_start ?? 41,
          paper_code_length: def.paper_code_length ?? 6,
          rollno_start: def.rollno_start ?? 52,
          rollno_length: def.rollno_length ?? 12,
        });
      }
      setBarcodes(bcRes.data?.Items || []);
      setTotalBarcodes(bcRes.data?.Total || 0);
    } catch (e) {
      console.error(e);
    }
  }, [projectId, search]);

  useEffect(() => {
    loadFormatsAndBarcodes();
  }, [loadFormatsAndBarcodes]);

  const runPreview = useCallback(
    async (fileObj, fmtObj) => {
      if (!projectId || !fileObj) return;
      setPreviewing(true);
      setMsg({ type: '', text: '' });
      try {
        const fd = new FormData();
        fd.append('file', fileObj);
        fd.append('formatConfig', JSON.stringify(fmtObj));
        const res = await API.post(`/projects/${projectId}/barcodes/preview-dat`, fd);
        setPreviewData(res.data);
      } catch (err) {
        setPreviewData(null);
        setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to preview DAT file.' });
      } finally {
        setPreviewing(false);
      }
    },
    [projectId]
  );

  const handleSelectPreset = (key) => {
    setSelectedPresetKey(key);
    setImportSummary(null);
    if (key === 'CUSTOM') {
      const nextFmt = { ...formatConfig, preset: 'CUSTOM' };
      setFormatConfig(nextFmt);
      if (datFile) runPreview(datFile, nextFmt);
      return;
    }
    const found = presets.find((p) => p.key === key);
    if (found) {
      const nextFmt = {
        preset: found.key,
        barcode_start: found.barcode_start,
        barcode_length: found.barcode_length,
        paper_code_start: found.paper_code_start,
        paper_code_length: found.paper_code_length,
        rollno_start: found.rollno_start,
        rollno_length: found.rollno_length,
      };
      setFormatConfig(nextFmt);
      if (datFile) runPreview(datFile, nextFmt);
    }
  };

  const handleFileChange = (fileObj) => {
    setDatFile(fileObj);
    setImportSummary(null);
    if (fileObj) {
      runPreview(fileObj, formatConfig);
    } else {
      setPreviewData(null);
    }
  };

  const handleImport = async () => {
    if (!datFile) return;
    setMsg({ type: '', text: '' });
    setImporting(true);
    try {
      const fd = new FormData();
      fd.append('file', datFile);
      fd.append('formatConfig', JSON.stringify(formatConfig));
      const res = await API.post(`/projects/${projectId}/barcodes/import-dat`, fd);
      setImportSummary(res.data);
      setMsg({
        type: 'success',
        text: `Imported ${res.data.ImportedCount} barcode record(s) using format ${res.data.Format?.preset || selectedPresetKey}.`,
      });
      await runPreview(datFile, formatConfig);
      await loadFormatsAndBarcodes();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'DAT import failed.' });
    } finally {
      setImporting(false);
    }
  };

  const filteredPreviewRows = useMemo(() => {
    const rows = previewData?.PreviewRows || [];
    if (previewFilter === 'ALL') return rows;
    return rows.filter((r) => r.Status === previewFilter);
  }, [previewData, previewFilter]);

  const minLineLen = Math.max(
    Number(formatConfig.barcode_start || 1) - 1 + Number(formatConfig.barcode_length || 0),
    Number(formatConfig.paper_code_start || 1) - 1 + Number(formatConfig.paper_code_length || 0),
    Number(formatConfig.rollno_start || 1) - 1 + Number(formatConfig.rollno_length || 0)
  );

  return (
    <div className="space-y-6">
      {msg.text && (
        <div
          className={`flex items-center gap-2 px-4 py-3 rounded-lg text-sm border ${
            msg.type === 'error'
              ? 'bg-rose-50 border-rose-200 text-rose-700'
              : 'bg-emerald-50 border-emerald-200 text-emerald-700'
          }`}
        >
          {msg.type === 'error' ? <AlertCircle size={16} /> : <CheckCircle2 size={16} />}
          <span>{msg.text}</span>
        </div>
      )}

      {/* Step 1 & 2: Select DAT file + Extraction Format & Format Viewer */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2">
            <FileCode size={18} className="text-indigo-600" />
            <div>
              <h3 className="text-base font-bold text-slate-900">
                Barcode Import (.DAT File Extraction)
              </h3>
              <p className="text-xs text-slate-500">
                Select a .DAT file, choose &amp; inspect an extraction format, preview extracted rows, and import into Barcodes for Project #{projectId}.
              </p>
            </div>
          </div>
          <span className="text-[11px] px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 font-semibold border border-indigo-100">
            Project ID: {projectId} (Imports all records; Folder mapped during Image Correction)
          </span>
        </div>

        {/* File Picker */}
        <div className="flex flex-wrap items-center gap-3">
          <input
            type="file"
            accept=".dat,.txt,.csv"
            onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
            className="text-xs file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-700 file:font-semibold cursor-pointer"
          />
          {datFile && (
            <button
              type="button"
              disabled={previewing}
              onClick={() => runPreview(datFile, formatConfig)}
              className="px-3.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              {previewing ? <RefreshCw size={13} className="animate-spin" /> : <Eye size={13} />}
              Preview Extraction
            </button>
          )}
          {previewData && (
            <button
              type="button"
              disabled={importing || previewing || previewData.TotalLines === 0}
              onClick={handleImport}
              className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {importing ? <RefreshCw size={13} className="animate-spin" /> : <Upload size={13} />}
              Import All {previewData.TotalLines} Record(s)
            </button>
          )}
        </div>

        {/* Extraction Format Selector Cards */}
        <div className="space-y-2">
          <div className="text-xs font-bold text-slate-700 uppercase tracking-wide">
            Select Extraction Format
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3">
            {presets.map((p) => {
              const active = selectedPresetKey === p.key;
              return (
                <button
                  type="button"
                  key={p.key}
                  onClick={() => handleSelectPreset(p.key)}
                  className={`text-left p-3 rounded-xl border transition-all cursor-pointer ${
                    active
                      ? 'border-indigo-600 bg-indigo-50/70 ring-1 ring-indigo-600'
                      : 'border-slate-200 hover:border-slate-300 bg-white'
                  }`}
                >
                  <div className="text-xs font-bold text-slate-900">{p.key}</div>
                  <div className="text-[11px] text-slate-600 mt-1 font-mono">
                    BC: {p.barcode_start}({p.barcode_length}) &bull; PC: {p.paper_code_start}({p.paper_code_length}) &bull; RN: {p.rollno_start}({p.rollno_length})
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">
                    Min line: {p.min_line_length} chars
                  </div>
                </button>
              );
            })}
            <button
              type="button"
              onClick={() => handleSelectPreset('CUSTOM')}
              className={`text-left p-3 rounded-xl border transition-all cursor-pointer ${
                selectedPresetKey === 'CUSTOM'
                  ? 'border-indigo-600 bg-indigo-50/70 ring-1 ring-indigo-600'
                  : 'border-slate-200 hover:border-slate-300 bg-white'
              }`}
            >
              <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
                <SlidersHorizontal size={13} /> CUSTOM
              </div>
              <div className="text-[11px] text-slate-600 mt-1">
                Edit 1-based SUBSTRING start &amp; length manually
              </div>
            </button>
          </div>
        </div>

        {/* Format Viewer */}
        <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-slate-800">
              Format Specification ({selectedPresetKey}) — 1-Based SUBSTRING Offsets
            </span>
            <span className="text-[11px] font-mono text-slate-500">
              Min Line Length: {minLineLen} chars &bull; Imports ALL lines (Valid, Duplicate &amp; Invalid) ordered by BARCODE
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {[
              ['BARCODE', 'barcode_start', 'barcode_length', 'border-indigo-200 bg-indigo-50/60 text-indigo-900'],
              ['PAPER_CODE', 'paper_code_start', 'paper_code_length', 'border-emerald-200 bg-emerald-50/60 text-emerald-900'],
              ['ROLLNO', 'rollno_start', 'rollno_length', 'border-amber-200 bg-amber-50/60 text-amber-900'],
            ].map(([field, startKey, lenKey, cls]) => (
              <div key={field} className={`p-3 rounded-lg border ${cls} space-y-2`}>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold">{field}</span>
                  <span className="text-[11px] font-mono">
                    SUBSTRING(line, {formatConfig[startKey]}, {formatConfig[lenKey]})
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[10px] font-semibold opacity-75">Start (1-based)</label>
                    <input
                      type="number"
                      min={1}
                      disabled={selectedPresetKey !== 'CUSTOM'}
                      value={formatConfig[startKey]}
                      onChange={(e) =>
                        setFormatConfig((prev) => ({ ...prev, [startKey]: Number(e.target.value || 1) }))
                      }
                      className="w-full px-2 py-1 text-xs font-mono rounded border border-slate-300 bg-white disabled:bg-white/60"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-semibold opacity-75">Length</label>
                    <input
                      type="number"
                      min={1}
                      disabled={selectedPresetKey !== 'CUSTOM'}
                      value={formatConfig[lenKey]}
                      onChange={(e) =>
                        setFormatConfig((prev) => ({ ...prev, [lenKey]: Number(e.target.value || 1) }))
                      }
                      className="w-full px-2 py-1 text-xs font-mono rounded border border-slate-300 bg-white disabled:bg-white/60"
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Live Preview Results */}
        {previewData && (
          <div className="space-y-4 pt-1">
            {/* Summary Metrics */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                ['Total Lines (Will Import All)', previewData.TotalLines, 'bg-slate-50 text-slate-800'],
                ['Clean / Valid', previewData.ReadyCount, 'bg-emerald-50 text-emerald-700'],
                ['Duplicates (In Preview)', previewData.DuplicateCount, 'bg-amber-50 text-amber-700'],
                ['Invalid (* / Short, In Preview)', previewData.InvalidCount, 'bg-rose-50 text-rose-700'],
              ].map(([lbl, val, cls]) => (
                <div key={lbl} className={`p-3 rounded-lg border border-slate-200 ${cls}`}>
                  <div className="text-[11px] font-medium">{lbl}</div>
                  <div className="text-lg font-bold">{val}</div>
                </div>
              ))}
            </div>

            {/* Raw Line Slice Visualizer */}
            {previewData.RawSampleLines?.length > 0 && (
              <div className="p-3 rounded-lg border border-slate-200 bg-white space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold text-slate-600">
                  <span>Raw DAT Line Highlight (first {previewData.RawSampleLines.length} lines)</span>
                  <div className="flex items-center gap-3">
                    <span className="inline-flex items-center gap-1">
                      <span className="w-2.5 h-2.5 rounded bg-indigo-200 inline-block" /> BARCODE
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="w-2.5 h-2.5 rounded bg-emerald-200 inline-block" /> PAPER_CODE
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="w-2.5 h-2.5 rounded bg-amber-200 inline-block" /> ROLLNO
                    </span>
                  </div>
                </div>
                <div className="overflow-x-auto bg-slate-50 rounded p-2 border border-slate-100 space-y-1">
                  {previewData.RawSampleLines.map((rl) => (
                    <div key={rl.Line} className="flex items-center gap-2">
                      <span className="text-[10px] font-mono text-slate-400 shrink-0">
                        L{rl.Line} ({rl.Length}):
                      </span>
                      <RawSlicePreview text={rl.Text} fmt={previewData.Format || formatConfig} />
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Preview Extracted Table */}
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold text-slate-700">
                  Extracted Preview ({filteredPreviewRows.length}
                  {previewData.Truncated ? ' shown (truncated to first 150 lines)' : ''})
                </span>
                <div className="inline-flex rounded-lg bg-slate-100 p-0.5 text-[11px]">
                  {['ALL', 'READY', 'DUPLICATE', 'INVALID'].map((f) => (
                    <button
                      type="button"
                      key={f}
                      onClick={() => setPreviewFilter(f)}
                      className={`px-2.5 py-1 rounded-md font-semibold cursor-pointer ${
                        previewFilter === f ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'
                      }`}
                    >
                      {f}
                    </button>
                  ))}
                </div>
              </div>

              <div className="max-h-64 overflow-y-auto border border-slate-200 rounded-lg">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
                    <tr>
                      <th className="py-2 px-3">Line</th>
                      <th className="py-2 px-3">BARCODE</th>
                      <th className="py-2 px-3">PAPER_CODE</th>
                      <th className="py-2 px-3">ROLLNO</th>
                      <th className="py-2 px-3">Status</th>
                      <th className="py-2 px-3">Remarks</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono">
                    {filteredPreviewRows.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="py-4 text-center text-slate-400 font-sans">
                          No rows match this filter.
                        </td>
                      </tr>
                    ) : (
                      filteredPreviewRows.map((r) => (
                        <tr key={r.Line} className="hover:bg-slate-50">
                          <td className="py-1.5 px-3 text-slate-500">{r.Line}</td>
                          <td className="py-1.5 px-3 font-bold text-slate-900">{r.BARCODE || '—'}</td>
                          <td className="py-1.5 px-3">{r.PAPER_CODE || '—'}</td>
                          <td className="py-1.5 px-3">{r.ROLLNO || '—'}</td>
                          <td className="py-1.5 px-3 font-sans">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                r.Status === 'READY'
                                  ? 'bg-emerald-100 text-emerald-700'
                                  : r.Status === 'DUPLICATE'
                                  ? 'bg-amber-100 text-amber-700'
                                  : 'bg-rose-100 text-rose-700'
                              }`}
                            >
                              {r.Status}
                            </span>
                          </td>
                          <td className="py-1.5 px-3 font-sans text-slate-600">{r.Reason || '—'}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {importSummary && (
          <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex flex-wrap gap-4">
            <span>
              <strong>Last Import ({importSummary.Filename}):</strong> Imported all{' '}
              <strong>{importSummary.ImportedCount}</strong> of {importSummary.TotalLines} lines
            </span>
            <span>Valid: <strong>{importSummary.ValidCount ?? importSummary.ImportedCount}</strong></span>
            <span>Duplicates (imported): <strong>{importSummary.DuplicateCount}</strong></span>
            <span>Invalid (imported): <strong>{importSummary.InvalidCount}</strong></span>
          </div>
        )}
      </div>

      {/* Imported Barcodes Table for this Project */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h4 className="font-bold text-sm text-slate-900">
            Imported Barcodes Table (Project #{projectId}: {totalBarcodes.toLocaleString()} records)
          </h4>
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search size={14} className="absolute left-2.5 top-2 text-slate-400" />
              <input
                type="text"
                placeholder="Search Barcode / Paper / RollNo..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && loadFormatsAndBarcodes()}
                className="pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg"
              />
            </div>
            <button
              type="button"
              onClick={loadFormatsAndBarcodes}
              className="px-3 py-1.5 text-xs font-semibold bg-slate-100 hover:bg-slate-200 rounded-lg cursor-pointer"
            >
              Refresh
            </button>
          </div>
        </div>

        <div className="max-h-72 overflow-y-auto border border-slate-200 rounded-lg">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
              <tr>
                <th className="py-2 px-3">PROJECT_ID</th>
                <th className="py-2 px-3">BARCODE</th>
                <th className="py-2 px-3">COPY_CODE</th>
                <th className="py-2 px-3">PAPER_CODE</th>
                <th className="py-2 px-3">ROLLNO</th>
                <th className="py-2 px-3">FOLDER</th>
                <th className="py-2 px-3">IMG_PATH</th>
                <th className="py-2 px-3">ERR</th>
                <th className="py-2 px-3">Created By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono">
              {barcodes.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-6 text-center text-slate-400 font-sans">
                    No barcode records imported for this project yet.
                  </td>
                </tr>
              ) : (
                barcodes.map((b) => (
                  <tr key={b.ID} className="hover:bg-slate-50">
                    <td className="py-1.5 px-3 text-indigo-700 font-semibold">{b.PROJECT_ID}</td>
                    <td className="py-1.5 px-3 font-bold text-slate-900">{b.BARCODE || '—'}</td>
                    <td className="py-1.5 px-3">{b.COPY_CODE || '—'}</td>
                    <td className="py-1.5 px-3">{b.PAPER_CODE || '—'}</td>
                    <td className="py-1.5 px-3">{b.ROLLNO || '—'}</td>
                    <td className="py-1.5 px-3">{b.FOLDER || '—'}</td>
                    <td className="py-1.5 px-3 text-[11px] text-slate-600 max-w-[220px] truncate" title={b.IMG_PATH || ''}>
                      {b.IMG_PATH || (b.IMG === 'Y' ? 'Matched' : 'Pending')}
                    </td>
                    <td className="py-1.5 px-3 font-sans">
                      {b.ERR ? (
                        <span className="px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 text-[10px] font-bold">
                          {b.ERR}
                        </span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-1.5 px-3 font-sans text-slate-500">{b.CRBY || '—'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
