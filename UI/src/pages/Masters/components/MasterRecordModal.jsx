import { useState, useMemo } from 'react';
import { X, Save, Search, AlertTriangle, RefreshCw } from 'lucide-react';
import API from '@/services/api';

export default function MasterRecordModal({ master, record, onClose, onSaved }) {
  const isEdit = Boolean(record);

  const [formState, setFormState] = useState(() => {
    const initial = {};
    master.fields.forEach((f) => {
      const val = record ? record[f.name] : '';
      initial[f.name] = val === null || val === undefined ? '' : String(val);
    });
    return initial;
  });

  const [fieldFilter, setFieldFilter] = useState('');
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const visibleFields = useMemo(() => {
    const q = fieldFilter.trim().toLowerCase();
    if (!q) return master.fields;
    return master.fields.filter(
      (f) =>
        f.name.toLowerCase().includes(q) || f.label.toLowerCase().includes(q)
    );
  }, [master.fields, fieldFilter]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrorMsg('');

    try {
      const payload = {};
      master.fields.forEach((f) => {
        const val = formState[f.name];
        if (!isEdit && f.name === master.pkField && master.pkAuto && (!val || !val.trim())) {
          return;
        }
        payload[f.name] = val === '' ? null : val;
      });

      if (isEdit) {
        const pkVal = record[master.pkField];
        await API.put(`/masters/${master.key}/${encodeURIComponent(pkVal)}`, payload);
      } else {
        await API.post(`/masters/${master.key}`, payload);
      }
      if (onSaved) onSaved();
      onClose();
    } catch (err) {
      setErrorMsg(err.response?.data?.Message || err.message || 'Failed to save record.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
      <form
        onSubmit={handleSubmit}
        className="bg-white rounded-xl border border-slate-200 shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden"
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50/80">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              {isEdit ? `Edit ${master.title}` : `Add New Record — ${master.title}`}
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              {isEdit
                ? `${master.pkField}: ${record[master.pkField]}`
                : master.pkAuto
                ? `Leave ${master.pkField} blank to auto-generate, or enter an explicit ID.`
                : `${master.pkField} is required.`}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 transition-colors cursor-pointer"
          >
            <X size={18} />
          </button>
        </div>

        {/* Field search for wide tables */}
        {master.fields.length > 12 && (
          <div className="px-6 py-3 border-b border-slate-200 bg-white flex items-center gap-2">
            <Search size={15} className="text-slate-400" />
            <input
              type="text"
              value={fieldFilter}
              onChange={(e) => setFieldFilter(e.target.value)}
              placeholder={`Filter ${master.fields.length} fields by name...`}
              className="w-full text-xs text-slate-800 focus:outline-none"
            />
            {fieldFilter && (
              <button
                type="button"
                onClick={() => setFieldFilter('')}
                className="text-xs text-slate-400 hover:text-slate-700 cursor-pointer"
              >
                Clear
              </button>
            )}
          </div>
        )}

        {/* Form Body */}
        <div className="p-6 overflow-y-auto flex-1 space-y-4">
          {errorMsg && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-start gap-2">
              <AlertTriangle size={16} className="shrink-0 mt-0.5 text-rose-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {visibleFields.map((f) => {
              const isPkField = f.name === master.pkField;
              const disabled = isEdit && isPkField;
              return (
                <div key={f.name} className="flex flex-col gap-1">
                  <label className="text-[11px] font-semibold text-slate-700 flex items-center justify-between">
                    <span>
                      {f.label}{' '}
                      {f.required && <span className="text-rose-500">*</span>}
                    </span>
                    <span className="text-[10px] font-mono text-slate-400">{f.name}</span>
                  </label>
                  <input
                    type={f.type === 'int' ? 'number' : 'text'}
                    value={formState[f.name] ?? ''}
                    disabled={disabled}
                    required={f.required}
                    placeholder={
                      isPkField && !isEdit && master.pkAuto
                        ? 'Auto-generated if blank'
                        : f.type === 'datetime'
                        ? 'YYYY-MM-DD HH:MM:SS'
                        : ''
                    }
                    onChange={(e) =>
                      setFormState((prev) => ({ ...prev, [f.name]: e.target.value }))
                    }
                    className={`px-3 py-2 rounded-lg border text-xs transition-colors focus:outline-none ${
                      disabled
                        ? 'bg-slate-100 border-slate-200 text-slate-500 cursor-not-allowed'
                        : 'bg-white border-slate-300 text-slate-900 focus:border-indigo-500'
                    }`}
                  />
                </div>
              );
            })}
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex items-center justify-end gap-2.5">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-100 text-xs font-semibold cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-sm disabled:opacity-50 cursor-pointer"
          >
            {saving ? <RefreshCw size={14} className="animate-spin" /> : <Save size={14} />}
            {isEdit ? 'Save Changes' : 'Create Record'}
          </button>
        </div>
      </form>
    </div>
  );
}
