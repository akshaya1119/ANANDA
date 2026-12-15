import React, { useState } from 'react';
import { FolderOpen, Play, AlertCircle, CheckCircle2 } from 'lucide-react';
import API from '@/services/api';

export default function BarcodeImagesPanel({ project }) {
  const cfg = project?.Configuration || {};

  const [sourceFolder, setSourceFolder] = useState('');
  const [outputFolder, setOutputFolder] = useState('');
  const [notFoundFolder, setNotFoundFolder] = useState('');
  const [duplicateFolder, setDuplicateFolder] = useState('');
  const [imageResult, setImageResult] = useState(null);

  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });

  const handleProcessImages = async (e) => {
    e.preventDefault();
    setMsg({ type: '', text: '' });
    setBusy(true);
    try {
      const res = await API.post(`/projects/${project.ID}/images/process`, {
        SourceFolder: sourceFolder,
        OutputFolder: outputFolder || null,
        NotFoundFolder: notFoundFolder || null,
        DuplicateFolder: duplicateFolder || null,
      });
      setImageResult(res.data);
      setMsg({ type: 'success', text: 'Flap barcode detection & image correction completed.' });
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

      {/* Image Folder Processing & Name Correction */}
      {cfg.EnableImageCorrection && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-bold text-slate-900">
              <FolderOpen size={18} className="text-indigo-600" /> Flap Barcode Detection &amp; Image Name Correction
            </div>
            <span className="text-[11px] text-slate-500">
              Matches filename → marks IMG=&apos;Y&apos; &amp; folder/path; wrong names read 11-digit barcode &amp; rename both file &amp; table; copies unmatched to Not Found and extras to Duplicate.
            </span>
          </div>

          <form onSubmit={handleProcessImages} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Image Folder Path<span className="text-rose-500">*</span>
              </label>
              <input
                type="text"
                placeholder="e.g. Z:\NEP_SEM_V_24_28"
                value={sourceFolder}
                onChange={(e) => setSourceFolder(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Output Folder (Optional)
              </label>
              <input
                type="text"
                placeholder="Leave blank to rename in-place"
                value={outputFolder}
                onChange={(e) => setOutputFolder(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Not Found Folder (Optional)
              </label>
              <input
                type="text"
                placeholder="Defaults to <source>_not_found"
                value={notFoundFolder}
                onChange={(e) => setNotFoundFolder(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Duplicate Folder (Optional)
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Defaults to <source>_duplicate"
                  value={duplicateFolder}
                  onChange={(e) => setDuplicateFolder(e.target.value)}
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
                  ['Matched (Same Name)', imageResult.Log.UnchangedCount, 'bg-indigo-50 text-indigo-700'],
                  ['Renamed (11-Digit)', imageResult.Log.CorrectedCount, 'bg-emerald-50 text-emerald-700'],
                  ['Duplicates', imageResult.Log.Details?.DuplicateCount ?? 0, 'bg-purple-50 text-purple-700'],
                  ['Not Found', imageResult.Log.UnmatchedCount, 'bg-amber-50 text-amber-700'],
                  ['Unreadable', imageResult.Log.FailedCount, 'bg-rose-50 text-rose-700'],
                ].map(([lbl, val, cls]) => (
                  <div key={lbl} className={`p-3 rounded-lg border border-slate-200 ${cls}`}>
                    <div className="text-[11px] font-medium">{lbl}</div>
                    <div className="text-lg font-bold">{val}</div>
                  </div>
                ))}
              </div>

              {imageResult.Log.Details && (
                <div className="text-[11px] text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 flex flex-wrap gap-4">
                  <span>
                    <strong>Mapped Folder:</strong> {imageResult.Log.OutputFolder}
                  </span>
                  <span>
                    <strong>Not Found Folder:</strong> {imageResult.Log.Details.NotFoundFolder}
                  </span>
                  <span>
                    <strong>Duplicate Folder:</strong> {imageResult.Log.Details.DuplicateFolder}
                  </span>
                </div>
              )}

              <div className="max-h-60 overflow-y-auto border border-slate-200 rounded-lg">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
                    <tr>
                      <th className="py-2 px-3">Original Filename</th>
                      <th className="py-2 px-3">Detected Barcode</th>
                      <th className="py-2 px-3">Barcode / Copy Code</th>
                      <th className="py-2 px-3">Result Filename</th>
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
