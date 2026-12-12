import React, { useEffect, useState } from 'react';
import { ClipboardCheck, Edit3, Trash2, Check, X, AlertCircle, CheckCircle2 } from 'lucide-react';
import API from '@/services/api';

export default function CopyReceivingPanel({ projectId }) {
  const [centres, setCentres] = useState([]);
  const [papers, setPapers] = useState([]);
  const [records, setRecords] = useState([]);
  const [summary, setSummary] = useState([]);
  const [loading, setLoading] = useState(false);

  const [form, setForm] = useState({
    CenterCode: '',
    PaperCode: '',
    PaperName: '',
    CopyCount: '',
    AbsentCount: '0',
  });

  const [editingId, setEditingId] = useState(null);
  const [editVals, setEditVals] = useState({ CopyCount: 0, AbsentCount: 0 });
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [cRes, pRes, rRes, sRes] = await Promise.all([
        API.get(`/projects/${projectId}/copy-receiving/centres`),
        API.get(`/projects/${projectId}/copy-receiving/papers`),
        API.get(`/projects/${projectId}/copy-receiving`),
        API.get(`/projects/${projectId}/copy-receiving/summary`),
      ]);
      setCentres(cRes.data?.Centres || []);
      setPapers(pRes.data?.Papers || []);
      setRecords(rRes.data?.Records || []);
      setSummary(sRes.data?.Summary || []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (projectId) loadAll();
  }, [projectId]);

  useEffect(() => {
    if (!projectId) return;
    API.get(`/projects/${projectId}/copy-receiving/papers`, {
      params: { centerCode: form.CenterCode || undefined },
    })
      .then((res) => setPapers(res.data?.Papers || []))
      .catch(() => {});
  }, [projectId, form.CenterCode]);

  const handlePaperChange = (paperCode) => {
    const found = papers.find((p) => p.PAP_CODE === paperCode);
    setForm((prev) => ({
      ...prev,
      PaperCode: paperCode,
      PaperName: found?.PAP_NAME || '',
    }));
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setMsg({ type: '', text: '' });
    try {
      await API.post(`/projects/${projectId}/copy-receiving`, {
        CenterCode: form.CenterCode,
        PaperCode: form.PaperCode,
        CopyCount: Number(form.CopyCount),
        AbsentCount: Number(form.AbsentCount || 0),
      });
      setForm((prev) => ({ ...prev, CopyCount: '', AbsentCount: '0' }));
      setMsg({ type: 'success', text: 'Copy receiving entry saved.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to save entry.' });
    }
  };

  const handleSaveEdit = async (id) => {
    setMsg({ type: '', text: '' });
    try {
      await API.put(`/projects/${projectId}/copy-receiving/${id}`, {
        CopyCount: Number(editVals.CopyCount),
        AbsentCount: Number(editVals.AbsentCount),
      });
      setEditingId(null);
      setMsg({ type: 'success', text: 'Entry updated.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to update entry.' });
    }
  };

  const handleDelete = async (id) => {
    setMsg({ type: '', text: '' });
    try {
      await API.delete(`/projects/${projectId}/copy-receiving/${id}`);
      setMsg({ type: 'success', text: 'Entry deleted.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to delete entry.' });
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

      {/* Data Entry Form */}
      <form onSubmit={handleCreate} className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
        <div className="flex items-center gap-2 font-bold text-slate-900">
          <ClipboardCheck size={18} className="text-indigo-600" /> Centre-Wise Copy Receiving Entry
        </div>

        <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Centre</label>
            <select
              value={form.CenterCode}
              onChange={(e) => setForm({ ...form, CenterCode: e.target.value })}
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              required
            >
              <option value="">Select Centre</option>
              {centres.map((c) => (
                <option key={c.CENTRE_ID} value={c.CENTRE_ID}>
                  {c.CENTRE_ID} — {c.CENTRE_NAME}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Paper Code</label>
            <select
              value={form.PaperCode}
              onChange={(e) => handlePaperChange(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              required
            >
              <option value="">Select Paper Code</option>
              {papers.map((p) => (
                <option key={p.PAP_CODE} value={p.PAP_CODE}>
                  {p.PAP_CODE}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Paper Name (Auto)</label>
            <input
              type="text"
              readOnly
              value={form.PaperName}
              placeholder="Auto-populated"
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 bg-slate-50 text-slate-700"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Copies Received</label>
            <input
              type="number"
              min={0}
              value={form.CopyCount}
              onChange={(e) => setForm({ ...form, CopyCount: e.target.value })}
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Absentees</label>
            <div className="flex gap-2">
              <input
                type="number"
                min={0}
                value={form.AbsentCount}
                onChange={(e) => setForm({ ...form, AbsentCount: e.target.value })}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                required
              />
              <button
                type="submit"
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-semibold shrink-0 cursor-pointer"
              >
                Save
              </button>
            </div>
          </div>
        </div>
      </form>

      {/* Consolidated Paper-wise Summary */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h4 className="font-bold text-sm text-slate-900">
            Consolidated Paper-Wise Copy Receiving Summary (Across All Centres)
          </h4>
          <span className="text-xs text-slate-500">{summary.length} paper(s)</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
                <th className="py-2.5 px-3">Paper Code</th>
                <th className="py-2.5 px-3">Paper Name</th>
                <th className="py-2.5 px-3">Centres</th>
                <th className="py-2.5 px-3">Total Copies Received</th>
                <th className="py-2.5 px-3">Total Absentees</th>
                <th className="py-2.5 px-3">Copy Coding Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {summary.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-4 text-center text-slate-400">
                    {loading ? 'Loading...' : 'No receiving records yet.'}
                  </td>
                </tr>
              ) : (
                summary.map((s) => (
                  <tr key={s.PAPER_CODE}>
                    <td className="py-2.5 px-3 font-bold text-slate-900">{s.PAPER_CODE}</td>
                    <td className="py-2.5 px-3 text-slate-700">{s.PAPER_NAME}</td>
                    <td className="py-2.5 px-3 font-mono">
                      {s.CENTRES_COUNT} / {s.EXPECTED_CENTRES_COUNT ?? s.CENTRES_COUNT}
                    </td>
                    <td className="py-2.5 px-3 font-bold text-indigo-700">{s.TOTAL_COPIES}</td>
                    <td className="py-2.5 px-3">{s.TOTAL_ABSENT}</td>
                    <td className="py-2.5 px-3">
                      {s.IS_CODED ? (
                        <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-700 font-semibold">
                          Generated ({s.GENERATED_COPY_CODES})
                        </span>
                      ) : s.ALL_CENTRES_RECEIVED === false ? (
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold">
                          Pending ({s.PENDING_CENTRES_COUNT} centres)
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-700 font-semibold">
                          Ready for Copy Coding
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Centre-Wise Entries */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <h4 className="font-bold text-sm text-slate-900">Centre-Wise Receiving Records</h4>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-y border-slate-200 text-slate-600">
                <th className="py-2.5 px-3">Centre</th>
                <th className="py-2.5 px-3">Paper Code</th>
                <th className="py-2.5 px-3">Paper Name</th>
                <th className="py-2.5 px-3">Copies</th>
                <th className="py-2.5 px-3">Absentees</th>
                <th className="py-2.5 px-3">Received By</th>
                <th className="py-2.5 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.map((r) => {
                const isEditing = editingId === r.ID;
                return (
                  <tr key={r.ID}>
                    <td className="py-2 px-3 font-medium">
                      {r.CENTER_CODE} {r.CENTER_NAME ? `— ${r.CENTER_NAME}` : ''}
                    </td>
                    <td className="py-2 px-3 font-semibold">{r.PAPER_CODE}</td>
                    <td className="py-2 px-3">{r.PAPER_NAME}</td>
                    <td className="py-2 px-3">
                      {isEditing ? (
                        <input
                          type="number"
                          min={0}
                          value={editVals.CopyCount}
                          onChange={(e) => setEditVals({ ...editVals, CopyCount: e.target.value })}
                          className="w-20 px-2 py-1 border rounded"
                        />
                      ) : (
                        r.COPY
                      )}
                    </td>
                    <td className="py-2 px-3">
                      {isEditing ? (
                        <input
                          type="number"
                          min={0}
                          value={editVals.AbsentCount}
                          onChange={(e) => setEditVals({ ...editVals, AbsentCount: e.target.value })}
                          className="w-20 px-2 py-1 border rounded"
                        />
                      ) : (
                        r.ABSENT
                      )}
                    </td>
                    <td className="py-2 px-3 text-slate-500">{r.REC_BY}</td>
                    <td className="py-2 px-3 text-right">
                      {isEditing ? (
                        <div className="inline-flex gap-1">
                          <button onClick={() => handleSaveEdit(r.ID)} className="p-1 text-emerald-600 hover:bg-emerald-50 rounded">
                            <Check size={14} />
                          </button>
                          <button onClick={() => setEditingId(null)} className="p-1 text-slate-500 hover:bg-slate-100 rounded">
                            <X size={14} />
                          </button>
                        </div>
                      ) : (
                        <div className="inline-flex gap-1">
                          <button
                            onClick={() => {
                              setEditingId(r.ID);
                              setEditVals({ CopyCount: r.COPY, AbsentCount: r.ABSENT });
                            }}
                            className="p-1 text-indigo-600 hover:bg-indigo-50 rounded"
                          >
                            <Edit3 size={14} />
                          </button>
                          <button onClick={() => handleDelete(r.ID)} className="p-1 text-rose-600 hover:bg-rose-50 rounded">
                            <Trash2 size={14} />
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
