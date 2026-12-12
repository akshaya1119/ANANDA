import React, { useEffect, useState } from 'react';
import { Upload, FolderOpen, Play, AlertCircle, CheckCircle2, FileCode } from 'lucide-react';
import API from '@/services/api';

export default function BarcodeImagesPanel({ project }) {
  const cfg = project?.Configuration || {};
  const [datFile, setDatFile] = useState(null);
  const [importSummary, setImportSummary] = useState(null);
  const [barcodes, setBarcodes] = useState([]);
  const [totalBarcodes, setTotalBarcodes] = useState(0);

  const [sourceFolder, setSourceFolder] = useState('');
  const [outputFolder, setOutputFolder] = useState('');
  const [exceptionFolder, setExceptionFolder] = useState('');
  const [imageResult, setImageResult] = useState(null);

  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadBarcodes = async () => {
    if (!project?.ID) return;
    try {
      const res = await API.get(`/projects/${project.ID}/barcodes`, { params: { pageSize: 50 } });
      setBarcodes(res.data?.Items || []);
      setTotalBarcodes(res.data?.Total || 0);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadBarcodes();
  }, [project?.ID]);

  const handleUploadDat = async (e) => {
    e.preventDefault();
    if (!datFile) return;
    setMsg({ type: '', text: '' });
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append('file', datFile);
      const res = await API.post(`/projects/${project.ID}/barcodes/import-dat`, fd);
      setImportSummary(res.data);
      setMsg({
        type: 'success',
        text: `Imported ${res.data.ImportedCount} barcode record(s) from ${res.data.Filename}.`,
      });
      await loadBarcodes();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'DAT import failed.' });
    } finally {
      setBusy(false);
    }
  };

  const handleProcessImages = async (e) => {
    e.preventDefault();
    setMsg({ type: '', text: '' });
    setBusy(true);
    try {
      const res = await API.post(`/projects/${project.ID}/images/process`, {
        SourceFolder: sourceFolder,
        OutputFolder: outputFolder || null,
        ExceptionFolder: exceptionFolder || null,
      });
      setImageResult(res.data);
      setMsg({ type: 'success', text: 'Image correction batch completed.' });
      await loadBarcodes();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Image processing failed.' });
    } finally {
      setBusy(false);
    }
  };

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

      {/* Barcode DAT Upload */}
      {cfg.EnableBarcodeImport && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
          <div className="flex items-center gap-2 font-bold text-slate-900">
            <FileCode size={18} className="text-indigo-600" /> Barcode .DAT File Upload & Decoder
          </div>
          <form onSubmit={handleUploadDat} className="flex flex-wrap items-center gap-3">
            <input
              type="file"
              accept=".dat,.txt,.csv"
              onChange={(e) => setDatFile(e.target.files?.[0] || null)}
              className="text-xs file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:text-indigo-700 file:font-semibold"
              required
            />
            <button
              type="submit"
              disabled={busy || !datFile}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-semibold flex items-center gap-2 cursor-pointer disabled:opacity-50"
            >
              <Upload size={15} /> Upload & Decode DAT
            </button>
          </form>

          {importSummary && (
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-2">
              {[
                ['Total Lines', importSummary.TotalLines, 'bg-slate-50 text-slate-800'],
                ['Imported', importSummary.ImportedCount, 'bg-emerald-50 text-emerald-700'],
                ['Duplicates', importSummary.DuplicateCount, 'bg-amber-50 text-amber-700'],
                ['Invalid', importSummary.InvalidCount, 'bg-rose-50 text-rose-700'],
                ['Failed', importSummary.FailedCount, 'bg-rose-50 text-rose-700'],
              ].map(([lbl, val, cls]) => (
                <div key={lbl} className={`p-3 rounded-lg border border-slate-200 ${cls}`}>
                  <div className="text-[11px] font-medium">{lbl}</div>
                  <div className="text-lg font-bold">{val}</div>
                </div>
              ))}
            </div>
          )}

          <div className="max-h-56 overflow-y-auto border border-slate-200 rounded-lg">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
                <tr>
                  <th className="py-2 px-3">Course</th>
                  <th className="py-2 px-3">Folder</th>
                  <th className="py-2 px-3">Barcode / Copy Code</th>
                  <th className="py-2 px-3">Paper Code</th>
                  <th className="py-2 px-3">Roll No</th>
                  <th className="py-2 px-3">Image Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {barcodes.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-4 text-center text-slate-400 font-sans">
                      No barcode records imported for this project ({totalBarcodes}).
                    </td>
                  </tr>
                ) : (
                  barcodes.map((b) => (
                    <tr key={b.ID}>
                      <td className="py-1.5 px-3">{b.COURSE}</td>
                      <td className="py-1.5 px-3">{b.FOLDER}</td>
                      <td className="py-1.5 px-3 font-bold">{b.BARCODE}</td>
                      <td className="py-1.5 px-3">{b.PAPER_CODE}</td>
                      <td className="py-1.5 px-3">{b.ROLLNO}</td>
                      <td className="py-1.5 px-3 font-sans">{b.IMG === 'Y' ? 'Matched' : 'Pending'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Image Folder Processing & Name Correction */}
      {cfg.EnableImageCorrection && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
          <div className="flex items-center gap-2 font-bold text-slate-900">
            <FolderOpen size={18} className="text-indigo-600" /> Flap Barcode Detection & Image Name Correction
          </div>

          <form onSubmit={handleProcessImages} className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Source Scanned Folder Path</label>
              <input
                type="text"
                placeholder="e.g. D:\Scans\Paper123456"
                value={sourceFolder}
                onChange={(e) => setSourceFolder(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Output Corrected Folder (Optional)</label>
              <input
                type="text"
                placeholder="Defaults to <source>_corrected"
                value={outputFolder}
                onChange={(e) => setOutputFolder(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Exception Folder (Optional)</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Defaults to <source>_exceptions"
                  value={exceptionFolder}
                  onChange={(e) => setExceptionFolder(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                />
                <button
                  type="submit"
                  disabled={busy}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm font-semibold flex items-center gap-1.5 shrink-0 cursor-pointer disabled:opacity-50"
                >
                  <Play size={14} /> Run
                </button>
              </div>
            </div>
          </form>

          {imageResult?.Log && (
            <div className="space-y-4 pt-2">
              <div className="grid grid-cols-2 sm:grid-cols-6 gap-3">
                {[
                  ['Total Images', imageResult.Log.TotalImages, 'bg-slate-50'],
                  ['Corrected', imageResult.Log.CorrectedCount, 'bg-emerald-50 text-emerald-700'],
                  ['Unchanged', imageResult.Log.UnchangedCount, 'bg-indigo-50 text-indigo-700'],
                  ['Unmatched', imageResult.Log.UnmatchedCount, 'bg-amber-50 text-amber-700'],
                  ['Missing Flaps', imageResult.Log.MissingCount, 'bg-orange-50 text-orange-700'],
                  ['Failed / Unreadable', imageResult.Log.FailedCount, 'bg-rose-50 text-rose-700'],
                ].map(([lbl, val, cls]) => (
                  <div key={lbl} className={`p-3 rounded-lg border border-slate-200 ${cls}`}>
                    <div className="text-[11px] font-medium">{lbl}</div>
                    <div className="text-lg font-bold">{val}</div>
                  </div>
                ))}
              </div>

              <div className="max-h-60 overflow-y-auto border border-slate-200 rounded-lg">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
                    <tr>
                      <th className="py-2 px-3">Original Filename</th>
                      <th className="py-2 px-3">Detected Barcode</th>
                      <th className="py-2 px-3">Copy Code</th>
                      <th className="py-2 px-3">Corrected Filename</th>
                      <th className="py-2 px-3">Status</th>
                      <th className="py-2 px-3">Remarks</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(imageResult.Mappings || []).map((m) => (
                      <tr key={m.ID}>
                        <td className="py-1.5 px-3 font-mono">{m.OriginalFilename}</td>
                        <td className="py-1.5 px-3 font-mono">{m.DetectedBarcode || '—'}</td>
                        <td className="py-1.5 px-3 font-mono font-bold">{m.CopyCode || '—'}</td>
                        <td className="py-1.5 px-3 font-mono">{m.CorrectedFilename || '—'}</td>
                        <td className="py-1.5 px-3 font-semibold">{m.Status}</td>
                        <td className="py-1.5 px-3 text-slate-600">{m.Remarks}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
