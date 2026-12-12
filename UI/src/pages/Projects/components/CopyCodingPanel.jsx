import React, { useEffect, useState } from 'react';
import {
  Barcode,
  Eye,
  CheckCircle2,
  AlertCircle,
  ArrowUp,
  ArrowDown,
  Search,
  Printer,
} from 'lucide-react';
import API from '@/services/api';
import AwardSheetPrintModal from '@/pages/Projects/components/AwardSheetPrintModal';

const SORT_LABELS = {
  course_id: 'Course ID',
  paper_code: 'Paper Code',
  center_id: 'Centre Code',
  college_id: 'College Code',
  rollno: 'Roll Number',
};

export default function CopyCodingPanel({ project }) {
  const cfg = project?.Configuration || {};
  const isRollNoMode = cfg.WorkflowType === 'ROLL_NUMBER_BASED' || cfg.EnableRollNoCopyCoding;

  const [summary, setSummary] = useState([]);
  const [selectedPaper, setSelectedPaper] = useState('');
  const [startingOmrNo, setStartingOmrNo] = useState('200001');
  const [sortOrder, setSortOrder] = useState(
    cfg.RollNoSortOrder || ['course_id', 'paper_code', 'center_id', 'college_id', 'rollno']
  );

  const [previewData, setPreviewData] = useState(null);
  const [records, setRecords] = useState([]);
  const [totalRecords, setTotalRecords] = useState(0);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });
  const [printRange, setPrintRange] = useState({ omrFrom: '', omrTo: '' });
  const [printData, setPrintData] = useState(null);
  const [showPrintModal, setShowPrintModal] = useState(false);

  const loadData = async () => {
    if (!project?.ID) return;
    try {
      const [sRes, cRes] = await Promise.all([
        API.get(`/projects/${project.ID}/copy-receiving/summary`),
        API.get(`/projects/${project.ID}/copy-coding`, {
          params: { paperCode: selectedPaper || undefined, search: search || undefined, pageSize: 100 },
        }),
      ]);
      setSummary(sRes.data?.Summary || []);
      setRecords(cRes.data?.Items || []);
      setTotalRecords(cRes.data?.Total || 0);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    setPreviewData(null);
    setSortOrder(cfg.RollNoSortOrder || ['course_id', 'paper_code', 'center_id', 'college_id', 'rollno']);
    loadData();
  }, [project?.ID]);

  const moveSort = (idx, dir) => {
    const arr = [...sortOrder];
    const target = idx + dir;
    if (target < 0 || target >= arr.length) return;
    [arr[idx], arr[target]] = [arr[target], arr[idx]];
    setSortOrder(arr);
  };

  const handlePreviewOrConfirm = async (isPreview) => {
    setMsg({ type: '', text: '' });
    setLoading(true);
    try {
      if (isRollNoMode) {
        const res = await API.post(`/projects/${project.ID}/copy-coding/rollno-generate`, {
          PaperCode: selectedPaper || null,
          DefaultStartingOMRNo: cfg.EnableOMRGeneration ? startingOmrNo : null,
          SortOrder: sortOrder,
          Preview: isPreview,
        });
        if (isPreview) {
          setPreviewData(res.data);
        } else {
          setPreviewData(null);
          setMsg({ type: 'success', text: res.data?.Message || 'Roll number copy coding generated.' });
          await loadData();
        }
      } else {
        if (!selectedPaper) {
          setMsg({ type: 'error', text: 'Please select a Paper Code first.' });
          setLoading(false);
          return;
        }
        const res = await API.post(`/projects/${project.ID}/copy-coding/generate`, {
          PaperCode: selectedPaper,
          StartingOMRNo: cfg.EnableOMRGeneration ? startingOmrNo : null,
          Preview: isPreview,
        });
        if (isPreview) {
          setPreviewData(res.data);
        } else {
          setPreviewData(null);
          setMsg({ type: 'success', text: res.data?.Message || 'Copy coding generated.' });
          await loadData();
        }
      }
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Operation failed.' });
    } finally {
      setLoading(false);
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

      {/* Generator Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2">
            <Barcode size={18} className="text-indigo-600" />
            <div>
              <h3 className="text-base font-bold text-slate-900">
                {isRollNoMode
                  ? 'Roll Number-Based Copy Coding & OMR Allocation'
                  : cfg.WorkflowType === 'THREE_FLAP'
                  ? `Three-Flap Copy Coding (${cfg.PaperCodeDigits}+${cfg.SerialDigits}=${cfg.TotalCodeLength} Digits) & OMR`
                  : `Standard Copy Coding (${cfg.PaperCodeDigits}+${cfg.SerialDigits}=${cfg.TotalCodeLength} Digits) & OMR`}
              </h3>
              <p className="text-xs text-slate-500">
                {isRollNoMode
                  ? 'Uses sorted RegData Roll Numbers as identification instead of generated barcodes.'
                  : 'Generates sequential Copy Codes from consolidated Copy Receiving totals and allocates 25 copies per OMR No.'}
              </p>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              {isRollNoMode ? 'Paper Code (Optional Filter)' : 'Paper Code (Consolidated)'}
            </label>
            {isRollNoMode ? (
              <input
                type="text"
                placeholder="All Papers or specific Paper Code"
                value={selectedPaper}
                onChange={(e) => setSelectedPaper(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              />
            ) : (
              <select
                value={selectedPaper}
                onChange={(e) => {
                  setSelectedPaper(e.target.value);
                  setPreviewData(null);
                }}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
              >
                <option value="">Select Paper Code</option>
                {summary.map((s) => (
                  <option key={s.PAPER_CODE} value={s.PAPER_CODE}>
                    {s.PAPER_CODE} — {s.PAPER_NAME} ({s.TOTAL_COPIES} copies, {s.CENTRES_COUNT}/{s.EXPECTED_CENTRES_COUNT ?? s.CENTRES_COUNT} centres)
                    {s.IS_CODED
                      ? ' [Coded]'
                      : s.ALL_CENTRES_RECEIVED === false
                      ? ` [${s.PENDING_CENTRES_COUNT} pending]`
                      : ' [Ready]'}
                  </option>
                ))}
              </select>
            )}
          </div>

          {cfg.EnableOMRGeneration && (
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Starting 6-Digit OMR No. (Per Paper)
              </label>
              <input
                type="text"
                maxLength={6}
                value={startingOmrNo}
                onChange={(e) => setStartingOmrNo(e.target.value)}
                placeholder="200001"
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 font-mono"
              />
            </div>
          )}

          <div className="md:col-span-2 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={loading}
              onClick={() => handlePreviewOrConfirm(true)}
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold flex items-center gap-2 cursor-pointer disabled:opacity-50"
            >
              <Eye size={15} /> Preview Generation
            </button>
            {previewData && (
              <button
                type="button"
                disabled={loading}
                onClick={() => handlePreviewOrConfirm(false)}
                className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold flex items-center gap-2 cursor-pointer disabled:opacity-50"
              >
                <CheckCircle2 size={15} /> Confirm & Generate
              </button>
            )}
          </div>
        </div>

        {/* Sort Order in RollNo Mode */}
        {isRollNoMode && (
          <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-[11px] font-bold text-slate-600 uppercase mb-2">
              Active Sorting Sequence (Editable before Preview)
            </div>
            <div className="flex flex-wrap gap-2">
              {sortOrder.map((f, idx) => (
                <div
                  key={f}
                  className="flex items-center gap-1.5 px-2.5 py-1 bg-white border border-slate-300 rounded text-xs font-medium"
                >
                  <span className="text-indigo-600 font-bold">{idx + 1}.</span>
                  <span>{SORT_LABELS[f] || f}</span>
                  <button type="button" onClick={() => moveSort(idx, -1)} className="p-0.5 hover:text-indigo-600">
                    <ArrowUp size={12} />
                  </button>
                  <button type="button" onClick={() => moveSort(idx, 1)} className="p-0.5 hover:text-indigo-600">
                    <ArrowDown size={12} />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Preview Panel */}
        {previewData && (
          <div className="border border-indigo-200 rounded-xl bg-indigo-50/40 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="font-bold text-indigo-900">
                Preview Ready —{' '}
                {isRollNoMode
                  ? `${previewData.TotalRecords} Roll Number records`
                  : `${previewData.TotalCopies} Copy Codes (${previewData.FirstCopyCode} → ${previewData.LastCopyCode})`}
              </div>
              {previewData.EndingOMRNo && (
                <span className="px-2.5 py-1 rounded bg-white border border-indigo-200 font-mono text-indigo-700 font-semibold">
                  OMR Range: {previewData.StartingOMRNo || 'Per-Paper'} → {previewData.EndingOMRNo}
                </span>
              )}
            </div>

            <div className="max-h-64 overflow-y-auto bg-white rounded-lg border border-indigo-100">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 sticky top-0">
                  <tr>
                    <th className="py-2 px-3">Seq</th>
                    <th className="py-2 px-3">Paper Code</th>
                    {isRollNoMode ? (
                      <>
                        <th className="py-2 px-3">Course</th>
                        <th className="py-2 px-3">Centre</th>
                        <th className="py-2 px-3">Roll No</th>
                      </>
                    ) : (
                      <>
                        <th className="py-2 px-3">Paper Part</th>
                        <th className="py-2 px-3">Serial Part</th>
                        <th className="py-2 px-3">Copy Code</th>
                      </>
                    )}
                    <th className="py-2 px-3">OMR No</th>
                    <th className="py-2 px-3">OMR Sr</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono">
                  {(previewData.PreviewRows || []).map((r, i) => (
                    <tr key={i}>
                      <td className="py-1.5 px-3">{r.SEQUENCE_NO}</td>
                      <td className="py-1.5 px-3">{r.PAPER_CODE}</td>
                      {isRollNoMode ? (
                        <>
                          <td className="py-1.5 px-3">{r.COURSE_ID}</td>
                          <td className="py-1.5 px-3">{r.CENTER_CODE}</td>
                          <td className="py-1.5 px-3 font-bold text-slate-900">{r.ROLLNO}</td>
                        </>
                      ) : (
                        <>
                          <td className="py-1.5 px-3 text-indigo-700">{r.PAPER_CODE_PART}</td>
                          <td className="py-1.5 px-3 text-emerald-700">{r.SERIAL_NUMBER_PART}</td>
                          <td className="py-1.5 px-3 font-bold text-slate-900">{r.COPY_CODE}</td>
                        </>
                      )}
                      <td className="py-1.5 px-3">{r.OMR_NO || '—'}</td>
                      <td className="py-1.5 px-3">{r.OMR_SR || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Generated Records Browser */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h4 className="font-bold text-sm text-slate-900">
            Generated Copy Coding & OMR Allocation ({totalRecords})
          </h4>
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search size={14} className="absolute left-2.5 top-2 text-slate-400" />
              <input
                type="text"
                placeholder="Search Copy Code / RollNo / OMR..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && loadData()}
                className="pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg"
              />
            </div>
            <button
              type="button"
              onClick={loadData}
              className="px-3 py-1.5 text-xs font-semibold bg-slate-100 hover:bg-slate-200 rounded-lg cursor-pointer"
            >
              Filter
            </button>
          </div>
        </div>

        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead className="bg-slate-50 border-y border-slate-200 sticky top-0">
              <tr>
                <th className="py-2 px-3">Paper Code</th>
                <th className="py-2 px-3">Paper Part</th>
                <th className="py-2 px-3">Serial Part</th>
                <th className="py-2 px-3">Copy Code / BCode</th>
                <th className="py-2 px-3">Roll No</th>
                <th className="py-2 px-3">OMR No</th>
                <th className="py-2 px-3">OMR Sr</th>
                <th className="py-2 px-3">Workflow</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono">
              {records.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-6 text-center text-slate-400 font-sans">
                    No generated records yet.
                  </td>
                </tr>
              ) : (
                records.map((r) => (
                  <tr key={r.ID}>
                    <td className="py-2 px-3">{r.PAPER_CODE}</td>
                    <td className="py-2 px-3 text-indigo-700">{r.PAPER_CODE_PART || '—'}</td>
                    <td className="py-2 px-3 text-emerald-700">{r.SERIAL_NUMBER_PART || '—'}</td>
                    <td className="py-2 px-3 font-bold text-slate-900">{r.BCODE}</td>
                    <td className="py-2 px-3">{r.ROLLNO || '—'}</td>
                    <td className="py-2 px-3">{r.OMR_NO || '—'}</td>
                    <td className="py-2 px-3">{r.OMR_SR || '—'}</td>
                    <td className="py-2 px-3 font-sans">{r.WORKFLOW_TYPE || r.CD_TYPE}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {cfg.EnableOMRGeneration && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">OMR No. From</label>
            <input
              type="text"
              maxLength={6}
              value={printRange.omrFrom}
              onChange={(e) => setPrintRange((p) => ({ ...p, omrFrom: e.target.value }))}
              placeholder="200001"
              className="w-32 px-3 py-1.5 text-xs border border-slate-300 rounded-lg font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">OMR No. To</label>
            <input
              type="text"
              maxLength={6}
              value={printRange.omrTo}
              onChange={(e) => setPrintRange((p) => ({ ...p, omrTo: e.target.value }))}
              placeholder="200005"
              className="w-32 px-3 py-1.5 text-xs border border-slate-300 rounded-lg font-mono"
            />
          </div>
          <button
            type="button"
            onClick={async () => {
              setMsg({ type: '', text: '' });
              try {
                const res = await API.get(`/projects/${project.ID}/copy-coding/award-sheets`, {
                  params: {
                    omrFrom: printRange.omrFrom,
                    omrTo: printRange.omrTo || printRange.omrFrom,
                    codingType: 'ALL',
                  },
                });
                setPrintData(res.data);
                setShowPrintModal(true);
              } catch (err) {
                setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to load OMR Award Sheet.' });
              }
            }}
            className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <Printer size={14} /> Print OMR Award Sheet
          </button>
        </div>
      )}

      {showPrintModal && printData && (
        <AwardSheetPrintModal data={printData} onClose={() => setShowPrintModal(false)} />
      )}
    </div>
  );
}
