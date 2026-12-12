import { useState } from 'react';
import {
  Save,
  Sliders,
  ArrowUp,
  ArrowDown,
  AlertCircle,
  CheckCircle2,
  Shield,
} from 'lucide-react';
import API from '@/services/api';

const WORKFLOW_OPTIONS = [
  {
    value: 'STANDARD_COPY_CODING',
    label: 'Workflow 1: Standard Copy Coding (11-Digit 6+5)',
    desc: 'Copy Receiving + PaperCode/Serial Copy Codes + OMR Allocation + Barcode DAT & Image Correction',
  },
  {
    value: 'ROLL_NUMBER_BASED',
    label: 'Workflow 3: Roll Number-Based (Copy Coding Disabled)',
    desc: 'Sorted RegData Roll Numbers + OMR Allocation (Barcode DAT & Flap Image Correction disabled)',
  },
  {
    value: 'THREE_FLAP',
    label: 'Workflow 4: Three-Flap Copy Coding (Configurable 7+4)',
    desc: 'Copy Receiving + Configurable Three-Flap Digit Structure + OMR Allocation + Optional Barcode/Images',
  },
];

const SORT_LABELS = {
  course_id: 'Course ID',
  paper_code: 'Paper Code',
  center_id: 'Centre Code',
  college_id: 'College Code',
  rollno: 'Roll Number',
};

export default function ProjectConfigPanel({ project, isAdmin, onProjectUpdated }) {
  const cfg = project?.Configuration || {};

  const [projMeta, setProjMeta] = useState({
    ProjectName: project?.ProjectName || '',
    ExamName: project?.ExamName || '',
    ExamSession: project?.ExamSession || '',
    Description: project?.Description || '',
    Status: project?.Status || 'ACTIVE',
  });

  const [form, setForm] = useState({
    WorkflowType: cfg.WorkflowType || 'STANDARD_COPY_CODING',
    EnableCopyReceiving: cfg.EnableCopyReceiving ?? true,
    EnableCopyCoding: cfg.EnableCopyCoding ?? true,
    EnableBarcodeImport: cfg.EnableBarcodeImport ?? true,
    EnableRollNoCopyCoding: cfg.EnableRollNoCopyCoding ?? false,
    EnableThreeFlap: cfg.EnableThreeFlap ?? false,
    EnableOMRGeneration: cfg.EnableOMRGeneration ?? true,
    EnableImageCorrection: cfg.EnableImageCorrection ?? true,
    PaperCodeDigits: cfg.PaperCodeDigits ?? 6,
    SerialDigits: cfg.SerialDigits ?? 5,
    TotalCodeLength: cfg.TotalCodeLength ?? 11,
    RollNoSortOrder: cfg.RollNoSortOrder || ['course_id', 'paper_code', 'center_id', 'college_id', 'rollno'],
  });

  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });

  const applyWorkflowPreset = (wf) => {
    if (wf === 'STANDARD_COPY_CODING') {
      setForm((prev) => ({
        ...prev,
        WorkflowType: wf,
        EnableCopyReceiving: true,
        EnableCopyCoding: true,
        EnableRollNoCopyCoding: false,
        EnableThreeFlap: false,
        EnableBarcodeImport: true,
        EnableImageCorrection: true,
        EnableOMRGeneration: true,
        PaperCodeDigits: 6,
        SerialDigits: 5,
        TotalCodeLength: 11,
      }));
    } else if (wf === 'ROLL_NUMBER_BASED') {
      setForm((prev) => ({
        ...prev,
        WorkflowType: wf,
        EnableCopyReceiving: false,
        EnableCopyCoding: false,
        EnableRollNoCopyCoding: true,
        EnableThreeFlap: false,
        EnableBarcodeImport: false,
        EnableImageCorrection: false,
        EnableOMRGeneration: true,
      }));
    } else if (wf === 'THREE_FLAP') {
      setForm((prev) => ({
        ...prev,
        WorkflowType: wf,
        EnableCopyReceiving: true,
        EnableCopyCoding: false,
        EnableRollNoCopyCoding: false,
        EnableThreeFlap: true,
        EnableBarcodeImport: true,
        EnableImageCorrection: true,
        EnableOMRGeneration: true,
        PaperCodeDigits: 7,
        SerialDigits: 4,
        TotalCodeLength: 11,
      }));
    }
  };

  const moveSortField = (idx, dir) => {
    setForm((prev) => {
      const arr = [...prev.RollNoSortOrder];
      const target = idx + dir;
      if (target < 0 || target >= arr.length) return prev;
      [arr[idx], arr[target]] = [arr[target], arr[idx]];
      return { ...prev, RollNoSortOrder: arr };
    });
  };

  const handleSaveAll = async (e) => {
    e.preventDefault();
    setMsg({ type: '', text: '' });
    if (Number(form.PaperCodeDigits) + Number(form.SerialDigits) !== Number(form.TotalCodeLength)) {
      setMsg({
        type: 'error',
        text: `Digit length mismatch: ${form.PaperCodeDigits} + ${form.SerialDigits} must equal ${form.TotalCodeLength}.`,
      });
      return;
    }

    setSaving(true);
    try {
      await API.put(`/projects/${project.ID}`, projMeta);
      await API.put(`/projects/${project.ID}/config`, {
        ...form,
        PaperCodeDigits: Number(form.PaperCodeDigits),
        SerialDigits: Number(form.SerialDigits),
        TotalCodeLength: Number(form.TotalCodeLength),
      });
      setMsg({ type: 'success', text: 'Project details and workflow configuration saved.' });
      await onProjectUpdated(project.ID);
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to save configuration.' });
    } finally {
      setSaving(false);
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

      {!isAdmin && (
        <div className="px-4 py-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-center gap-2">
          <Shield size={15} />
          You are logged in as an Operational User. Project configuration is read-only.
        </div>
      )}

      {/* Project Details & Workflow Configuration */}
      <form onSubmit={handleSaveAll} className="bg-white rounded-xl border border-slate-200 shadow-xs p-6 space-y-6">
        <div className="flex items-center justify-between border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2">
            <Sliders size={18} className="text-indigo-600" />
            <h3 className="text-base font-bold text-slate-900">Project Details & Workflow Configuration</h3>
          </div>
          {isAdmin && (
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold flex items-center gap-2 cursor-pointer disabled:opacity-50"
            >
              <Save size={15} /> {saving ? 'Saving...' : 'Save Configuration'}
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Project Name</label>
            <input
              type="text"
              disabled={!isAdmin}
              value={projMeta.ProjectName}
              onChange={(e) => setProjMeta({ ...projMeta, ProjectName: e.target.value })}
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 disabled:bg-slate-50"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Examination Name</label>
            <input
              type="text"
              disabled={!isAdmin}
              value={projMeta.ExamName}
              onChange={(e) => setProjMeta({ ...projMeta, ExamName: e.target.value })}
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 disabled:bg-slate-50"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Year / Session</label>
            <input
              type="text"
              disabled={!isAdmin}
              value={projMeta.ExamSession}
              onChange={(e) => setProjMeta({ ...projMeta, ExamSession: e.target.value })}
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 disabled:bg-slate-50"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Status</label>
            <select
              disabled={!isAdmin}
              value={projMeta.Status}
              onChange={(e) => setProjMeta({ ...projMeta, Status: e.target.value })}
              className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 disabled:bg-slate-50"
            >
              <option value="ACTIVE">ACTIVE</option>
              <option value="DRAFT">DRAFT</option>
              <option value="ARCHIVED">ARCHIVED</option>
            </select>
          </div>
        </div>

        {/* Workflow Selection */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-2">
            Copy Identification Workflow (Mutually Exclusive)
          </label>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {WORKFLOW_OPTIONS.map((opt) => {
              const selected = form.WorkflowType === opt.value;
              return (
                <button
                  type="button"
                  key={opt.value}
                  disabled={!isAdmin}
                  onClick={() => applyWorkflowPreset(opt.value)}
                  className={`text-left p-3.5 rounded-xl border transition-all cursor-pointer disabled:cursor-default ${
                    selected
                      ? 'border-indigo-600 bg-indigo-50/70 ring-1 ring-indigo-600'
                      : 'border-slate-200 hover:border-slate-300 bg-white'
                  }`}
                >
                  <div className="text-xs font-bold text-slate-900">{opt.label}</div>
                  <div className="text-[11px] text-slate-500 mt-1 leading-relaxed">{opt.desc}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Feature Toggles */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-2">
            Module Feature Toggles (ON / OFF)
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {[
              ['EnableCopyReceiving', 'Copy Receiving'],
              ['EnableOMRGeneration', 'OMR No. & Sr. Generation'],
              ['EnableBarcodeImport', 'Barcode DAT Import', form.WorkflowType === 'ROLL_NUMBER_BASED'],
              ['EnableImageCorrection', 'Barcode Image Correction', form.WorkflowType === 'ROLL_NUMBER_BASED' || !form.EnableBarcodeImport],
            ].map(([key, label, forcedDisabled]) => (
              <label
                key={key}
                className={`flex items-center justify-between p-3 rounded-lg border border-slate-200 text-xs font-medium ${
                  forcedDisabled ? 'bg-slate-50 text-slate-400' : 'bg-white text-slate-700'
                }`}
              >
                <span>{label}</span>
                <input
                  type="checkbox"
                  disabled={!isAdmin || forcedDisabled}
                  checked={Boolean(form[key])}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    setForm((prev) => ({
                      ...prev,
                      [key]: checked,
                      ...(key === 'EnableBarcodeImport' && !checked ? { EnableImageCorrection: false } : {}),
                    }));
                  }}
                  className="h-4 w-4 accent-indigo-600"
                />
              </label>
            ))}
          </div>
        </div>

        {/* Digit Configuration (Standard & Three-Flap) */}
        {form.WorkflowType !== 'ROLL_NUMBER_BASED' && (
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-4">
            <div className="text-xs font-bold text-slate-800 uppercase tracking-wider">
              Configurable Copy Code Digit Structure
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Paper Code Digits</label>
                <input
                  type="number"
                  min={1}
                  max={15}
                  disabled={!isAdmin}
                  value={form.PaperCodeDigits}
                  onChange={(e) => {
                    const p = Number(e.target.value || 0);
                    setForm((prev) => ({
                      ...prev,
                      PaperCodeDigits: p,
                      TotalCodeLength: p + Number(prev.SerialDigits || 0),
                    }));
                  }}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Serial Number Digits</label>
                <input
                  type="number"
                  min={1}
                  max={15}
                  disabled={!isAdmin}
                  value={form.SerialDigits}
                  onChange={(e) => {
                    const s = Number(e.target.value || 0);
                    setForm((prev) => ({
                      ...prev,
                      SerialDigits: s,
                      TotalCodeLength: Number(prev.PaperCodeDigits || 0) + s,
                    }));
                  }}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Total Copy Code Length</label>
                <input
                  type="number"
                  min={2}
                  max={30}
                  disabled={!isAdmin}
                  value={form.TotalCodeLength}
                  onChange={(e) => setForm({ ...form, TotalCodeLength: Number(e.target.value || 0) })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white"
                />
              </div>
            </div>
          </div>
        )}

        {/* RollNo Sorting Configuration */}
        {form.WorkflowType === 'ROLL_NUMBER_BASED' && (
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
            <div className="text-xs font-bold text-slate-800 uppercase tracking-wider">
              RegData Sorting Priority (Roll Number-Based Mode)
            </div>
            <div className="flex flex-wrap gap-2">
              {form.RollNoSortOrder.map((f, idx) => (
                <div
                  key={f}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-white border border-slate-300 rounded-lg text-xs font-semibold text-slate-700"
                >
                  <span className="text-indigo-600">{idx + 1}.</span>
                  <span>{SORT_LABELS[f] || f}</span>
                  {isAdmin && (
                    <div className="flex items-center ml-1">
                      <button type="button" onClick={() => moveSortField(idx, -1)} className="p-0.5 hover:text-indigo-600">
                        <ArrowUp size={12} />
                      </button>
                      <button type="button" onClick={() => moveSortField(idx, 1)} className="p-0.5 hover:text-indigo-600">
                        <ArrowDown size={12} />
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </form>
    </div>
  );
}
