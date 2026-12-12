import { useEffect, useState, useCallback, useMemo } from 'react';
import {
  Users,
  Files,
  FileCheck2,
  Barcode,
  BarChart3,
  Printer,
  Edit3,
  Trash2,
  Check,
  X,
  AlertCircle,
  CheckCircle2,
  Search,
  RefreshCw,
} from 'lucide-react';
import API from '@/services/api';
import AwardSheetPrintModal from '@/pages/Projects/components/AwardSheetPrintModal';

export default function CopyCodingWorkflowPanel({ project }) {
  const projectId = project?.ID;
  const cfg = project?.Configuration || {};

  // Top KPI Stats
  const [stats, setStats] = useState({
    TotalStudents: 0,
    TotalCopies: 0,
    TotalCopiesReceived: 0,
    TotalCodingCompleted: 0,
  });

  // Dropdown data
  const [centres, setCentres] = useState([]);
  const [centrePapers, setCentrePapers] = useState([]);
  const [summary, setSummary] = useState([]);
  const [records, setRecords] = useState([]);
  const [codingRecords, setCodingRecords] = useState([]);
  const [codingTotal, setCodingTotal] = useState(0);
  const [codingSearch, setCodingSearch] = useState('');

  // Card 1: Copy Receiving Entry Form
  const [recvForm, setRecvForm] = useState({
    CenterCode: '',
    PaperCode: '',
    CopyCount: '',
    AbsentCount: '',
  });
  const [absentTouched, setAbsentTouched] = useState(false);
  const [recvSubmitting, setRecvSubmitting] = useState(false);

  // Card 2: Generate Coding OMR/PACKET Form
  const [genForm, setGenForm] = useState({
    PaperCode: '',
    CodingType: 'Award Sheet',
    NoOfCopies: '',
    StartingOMRNo: '200001',
  });
  const [genSubmitting, setGenSubmitting] = useState(false);

  // Card 3: Print OMR Award Sheet Form
  const [printForm, setPrintForm] = useState({
    CodingType: 'Award Sheet',
    OMRFrom: '',
    OMRTo: '',
  });
  const [printGenerating, setPrintGenerating] = useState(false);
  const [printData, setPrintData] = useState(null);
  const [showPrintModal, setShowPrintModal] = useState(false);

  // Bottom tables & inline editing
  const [activeSubTab, setActiveSubTab] = useState('summary'); // 'summary' | 'receiving' | 'coding'
  const [editingId, setEditingId] = useState(null);
  const [editVals, setEditVals] = useState({ CopyCount: 0, AbsentCount: 0 });
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadAll = useCallback(async () => {
    if (!projectId) return;
    try {
      const [stRes, cRes, sumRes, rRes, omrRes, ccRes] = await Promise.all([
        API.get(`/projects/${projectId}/copy-workflow/stats`),
        API.get(`/projects/${projectId}/copy-receiving/centres`),
        API.get(`/projects/${projectId}/copy-receiving/summary`),
        API.get(`/projects/${projectId}/copy-receiving`),
        API.get(`/projects/${projectId}/copy-coding/next-omr`),
        API.get(`/projects/${projectId}/copy-coding`, {
          params: { search: codingSearch || undefined, pageSize: 100 },
        }),
      ]);
      if (stRes.data?.Stats) setStats(stRes.data.Stats);
      setCentres(cRes.data?.Centres || []);
      setSummary(sumRes.data?.Summary || []);
      setRecords(rRes.data?.Records || []);
      setCodingRecords(ccRes.data?.Items || []);
      setCodingTotal(ccRes.data?.Total || 0);

      const nextOmr = omrRes.data?.NextOMRNo;
      if (nextOmr) {
        setGenForm((prev) => ({
          ...prev,
          StartingOMRNo: prev.StartingOMRNo === '200001' || !prev.StartingOMRNo ? nextOmr : prev.StartingOMRNo,
        }));
      }
    } catch (err) {
      console.error('Failed to load copy coding workflow data:', err);
    }
  }, [projectId, codingSearch]);

  useEffect(() => {
    const t = Promise.resolve().then(() => {
      loadAll();
    });
    return () => {
      void t;
    };
  }, [loadAll]);

  // Load papers for selected Centre from exam_marks
  useEffect(() => {
    if (!projectId || !recvForm.CenterCode) {
      return;
    }
    let active = true;
    API.get(`/projects/${projectId}/copy-receiving/papers`, {
      params: { centerCode: recvForm.CenterCode },
    })
      .then((res) => {
        if (active) setCentrePapers(res.data?.Papers || []);
      })
      .catch(() => {
        if (active) setCentrePapers([]);
      });
    return () => {
      active = false;
    };
  }, [projectId, recvForm.CenterCode]);

  const selectedCentrePaper = useMemo(
    () => centrePapers.find((p) => p.PAP_CODE === recvForm.PaperCode) || null,
    [centrePapers, recvForm.PaperCode]
  );

  const selectedGenPaper = useMemo(
    () => summary.find((s) => s.PAPER_CODE === genForm.PaperCode) || null,
    [summary, genForm.PaperCode]
  );

  const handleCopiesChange = (val) => {
    const expected = selectedCentrePaper?.EXPECTED_COPIES;
    setRecvForm((prev) => {
      let nextAbsent = prev.AbsentCount;
      if (!absentTouched && expected !== null && expected !== undefined && val !== '') {
        const num = Number(val);
        if (!Number.isNaN(num)) {
          nextAbsent = String(Math.max(0, expected - num));
        }
      }
      return { ...prev, CopyCount: val, AbsentCount: nextAbsent };
    });
  };

  const handleRecvSubmit = async (e) => {
    e.preventDefault();
    setMsg({ type: '', text: '' });
    setRecvSubmitting(true);
    try {
      await API.post(`/projects/${projectId}/copy-receiving`, {
        CenterCode: recvForm.CenterCode,
        PaperCode: recvForm.PaperCode,
        CopyCount: Number(recvForm.CopyCount),
        AbsentCount: Number(recvForm.AbsentCount || 0),
      });
      setMsg({ type: 'success', text: 'Copy receiving entry submitted successfully.' });
      setRecvForm((prev) => ({ ...prev, PaperCode: '', CopyCount: '', AbsentCount: '' }));
      setAbsentTouched(false);
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to save copy receiving entry.' });
    } finally {
      setRecvSubmitting(false);
    }
  };

  const handleGenPaperSelect = (paperCode) => {
    const found = summary.find((s) => s.PAPER_CODE === paperCode);
    const copies = found ? (found.REMAINING_COPIES > 0 ? found.REMAINING_COPIES : found.TOTAL_COPIES) : '';
    setGenForm((prev) => ({
      ...prev,
      PaperCode: paperCode,
      NoOfCopies: copies === '' ? '' : String(copies),
    }));
  };

  const handleGenerateSubmit = async (e) => {
    e.preventDefault();
    setMsg({ type: '', text: '' });
    if (!genForm.PaperCode) {
      setMsg({ type: 'error', text: 'Please select a Paper Code to generate OMR/Label.' });
      return;
    }
    if (selectedGenPaper && selectedGenPaper.ALL_CENTRES_RECEIVED === false) {
      setMsg({
        type: 'error',
        text: `Cannot generate OMR/Label for Paper ${selectedGenPaper.PAPER_CODE}: received ${selectedGenPaper.CENTRES_COUNT} of ${selectedGenPaper.EXPECTED_CENTRES_COUNT} centres. Receive copies from all remaining ${selectedGenPaper.PENDING_CENTRES_COUNT} centre(s) first.`,
      });
      return;
    }
    setGenSubmitting(true);
    try {
      const res = await API.post(`/projects/${projectId}/copy-coding/generate`, {
        PaperCode: genForm.PaperCode,
        CodingType: genForm.CodingType,
        StartingOMRNo: cfg.EnableOMRGeneration ? genForm.StartingOMRNo : null,
        Preview: false,
      });
      const startOmr = res.data?.StartingOMRNo || '';
      const endOmr = res.data?.EndingOMRNo || startOmr;
      setMsg({
        type: 'success',
        text: res.data?.Message || 'OMR / Copy Coding generated successfully.',
      });
      if (startOmr) {
        setPrintForm({
          CodingType: genForm.CodingType,
          OMRFrom: startOmr,
          OMRTo: endOmr,
        });
      }
      setGenForm((prev) => ({ ...prev, PaperCode: '', NoOfCopies: '' }));
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to generate coding.' });
    } finally {
      setGenSubmitting(false);
    }
  };

  const handlePreparePrint = async (e) => {
    e.preventDefault();
    setMsg({ type: '', text: '' });
    if (!printForm.OMRFrom.trim()) {
      setMsg({ type: 'error', text: 'Please enter OMR No. From.' });
      return;
    }
    setPrintGenerating(true);
    try {
      const res = await API.get(`/projects/${projectId}/copy-coding/award-sheets`, {
        params: {
          codingType: printForm.CodingType,
          omrFrom: printForm.OMRFrom.trim(),
          omrTo: (printForm.OMRTo || printForm.OMRFrom).trim(),
        },
      });
      setPrintData(res.data);
      setShowPrintModal(true);
    } catch (err) {
      setPrintData(null);
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Failed to load OMR Award Sheet.' });
    } finally {
      setPrintGenerating(false);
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
      setMsg({ type: 'success', text: 'Copy receiving entry updated.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Update failed.' });
    }
  };

  const handleDelete = async (id) => {
    setMsg({ type: '', text: '' });
    try {
      await API.delete(`/projects/${projectId}/copy-receiving/${id}`);
      setMsg({ type: 'success', text: 'Copy receiving entry deleted.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: err.response?.data?.Message || 'Delete failed.' });
    }
  };

  return (
    <div className="space-y-6">
      {/* Top 4 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 flex items-center justify-between shadow-xs">
          <div className="p-2.5 rounded-lg bg-rose-50 text-rose-600">
            <Users size={22} />
          </div>
          <div className="text-right">
            <div className="text-xl font-extrabold text-slate-900">
              {stats.TotalStudents.toLocaleString()}
            </div>
            <div className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wide">
              No. of Students
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 flex items-center justify-between shadow-xs">
          <div className="p-2.5 rounded-lg bg-teal-50 text-teal-600">
            <Files size={22} />
          </div>
          <div className="text-right">
            <div className="text-xl font-extrabold text-slate-900">
              {stats.TotalCopies.toLocaleString()}
            </div>
            <div className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wide">
              No. of Copies
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 flex items-center justify-between shadow-xs">
          <div className="p-2.5 rounded-lg bg-sky-50 text-sky-600">
            <FileCheck2 size={22} />
          </div>
          <div className="text-right">
            <div className="text-xl font-extrabold text-slate-900">
              {stats.TotalCopiesReceived.toLocaleString()}
            </div>
            <div className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wide">
              No. of Copies Received
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 flex items-center justify-between shadow-xs">
          <div className="p-2.5 rounded-lg bg-emerald-50 text-emerald-600">
            <Barcode size={22} />
          </div>
          <div className="text-right">
            <div className="text-xl font-extrabold text-slate-900">
              {stats.TotalCodingCompleted.toLocaleString()}
            </div>
            <div className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wide">
              No. of Coding Completed
            </div>
          </div>
        </div>
      </div>

      {/* Status Message */}
      {msg.text && (
        <div
          className={`flex items-center justify-between gap-2 px-4 py-3 rounded-lg text-sm border ${
            msg.type === 'error'
              ? 'bg-rose-50 border-rose-200 text-rose-700'
              : 'bg-emerald-50 border-emerald-200 text-emerald-700'
          }`}
        >
          <div className="flex items-center gap-2">
            {msg.type === 'error' ? <AlertCircle size={16} /> : <CheckCircle2 size={16} />}
            <span>{msg.text}</span>
          </div>
          <button type="button" onClick={() => setMsg({ type: '', text: '' })} className="opacity-70 hover:opacity-100 cursor-pointer">
            <X size={15} />
          </button>
        </div>
      )}

      {/* Main 3-Card Operational Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        {/* Card 1: Copy Receiving Entry */}
        <form
          onSubmit={handleRecvSubmit}
          className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden"
        >
          <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Copy Receiving Entry</h3>
            <button
              type="button"
              onClick={() => setActiveSubTab('receiving')}
              title="View Copy Receiving Records"
              className="p-1.5 rounded-md text-emerald-600 hover:bg-emerald-50 cursor-pointer"
            >
              <BarChart3 size={16} />
            </button>
          </div>

          <div className="p-5 space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Centre Code/Name<span className="text-rose-500">*</span>
              </label>
              <select
                value={recvForm.CenterCode}
                onChange={(e) => {
                  const val = e.target.value;
                  if (!val) setCentrePapers([]);
                  setRecvForm({
                    CenterCode: val,
                    PaperCode: '',
                    CopyCount: '',
                    AbsentCount: '',
                  });
                  setAbsentTouched(false);
                }}
                required
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white focus:outline-none focus:border-emerald-600"
              >
                <option value="">--Select--</option>
                {centres.map((c) => (
                  <option key={c.CENTRE_ID} value={c.CENTRE_ID}>
                    {c.DISPLAY_LABEL || `${c.CENTRE_ID} / ${c.CENTRE_NAME}`}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
              <div className="sm:col-span-6">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Paper Code<span className="text-rose-500">*</span>
                </label>
                <select
                  value={recvForm.PaperCode}
                  onChange={(e) => {
                    setRecvForm((prev) => ({
                      ...prev,
                      PaperCode: e.target.value,
                      CopyCount: '',
                      AbsentCount: '',
                    }));
                    setAbsentTouched(false);
                  }}
                  required
                  disabled={!recvForm.CenterCode}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white focus:outline-none focus:border-emerald-600 disabled:bg-slate-50"
                >
                  <option value="">--Select--</option>
                  {centrePapers.map((p) => (
                    <option key={p.PAP_CODE} value={p.PAP_CODE}>
                      {p.DISPLAY_LABEL || `${p.PAP_CODE} - ${p.PAP_NAME}`}
                      {p.ALREADY_RECEIVED ? ` [Recv: ${p.RECEIVED_COPY}]` : ''}
                    </option>
                  ))}
                </select>
              </div>

              <div className="sm:col-span-3">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  No. of Copies<span className="text-rose-500">*</span>
                </label>
                <input
                  type="number"
                  min={0}
                  max={selectedCentrePaper?.EXPECTED_COPIES ?? undefined}
                  value={recvForm.CopyCount}
                  onChange={(e) => handleCopiesChange(e.target.value)}
                  placeholder={
                    selectedCentrePaper?.EXPECTED_COPIES !== null &&
                    selectedCentrePaper?.EXPECTED_COPIES !== undefined
                      ? `Max ${selectedCentrePaper.EXPECTED_COPIES}`
                      : '0'
                  }
                  required
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 focus:outline-none focus:border-emerald-600"
                />
              </div>

              <div className="sm:col-span-3">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  No. of Absent<span className="text-rose-500">*</span>
                </label>
                <input
                  type="number"
                  min={0}
                  max={selectedCentrePaper?.EXPECTED_COPIES ?? undefined}
                  value={recvForm.AbsentCount}
                  onChange={(e) => {
                    setAbsentTouched(true);
                    setRecvForm((prev) => ({ ...prev, AbsentCount: e.target.value }));
                  }}
                  placeholder="0"
                  required
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 focus:outline-none focus:border-emerald-600"
                />
              </div>
            </div>

            {selectedCentrePaper && (
              <div className="text-[11px] text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 flex flex-wrap items-center justify-between gap-2">
                <span>
                  Exam Marks Candidates: <strong>{selectedCentrePaper.EXPECTED_COPIES ?? 'N/A'}</strong>
                  {selectedCentrePaper.MM ? ` • MM: ${selectedCentrePaper.MM}` : ''}
                </span>
                {selectedCentrePaper.ALREADY_RECEIVED && (
                  <span className="text-amber-700 font-semibold">
                    Already entered ({selectedCentrePaper.RECEIVED_COPY} copies, {selectedCentrePaper.RECEIVED_ABSENT} absent) — edit below if needed.
                  </span>
                )}
              </div>
            )}

            <div className="grid grid-cols-3 gap-3 pt-1">
              <button
                type="button"
                onClick={() => {
                  setCentrePapers([]);
                  setRecvForm({ CenterCode: '', PaperCode: '', CopyCount: '', AbsentCount: '' });
                  setAbsentTouched(false);
                }}
                className="px-4 py-2 rounded-lg bg-slate-500 hover:bg-slate-600 text-white text-xs font-semibold cursor-pointer"
              >
                Reset
              </button>
              <button
                type="submit"
                disabled={recvSubmitting}
                className="col-span-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer disabled:opacity-50 flex items-center justify-center gap-1.5"
              >
                {recvSubmitting && <RefreshCw size={13} className="animate-spin" />}
                Submit
              </button>
            </div>
          </div>
        </form>

        {/* Card 2: Generate Coding OMR/PACKET */}
        <form
          onSubmit={handleGenerateSubmit}
          className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden"
        >
          <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Generate Coding OMR/PACKET</h3>
            <span className="text-[11px] font-mono text-slate-500">
              {cfg.PaperCodeDigits || 6}+{cfg.SerialDigits || 5}={cfg.TotalCodeLength || 11} digits
            </span>
          </div>

          <div className="p-5 space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Paper Code<span className="text-rose-500">*</span>
              </label>
              <select
                value={genForm.PaperCode}
                onChange={(e) => handleGenPaperSelect(e.target.value)}
                required
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white focus:outline-none focus:border-emerald-600"
              >
                <option value="">--Select--</option>
                {summary.map((s) => {
                  const expCentres = s.EXPECTED_CENTRES_COUNT ?? s.CENTRES_COUNT;
                  const statusTag = s.IS_CODED
                    ? ' [Coded]'
                    : s.ALL_CENTRES_RECEIVED === false
                    ? ` [${s.PENDING_CENTRES_COUNT} centres pending]`
                    : s.PARTIALLY_CODED
                    ? ` [${s.REMAINING_COPIES} pending]`
                    : ' [Ready]';
                  return (
                    <option key={s.PAPER_CODE} value={s.PAPER_CODE}>
                      {s.DISPLAY_LABEL || `${s.PAPER_CODE} — ${s.PAPER_NAME}`} ({s.TOTAL_COPIES} copies, {s.CENTRES_COUNT}/{expCentres} centres){statusTag}
                    </option>
                  );
                })}
              </select>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Coading Type<span className="text-rose-500">*</span>
                </label>
                <select
                  value={genForm.CodingType}
                  onChange={(e) => setGenForm((prev) => ({ ...prev, CodingType: e.target.value }))}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white focus:outline-none focus:border-emerald-600"
                >
                  <option value="Award Sheet">Award Sheet</option>
                  <option value="Packet Label">Packet Label</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  No. of Copies<span className="text-rose-500">*</span>
                </label>
                <input
                  type="number"
                  readOnly
                  value={genForm.NoOfCopies}
                  placeholder="Auto from received"
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 bg-slate-50 text-slate-800 font-semibold"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Starting OMR No.<span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  maxLength={6}
                  value={genForm.StartingOMRNo}
                  onChange={(e) => setGenForm((prev) => ({ ...prev, StartingOMRNo: e.target.value }))}
                  required={Boolean(cfg.EnableOMRGeneration)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 font-mono focus:outline-none focus:border-emerald-600"
                />
              </div>
            </div>

            {selectedGenPaper && (
              <div className="space-y-2">
                <div className="text-[11px] text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 flex flex-wrap justify-between gap-2">
                  <span>
                    Centres Received:{' '}
                    <strong>
                      {selectedGenPaper.CENTRES_COUNT} / {selectedGenPaper.EXPECTED_CENTRES_COUNT ?? selectedGenPaper.CENTRES_COUNT}
                    </strong>{' '}
                    &bull; Present Copies: <strong>{selectedGenPaper.TOTAL_COPIES}</strong> (Absent:{' '}
                    <strong>{selectedGenPaper.TOTAL_ABSENT}</strong>)
                  </span>
                  <span>
                    Already Coded: <strong>{selectedGenPaper.GENERATED_COPY_CODES}</strong>
                  </span>
                </div>
                {selectedGenPaper.ALL_CENTRES_RECEIVED === false && (
                  <div className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
                    <strong>Waiting for all centres:</strong> {selectedGenPaper.PENDING_CENTRES_COUNT} centre(s) still pending
                    {selectedGenPaper.PENDING_CENTRES?.length
                      ? ` (${selectedGenPaper.PENDING_CENTRES.slice(0, 6).join(', ')}${
                          selectedGenPaper.PENDING_CENTRES_COUNT > 6 ? ', ...' : ''
                        })`
                      : ''}
                    . OMR/Label generation unlocks only after copies are received from all centres.
                  </div>
                )}
              </div>
            )}

            <div className="grid grid-cols-3 gap-3 pt-1">
              <button
                type="button"
                onClick={() => setGenForm((prev) => ({ ...prev, PaperCode: '', NoOfCopies: '' }))}
                className="px-4 py-2 rounded-lg bg-slate-500 hover:bg-slate-600 text-white text-xs font-semibold cursor-pointer"
              >
                Reset
              </button>
              <button
                type="submit"
                disabled={
                  genSubmitting ||
                  Boolean(selectedGenPaper && (selectedGenPaper.ALL_CENTRES_RECEIVED === false || selectedGenPaper.IS_CODED))
                }
                className="col-span-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-1.5"
              >
                {genSubmitting && <RefreshCw size={13} className="animate-spin" />}
                Submit &amp; Generate OMR/Label
              </button>
            </div>
          </div>
        </form>

        {/* Card 3: Print OMR Award Sheet */}
        <form
          onSubmit={handlePreparePrint}
          className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden"
        >
          <div className="px-5 py-3.5 border-b border-slate-100">
            <h3 className="text-sm font-bold text-slate-900">Print OMR Award Sheet</h3>
          </div>

          <div className="p-5 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Coading Type<span className="text-rose-500">*</span>
                </label>
                <select
                  value={printForm.CodingType}
                  onChange={(e) => setPrintForm((prev) => ({ ...prev, CodingType: e.target.value }))}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white focus:outline-none focus:border-emerald-600"
                >
                  <option value="Award Sheet">Award Sheet</option>
                  <option value="Packet Label">Packet Label</option>
                  <option value="ALL">All Types</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  OMR No. From<span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  maxLength={6}
                  value={printForm.OMRFrom}
                  onChange={(e) => setPrintForm((prev) => ({ ...prev, OMRFrom: e.target.value }))}
                  placeholder="224444"
                  required
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 font-mono focus:outline-none focus:border-emerald-600"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  OMR No. To<span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  maxLength={6}
                  value={printForm.OMRTo}
                  onChange={(e) => setPrintForm((prev) => ({ ...prev, OMRTo: e.target.value }))}
                  placeholder="224448"
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 font-mono focus:outline-none focus:border-emerald-600"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={printGenerating}
              className="w-full px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer disabled:opacity-50 flex items-center justify-center gap-2"
            >
              {printGenerating ? <RefreshCw size={14} className="animate-spin" /> : <Printer size={14} />}
              Print OMR Sheet
            </button>

            {printData && (
              <div className="flex items-center justify-between px-3.5 py-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
                <div className="flex items-center gap-2">
                  <span>
                    OMR Sheet Generated ({printData.TotalSheets} sheet(s))
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowPrintModal(true)}
                    className="font-bold text-indigo-700 hover:underline cursor-pointer"
                  >
                    Print OMR
                  </button>
                </div>
                <button
                  type="button"
                  onClick={() => setPrintData(null)}
                  className="text-emerald-600 hover:text-emerald-900 cursor-pointer"
                >
                  <X size={14} />
                </button>
              </div>
            )}
          </div>
        </form>

        {/* Quick Paper-Wise Consolidated Status Card */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">
              Consolidated Paper-Wise Status ({summary.length})
            </h3>
            <span className="text-[11px] text-slate-500">Across all centres</span>
          </div>
          <div className="max-h-60 overflow-y-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 sticky top-0 text-slate-600">
                <tr>
                  <th className="py-2 px-3">Paper Code</th>
                  <th className="py-2 px-3">Centres</th>
                  <th className="py-2 px-3">Received</th>
                  <th className="py-2 px-3">Coded</th>
                  <th className="py-2 px-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summary.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-slate-400">
                      No copy receiving entries yet.
                    </td>
                  </tr>
                ) : (
                  summary.map((s) => (
                    <tr key={s.PAPER_CODE} className="hover:bg-slate-50">
                      <td className="py-2 px-3">
                        <div className="font-bold text-slate-900">{s.PAPER_CODE}</div>
                        <div className="text-[10px] text-slate-500 truncate max-w-[180px]">
                          {s.PAPER_NAME}
                        </div>
                      </td>
                      <td className="py-2 px-3">
                        <span className="font-mono font-semibold">
                          {s.CENTRES_COUNT} / {s.EXPECTED_CENTRES_COUNT ?? s.CENTRES_COUNT}
                        </span>
                      </td>
                      <td className="py-2 px-3">
                        <div className="font-bold text-indigo-700">{s.TOTAL_COPIES}</div>
                        {s.TOTAL_ABSENT > 0 && (
                          <div className="text-[10px] text-slate-400">{s.TOTAL_ABSENT} absent</div>
                        )}
                      </td>
                      <td className="py-2 px-3 font-mono">{s.GENERATED_COPY_CODES}</td>
                      <td className="py-2 px-3">
                        {s.IS_CODED ? (
                          <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-700 font-semibold">
                            Completed
                          </span>
                        ) : s.ALL_CENTRES_RECEIVED === false ? (
                          <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold">
                            Pending ({s.PENDING_CENTRES_COUNT} centres)
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleGenPaperSelect(s.PAPER_CODE)}
                            className="px-2 py-0.5 rounded bg-amber-100 hover:bg-amber-200 text-amber-800 font-semibold cursor-pointer"
                          >
                            Code ({s.REMAINING_COPIES})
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
      </div>

      {/* Bottom Data Explorer Tabs */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3 bg-slate-50/70">
          <div className="inline-flex rounded-lg bg-slate-200/70 p-1">
            <button
              type="button"
              onClick={() => setActiveSubTab('summary')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                activeSubTab === 'summary' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'
              }`}
            >
              Receiving Entries ({records.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveSubTab('coding')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                activeSubTab === 'coding' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-600'
              }`}
            >
              Generated Copy Coding &amp; OMR ({codingTotal})
            </button>
          </div>

          {activeSubTab === 'coding' && (
            <div className="flex items-center gap-2">
              <div className="relative">
                <Search size={13} className="absolute left-2.5 top-2 text-slate-400" />
                <input
                  type="text"
                  value={codingSearch}
                  onChange={(e) => setCodingSearch(e.target.value)}
                  placeholder="Search BCODE / Paper / OMR..."
                  className="pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
                />
              </div>
              <button
                type="button"
                onClick={loadAll}
                className="px-3 py-1.5 text-xs font-semibold bg-white border border-slate-300 rounded-lg hover:bg-slate-50 cursor-pointer"
              >
                Refresh
              </button>
            </div>
          )}
        </div>

        {activeSubTab === 'coding' ? (
          <div className="overflow-x-auto max-h-80 overflow-y-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 sticky top-0 text-slate-600">
                <tr>
                  <th className="py-2.5 px-3">Paper Code</th>
                  <th className="py-2.5 px-3">Barcode</th>
                  <th className="py-2.5 px-3">BCODE</th>
                  <th className="py-2.5 px-3">OMR No</th>
                  <th className="py-2.5 px-3">OMR Sr</th>
                  <th className="py-2.5 px-3">Coding Type</th>
                  <th className="py-2.5 px-3">Session</th>
                  <th className="py-2.5 px-3">Created By</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {codingRecords.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="py-8 text-center text-slate-400 font-sans">
                      No copy coding records generated yet.
                    </td>
                  </tr>
                ) : (
                  codingRecords.map((r) => (
                    <tr key={r.ID} className="hover:bg-slate-50">
                      <td className="py-2 px-3">{r.PAPER_CODE}</td>
                      <td className="py-2 px-3">{r.BARCODE}</td>
                      <td className="py-2 px-3 font-bold text-slate-900">{r.BCODE}</td>
                      <td className="py-2 px-3 text-indigo-700 font-semibold">{r.OMR_NO || '—'}</td>
                      <td className="py-2 px-3">{r.OMR_SR || '—'}</td>
                      <td className="py-2 px-3 font-sans">{r.CD_TYPE || r.WORKFLOW_TYPE}</td>
                      <td className="py-2 px-3 font-sans">{r.adm_session || '—'}</td>
                      <td className="py-2 px-3 font-sans text-slate-500">{r.CRBY || '—'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-x-auto max-h-80 overflow-y-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 sticky top-0 text-slate-600">
                <tr>
                  <th className="py-2.5 px-3">Centre</th>
                  <th className="py-2.5 px-3">Paper Code</th>
                  <th className="py-2.5 px-3">Paper Name</th>
                  <th className="py-2.5 px-3">Copy</th>
                  <th className="py-2.5 px-3">Absent</th>
                  <th className="py-2.5 px-3">Rec By</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-slate-400">
                      No copy receiving records yet.
                    </td>
                  </tr>
                ) : (
                  records.map((r) => {
                    const isEditing = editingId === r.ID;
                    return (
                      <tr key={r.ID} className="hover:bg-slate-50">
                        <td className="py-2 px-3 font-medium">
                          {r.CENTER_CODE} {r.CENTER_NAME ? `/ ${r.CENTER_NAME}` : ''}
                        </td>
                        <td className="py-2 px-3 font-mono font-semibold">{r.PAPER_CODE}</td>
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
                            <span className="font-semibold text-indigo-700">{r.COPY}</span>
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
                              <button
                                type="button"
                                onClick={() => handleSaveEdit(r.ID)}
                                className="p-1 text-emerald-600 hover:bg-emerald-50 rounded cursor-pointer"
                              >
                                <Check size={14} />
                              </button>
                              <button
                                type="button"
                                onClick={() => setEditingId(null)}
                                className="p-1 text-slate-500 hover:bg-slate-100 rounded cursor-pointer"
                              >
                                <X size={14} />
                              </button>
                            </div>
                          ) : (
                            <div className="inline-flex gap-1">
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingId(r.ID);
                                  setEditVals({ CopyCount: r.COPY, AbsentCount: r.ABSENT });
                                }}
                                className="p-1 text-indigo-600 hover:bg-indigo-50 rounded cursor-pointer"
                              >
                                <Edit3 size={14} />
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDelete(r.ID)}
                                className="p-1 text-rose-600 hover:bg-rose-50 rounded cursor-pointer"
                              >
                                <Trash2 size={14} />
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Print OMR Award Sheet Modal */}
      {showPrintModal && printData && (
        <AwardSheetPrintModal
          data={printData}
          onClose={() => setShowPrintModal(false)}
        />
      )}
    </div>
  );
}
