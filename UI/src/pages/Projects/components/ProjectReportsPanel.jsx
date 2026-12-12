import React, { useEffect, useState } from 'react';
import { BarChart3, AlertTriangle, History, CheckCircle2, RefreshCw } from 'lucide-react';
import API from '@/services/api';

export default function ProjectReportsPanel({ projectId }) {
  const [overview, setOverview] = useState(null);
  const [omrAllocations, setOmrAllocations] = useState([]);
  const [imageReports, setImageReports] = useState({ Logs: [], Mappings: [] });
  const [exceptions, setExceptions] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [excStageFilter, setExcStageFilter] = useState('ALL');
  const [loading, setLoading] = useState(false);

  const loadAll = async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const [ov, omr, img, exc, aud] = await Promise.all([
        API.get(`/projects/${projectId}/reports/overview`),
        API.get(`/projects/${projectId}/reports/omr`),
        API.get(`/projects/${projectId}/reports/images`),
        API.get(`/projects/${projectId}/exceptions`, { params: { stage: excStageFilter } }),
        API.get(`/projects/${projectId}/audit-logs`),
      ]);
      setOverview(ov.data);
      setOmrAllocations(omr.data?.Allocations || []);
      setImageReports(img.data || { Logs: [], Mappings: [] });
      setExceptions(exc.data?.Exceptions || []);
      setAuditLogs(aud.data?.Items || []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [projectId, excStageFilter]);

  const handleResolveException = async (id, status) => {
    try {
      await API.patch(`/projects/${projectId}/exceptions/${id}`, {
        Status: status,
        ResolutionNotes: `Marked ${status} from Project Reports & Exception Console`,
      });
      await loadAll();
    } catch (e) {
      console.error(e);
    }
  };

  const stats = overview?.Stats || {};

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 font-bold text-slate-900">
          <BarChart3 size={18} className="text-indigo-600" /> Project-Wise Reports, Exceptions & Audit Trail
        </div>
        <button
          onClick={loadAll}
          className="px-3 py-1.5 text-xs font-semibold bg-white border border-slate-300 rounded-lg flex items-center gap-1.5 cursor-pointer hover:bg-slate-50"
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {[
          ['Copies Received', stats.TotalCopiesReceived ?? 0],
          ['Total Absentees', stats.TotalAbsentees ?? 0],
          ['Generated Copy Codes', stats.GeneratedCopyCodes ?? 0],
          ['OMR Allocations', stats.OMRAllocations ?? 0],
          ['Imported Barcodes', stats.ImportedBarcodes ?? 0],
          ['Open Exceptions', stats.OpenExceptions ?? 0],
        ].map(([label, val]) => (
          <div key={label} className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-[11px] font-semibold text-slate-500">{label}</div>
            <div className="text-2xl font-bold text-slate-900 mt-1">{val}</div>
          </div>
        ))}
      </div>

      {/* Exception & Error Management */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-bold text-sm text-slate-900">
            <AlertTriangle size={16} className="text-amber-600" /> Exception & Error Management ({exceptions.length})
          </div>
          <select
            value={excStageFilter}
            onChange={(e) => setExcStageFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
          >
            <option value="ALL">All Stages</option>
            <option value="DAT_IMPORT">DAT Import</option>
            <option value="IMAGE_CORRECTION">Image Correction</option>
          </select>
        </div>

        <div className="max-h-64 overflow-y-auto border border-slate-200 rounded-lg">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
              <tr>
                <th className="py-2 px-3">Stage</th>
                <th className="py-2 px-3">Source</th>
                <th className="py-2 px-3">Detected Value</th>
                <th className="py-2 px-3">Reason</th>
                <th className="py-2 px-3">Status</th>
                <th className="py-2 px-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {exceptions.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-4 text-center text-slate-400">
                    No exceptions logged for this project.
                  </td>
                </tr>
              ) : (
                exceptions.map((ex) => (
                  <tr key={ex.ID}>
                    <td className="py-2 px-3 font-semibold">{ex.Stage}</td>
                    <td className="py-2 px-3 font-mono truncate max-w-[200px]">{ex.SourceReference}</td>
                    <td className="py-2 px-3 font-mono">{ex.DetectedValue || '—'}</td>
                    <td className="py-2 px-3 text-slate-600">{ex.Reason}</td>
                    <td className="py-2 px-3">
                      <span
                        className={`px-2 py-0.5 rounded font-semibold ${
                          ex.Status === 'OPEN'
                            ? 'bg-rose-100 text-rose-700'
                            : 'bg-emerald-100 text-emerald-700'
                        }`}
                      >
                        {ex.Status}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-right">
                      {ex.Status === 'OPEN' && (
                        <button
                          onClick={() => handleResolveException(ex.ID, 'RESOLVED')}
                          className="px-2.5 py-1 rounded bg-emerald-600 text-white text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                        >
                          <CheckCircle2 size={12} /> Resolve
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* OMR Allocation & Image Processing Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
          <h4 className="font-bold text-sm text-slate-900">
            OMR Number & Serial Allocation ({omrAllocations.length})
          </h4>
          <div className="max-h-60 overflow-y-auto border border-slate-200 rounded-lg">
            <table className="w-full text-xs text-left font-mono">
              <thead className="bg-slate-50 border-b border-slate-200 sticky top-0 font-sans">
                <tr>
                  <th className="py-2 px-3">Paper</th>
                  <th className="py-2 px-3">Copy Code / RollNo</th>
                  <th className="py-2 px-3">OMR No</th>
                  <th className="py-2 px-3">Sr</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {omrAllocations.map((o) => (
                  <tr key={o.ID}>
                    <td className="py-1.5 px-3">{o.PaperCode}</td>
                    <td className="py-1.5 px-3 font-bold">{o.CopyCode || o.RollNo}</td>
                    <td className="py-1.5 px-3">{o.OMRNo}</td>
                    <td className="py-1.5 px-3">{o.OMRSr}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
          <h4 className="font-bold text-sm text-slate-900">
            Image Processing Runs ({imageReports.Logs?.length || 0})
          </h4>
          <div className="max-h-60 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100 text-xs">
            {(imageReports.Logs || []).length === 0 ? (
              <div className="p-4 text-center text-slate-400">No image processing runs recorded yet.</div>
            ) : (
              imageReports.Logs.map((l) => (
                <div key={l.ID} className="p-3 space-y-1">
                  <div className="flex justify-between font-semibold text-slate-800">
                    <span>Run #{l.ID} — {l.ProcessedBy}</span>
                    <span>{new Date(l.ProcessedAt).toLocaleString()}</span>
                  </div>
                  <div className="text-slate-600">
                    Total: {l.TotalImages} | Corrected: {l.CorrectedCount} | Unchanged: {l.UnchangedCount} | Unmatched: {l.UnmatchedCount} | Missing: {l.MissingCount} | Failed: {l.FailedCount}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Project Audit Trail */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex items-center gap-2 font-bold text-sm text-slate-900">
          <History size={16} className="text-indigo-600" /> Project Audit Trail ({auditLogs.length})
        </div>
        <div className="max-h-64 overflow-y-auto border border-slate-200 rounded-lg">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
              <tr>
                <th className="py-2 px-3">Date & Time</th>
                <th className="py-2 px-3">User</th>
                <th className="py-2 px-3">Module</th>
                <th className="py-2 px-3">Operation</th>
                <th className="py-2 px-3">Entity</th>
                <th className="py-2 px-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((a) => (
                <tr key={a.ID}>
                  <td className="py-1.5 px-3 text-slate-500">{new Date(a.PerformedAt).toLocaleString()}</td>
                  <td className="py-1.5 px-3 font-semibold">{a.PerformedBy}</td>
                  <td className="py-1.5 px-3">{a.Module}</td>
                  <td className="py-1.5 px-3 font-mono">{a.Operation}</td>
                  <td className="py-1.5 px-3 font-mono">{a.EntityId || '—'}</td>
                  <td className="py-1.5 px-3">{a.Status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
