import React, { useState, useEffect, useRef, useCallback } from 'react';
import API from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import {
  ZoomIn,
  ZoomOut,
  RotateCw,
  RefreshCw,
  CheckCircle,
  ArrowRight,
  ArrowLeft,
  AlertTriangle,
  FolderOpen,
  Sliders,
  Maximize2,
  Minimize2,
  History,
  ShieldAlert,
  Search,
  UserCheck,
  X,
  FileText,
  Sparkles,
  Lock,
  Unlock,
  Users,
} from 'lucide-react';

export default function BarcodeCorrectionPage() {
  const { user } = useAuth();
  const currentUserName = user?.UserName || user?.FullName || 'Operator';
  const API_BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:5131/api').replace(/\/+$/, '');

  // Folder Scanning
  const [folderPath, setFolderPath] = useState('Z:\\NEP_SEM_V_24_28');
  const [scanningFolder, setScanningFolder] = useState(false);
  const [folderScanResult, setFolderScanResult] = useState(null);

  // Filters & Queue State
  const [courses, setCourses] = useState([]);
  const [folders, setFolders] = useState([]);
  const [selectedCourse, setSelectedCourse] = useState('');
  const [selectedFolder, setSelectedFolder] = useState('');
  const [errorType, setErrorType] = useState('ALL'); // ALL, ER1, ER2, D

  // Stats & Queue
  const [stats, setStats] = useState(null);
  const [queue, setQueue] = useState([]);
  const [totalQueueCount, setTotalQueueCount] = useState(0);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [loading, setLoading] = useState(false);
  const [validating, setValidating] = useState(false);
  const [validationSummary, setValidationSummary] = useState(null);

  // Multi-User Batch Assignment State (e.g. 20, 50, or default 100)
  const [batchCount, setBatchCount] = useState(100);
  const [assigningBatch, setAssigningBatch] = useState(false);
  const [releasingBatch, setReleasingBatch] = useState(false);
  const [batchStatus, setBatchStatus] = useState({
    hasActiveBatch: false,
    total: 0,
    remaining: 0,
    firstId: null,
    lastId: null,
  });

  // Multi-User Locking State for Active Flap
  const [lockInfo, setLockInfo] = useState({
    isLockedByMe: false,
    lockedBy: '',
    expiresAt: null,
  });
  const lockedIdRef = useRef(null);

  // Active Item Discrepancy Detail
  const [comparison, setComparison] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [showAuditLogs, setShowAuditLogs] = useState(false);

  // Form State for Active Item (ONLY Roll Number & Barcode / 11-digit BCode)
  const [formData, setFormData] = useState({
    ROLLNO: '',
    BARCODE: '',
    PAPER_CODE: '',
    REMARKS: '',
  });
  const [saveStatus, setSaveStatus] = useState(null);
  const [errorMessage, setErrorMessage] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  // RegData Multi-Field Search State
  const [regSearch, setRegSearch] = useState({
    name: '',
    rollNo: '',
    regNo: '',
    paperCode: '',
    semester: '',
  });
  const [regSearchResults, setRegSearchResults] = useState([]);
  const [regSearching, setRegSearching] = useState(false);
  const [regSearchSearched, setRegSearchSearched] = useState(false);

  // Image Viewer Controls
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [invertContrast, setInvertContrast] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const rollInputRef = useRef(null);

  // Fetch filter dropdown options
  const loadFilters = async () => {
    try {
      const res = await API.get('/BarcodeCorrection/filters');
      setCourses(res.data?.Courses || []);
      setFolders(res.data?.Folders || []);
      if (res.data?.DefaultFolder) {
        setFolderPath(res.data.DefaultFolder);
      }
    } catch (err) {
      console.error('Failed to load filters:', err);
    }
  };

  // Load summary statistics
  const loadStats = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (selectedCourse) params.append('course', selectedCourse);
      if (selectedFolder) params.append('folder', selectedFolder);

      const res = await API.get(`/BarcodeCorrection/stats?${params.toString()}`);
      setStats(res.data);
    } catch (err) {
      console.error('Failed to load stats:', err);
    }
  }, [selectedCourse, selectedFolder]);

  // Load current operator's active batch status
  const loadBatchStatus = useCallback(async () => {
    try {
      const res = await API.get(`/BarcodeCorrection/my-batch-status?user=${encodeURIComponent(currentUserName)}`);
      setBatchStatus(res.data || { hasActiveBatch: false, total: 0, remaining: 0 });
    } catch (err) {
      // ignore
    }
  }, [currentUserName]);

  // Load queue of discrepancy records (prioritizing current user's batch, excluding other users' locked records)
  const loadQueue = useCallback(async () => {
    setLoading(true);
    setErrorMessage('');
    try {
      const params = new URLSearchParams({
        page: '1',
        pageSize: '100',
        errorType: errorType,
        user: currentUserName,
      });
      if (selectedCourse) params.append('course', selectedCourse);
      if (selectedFolder) params.append('folder', selectedFolder);

      const res = await API.get(`/BarcodeCorrection/queue?${params.toString()}`);
      setQueue(res.data?.Items || []);
      setTotalQueueCount(res.data?.TotalCount || 0);
      setCurrentIndex(0);
      loadBatchStatus();
    } catch (err) {
      console.error('Failed to load correction queue:', err);
      setErrorMessage('Failed to load error records queue from server.');
    } finally {
      setLoading(false);
    }
  }, [errorType, selectedCourse, selectedFolder, currentUserName, loadBatchStatus]);

  // Initial Load
  useEffect(() => {
    loadFilters();
    loadStats();
    loadQueue();
    loadBatchStatus();
  }, [loadStats, loadQueue, loadBatchStatus]);

  const activeRecord = queue[currentIndex] || null;

  // Release lock helper
  const releaseLockAsync = useCallback(async (id) => {
    if (!id) return;
    try {
      await API.post('/BarcodeCorrection/release-lock', {
        barcodeId: id,
        userName: currentUserName,
      });
    } catch (e) {
      // ignore
    }
  }, [currentUserName]);

  // Assign a batch of flaps (e.g. 20, 50, or default 100) exclusively to current operator
  const handleAssignBatch = async (countToAssign) => {
    const finalCount = countToAssign && countToAssign > 0 ? countToAssign : 100;
    setAssigningBatch(true);
    setErrorMessage('');
    try {
      const payload = {
        count: finalCount,
        course: selectedCourse || null,
        folder: selectedFolder || null,
        errorType: errorType,
        userName: currentUserName,
      };

      const res = await API.post('/BarcodeCorrection/assign-batch', payload);
      if (res.data?.success) {
        setSuccessMessage(res.data.message);
        setTimeout(() => setSuccessMessage(''), 3500);

        // Load the assigned records into queue
        if (res.data.records && res.data.records.length > 0) {
          setQueue(res.data.records);
          setTotalQueueCount(res.data.records.length);
          setCurrentIndex(0);
        } else {
          await loadQueue();
        }
        await loadBatchStatus();
      } else {
        setErrorMessage(res.data?.message || 'Failed to assign batch of flaps.');
      }
    } catch (err) {
      console.error('Batch assignment failed:', err);
      setErrorMessage('Failed to assign batch on server.');
    } finally {
      setAssigningBatch(false);
    }
  };

  // Release all remaining unworked flaps in this operator's batch back to the shared pool
  const handleReleaseBatch = async () => {
    setReleasingBatch(true);
    setErrorMessage('');
    try {
      const res = await API.post('/BarcodeCorrection/release-batch', { userName: currentUserName });
      if (res.data?.success) {
        setSuccessMessage(`Released ${res.data.releasedCount || 0} flaps back to the team.`);
        setTimeout(() => setSuccessMessage(''), 3000);
        setQueue([]);
        setBatchStatus({ hasActiveBatch: false, total: 0, remaining: 0, firstId: null, lastId: null });
        await loadQueue();
      }
    } catch (err) {
      console.error('Failed to release batch:', err);
      setErrorMessage('Failed to release batch.');
    } finally {
      setReleasingBatch(false);
    }
  };

  // Heartbeat keep-alive on active flap
  useEffect(() => {
    if (!activeRecord) {
      if (lockedIdRef.current) {
        lockedIdRef.current = null;
      }
      setLockInfo({ isLockedByMe: false, lockedBy: '', expiresAt: null });
      return;
    }

    const recId = activeRecord.ID;
    lockedIdRef.current = recId;
    setLockInfo({
      isLockedByMe: true,
      lockedBy: currentUserName,
      expiresAt: null,
    });

    // 60-second heartbeat to renew the lease while working on this flap
    const heartbeatInterval = setInterval(async () => {
      try {
        await API.post('/BarcodeCorrection/heartbeat-lock', {
          barcodeId: recId,
          userName: currentUserName,
        });
      } catch (err) {
        console.warn('Lock heartbeat warning:', err);
      }
    }, 60000);

    return () => {
      clearInterval(heartbeatInterval);
    };
  }, [activeRecord?.ID, currentUserName]);

  // Load Discrepancy & Prepopulate Form when activeRecord changes
  useEffect(() => {
    if (!activeRecord) {
      setComparison(null);
      setFormData({ ROLLNO: '', BARCODE: '', PAPER_CODE: '', REMARKS: '' });
      return;
    }

    const initialBarcode = activeRecord.COPY_CODE || activeRecord.BARCODE || '';
    const initialPaper = activeRecord.PAPER_CODE || (initialBarcode.length >= 6 ? initialBarcode.slice(0, 6) : '');

    setFormData({
      ROLLNO: activeRecord.ROLLNO || '',
      BARCODE: initialBarcode,
      PAPER_CODE: initialPaper,
      REMARKS: '',
    });
    setErrorMessage('');
    setSuccessMessage('');
    setZoom(1);
    setRotation(0);
    setInvertContrast(false);

    const cleanRollCandidate = (activeRecord.ROLLNO || '').replace(/[*#?\s]/g, '');
    setRegSearch({
      name: '',
      rollNo: cleanRollCandidate,
      regNo: '',
      paperCode: initialPaper,
      semester: '',
    });
    setRegSearchResults([]);
    setRegSearchSearched(false);

    const fetchComparison = async () => {
      try {
        const res = await API.get(`/BarcodeCorrection/discrepancy/${activeRecord.ID}`);
        setComparison(res.data);
      } catch (err) {
        console.error('Failed to load discrepancy details:', err);
      }
    };

    const fetchAudit = async () => {
      try {
        const res = await API.get(`/BarcodeCorrection/audit/${activeRecord.ID}`);
        setAuditLogs(res.data || []);
      } catch (err) {
        setAuditLogs([]);
      }
    };

    fetchComparison();
    fetchAudit();

    setTimeout(() => {
      rollInputRef.current?.focus();
    }, 150);
  }, [activeRecord]);

  // Execute Background Validation Algorithm
  const handleRunValidation = async () => {
    setValidating(true);
    setValidationSummary(null);
    setErrorMessage('');
    try {
      const res = await API.post(`/BarcodeCorrection/run-validation?course=${encodeURIComponent(selectedCourse)}&folder=${encodeURIComponent(selectedFolder)}`);
      setValidationSummary(res.data);
      await loadStats();
      await loadQueue();
    } catch (err) {
      console.error('Validation algorithm failed:', err);
      setErrorMessage(err.response?.data?.error || err.response?.data?.message || 'Validation algorithm execution failed.');
    } finally {
      setValidating(false);
    }
  };

  // Scan & Map Flap Images Folder
  const handleScanFolder = async () => {
    if (!folderPath) {
      setErrorMessage('Please specify the folder path containing flap images.');
      return;
    }
    setScanningFolder(true);
    setFolderScanResult(null);
    setErrorMessage('');
    try {
      const res = await API.post('/BarcodeCorrection/scan-folder', { folderPath });
      setFolderScanResult(res.data);
      await loadStats();
    } catch (err) {
      console.error('Folder scan failed:', err);
      setErrorMessage(err.response?.data?.message || 'Failed to scan folder on server.');
    } finally {
      setScanningFolder(false);
    }
  };

  // Perform RegData Multi-Field Search
  const handleRegSearch = async (e) => {
    if (e) e.preventDefault();
    const { name, rollNo, regNo, paperCode, semester } = regSearch;
    if (!name && !rollNo && !regNo && !paperCode && !semester) {
      setErrorMessage('Please enter at least one field to search Registration Data (Name, Roll No, Reg No, Paper Code, or Semester).');
      return;
    }

    setRegSearching(true);
    setErrorMessage('');
    try {
      const params = new URLSearchParams();
      if (name.trim()) params.append('name', name.trim());
      if (rollNo.trim()) params.append('rollNo', rollNo.trim());
      if (regNo.trim()) params.append('regNo', regNo.trim());
      if (paperCode.trim()) params.append('paperCode', paperCode.trim());
      if (semester.trim()) params.append('semester', semester.trim());

      const res = await API.get(`/BarcodeCorrection/lookup-regdata?${params.toString()}`);
      setRegSearchResults(res.data || []);
      setRegSearchSearched(true);
    } catch (err) {
      console.error('RegData lookup failed:', err);
      setErrorMessage('Failed to search student registration records.');
    } finally {
      setRegSearching(false);
    }
  };

  // Select a student from RegData search results and apply to correction form
  const handleApplyStudent = (student) => {
    if (!student) return;
    const appliedPaper = student.PCODE || student.PAPER_CODE || formData.PAPER_CODE;
    
    let updatedBarcode = formData.BARCODE;
    if (appliedPaper && appliedPaper.length === 6 && updatedBarcode.length === 11) {
      updatedBarcode = appliedPaper + updatedBarcode.slice(6);
    }

    setFormData((prev) => ({
      ...prev,
      ROLLNO: student.ROLLNO || prev.ROLLNO,
      PAPER_CODE: appliedPaper,
      BARCODE: updatedBarcode,
    }));

    setSuccessMessage(`Applied student: ${student.NAME || ''} (${student.ROLLNO})`);
    setTimeout(() => setSuccessMessage(''), 3000);
  };

  // Save Record Correction with Concurrency Lock Release
  const handleSaveAndNext = async () => {
    if (!activeRecord) return;

    const cleanRoll = (formData.ROLLNO || '').trim();
    const cleanBarcode = (formData.BARCODE || '').trim();

    if (!cleanRoll) {
      setErrorMessage('Roll Number is required.');
      return;
    }

    if (cleanRoll.includes('*') || cleanRoll.includes('#') || cleanRoll.includes('?')) {
      setErrorMessage('Roll Number contains uncorrected placeholder characters (*, #, ?). Please verify with flap image or RegData.');
      return;
    }

    if (cleanBarcode && cleanBarcode.length !== 11) {
      setErrorMessage(`Barcode must be exactly 11 digits (current: ${cleanBarcode.length} digits).`);
      return;
    }

    setSaveStatus('saving');
    setErrorMessage('');

    try {
      const payload = {
        ID: activeRecord.ID,
        ROLLNO: cleanRoll,
        PAPER_CODE: formData.PAPER_CODE || (cleanBarcode.length >= 6 ? cleanBarcode.slice(0, 6) : activeRecord.PAPER_CODE),
        COPY_CODE: cleanBarcode,
        BARCODE: cleanBarcode,
        CRBY: currentUserName,
        REMARKS: formData.REMARKS || null,
      };

      const res = await API.post('/BarcodeCorrection/save-correction', payload);

      if (res.data?.success) {
        setSaveStatus('saved');
        setSuccessMessage('Correction saved successfully!');
        lockedIdRef.current = null;
        setTimeout(() => setSuccessMessage(''), 2500);

        // Remove saved item from active queue
        const updatedQueue = [...queue];
        updatedQueue.splice(currentIndex, 1);
        setQueue(updatedQueue);
        setTotalQueueCount((c) => Math.max(0, c - 1));

        setBatchStatus((prev) => ({
          ...prev,
          remaining: Math.max(0, prev.remaining - 1),
        }));

        if (currentIndex >= updatedQueue.length && updatedQueue.length > 0) {
          setCurrentIndex(updatedQueue.length - 1);
        }

        loadStats();
      } else {
        setErrorMessage(res.data?.message || 'Server returned an error.');
      }
    } catch (err) {
      console.error('Save correction error:', err);
      setErrorMessage(err.response?.data?.message || err.response?.data?.error || 'Failed to save correction.');
    } finally {
      setSaveStatus(null);
    }
  };

  const handleFormKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSaveAndNext();
    }
  };

  const isRollInvalid = (activeRecord?.ROLLNO || '').includes('*') || comparison?.RegData === null;
  const isBarcodeMismatch = activeRecord?.ER2 === 'Y' || activeRecord?.ERR === 'D';

  return (
    <div className="space-y-4 text-slate-900">
      {/* Top Controls & Multi-User Batch Allocation Bar */}
      <div className="p-4 bg-white border border-slate-200 rounded-xl shadow-xs space-y-3">
        {/* Row 1: Folder, Filters, Analysis */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Flap Folder Input */}
          <div className="flex items-center gap-2 flex-1 min-w-[260px] max-w-lg">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600 shrink-0">
              <FolderOpen size={16} className="text-amber-500" />
              <span>Flap Folder:</span>
            </div>
            <input
              type="text"
              value={folderPath}
              onChange={(e) => setFolderPath(e.target.value)}
              placeholder="e.g. Z:\NEP_SEM_V_24_28"
              className="flex-1 bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-xs text-slate-800 font-mono focus:bg-white focus:border-indigo-500 focus:outline-none"
            />
            <button
              onClick={handleScanFolder}
              disabled={scanningFolder}
              className="px-3 py-1.5 bg-amber-500 hover:bg-amber-600 text-white font-medium text-xs rounded-lg shadow-xs flex items-center gap-1.5 shrink-0 transition disabled:opacity-50 cursor-pointer"
            >
              <RefreshCw size={13} className={scanningFolder ? 'animate-spin' : ''} />
              {scanningFolder ? 'Scanning...' : 'Scan & Sync'}
            </button>
          </div>

          {/* Filters & Actions */}
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedCourse}
              onChange={(e) => setSelectedCourse(e.target.value)}
              className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs text-slate-700 font-medium focus:bg-white focus:border-indigo-500 focus:outline-none"
            >
              <option value="">All Courses</option>
              {courses.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>

            <select
              value={selectedFolder}
              onChange={(e) => setSelectedFolder(e.target.value)}
              className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs text-slate-700 font-medium focus:bg-white focus:border-indigo-500 focus:outline-none"
            >
              <option value="">All Folders</option>
              {folders.map((f) => (
                <option key={f} value={f}>{f}</option>
              ))}
            </select>

            <select
              value={errorType}
              onChange={(e) => setErrorType(e.target.value)}
              className="bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs text-slate-700 font-medium focus:bg-white focus:border-indigo-500 focus:outline-none"
            >
              <option value="ALL">All Discrepancies</option>
              <option value="ER1">Reg Mismatches (ER1)</option>
              <option value="ER2">No CopyCoding (ER2)</option>
              <option value="D">Duplicates (D)</option>
            </select>

            <button
              onClick={handleRunValidation}
              disabled={validating}
              className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-xs rounded-lg shadow-xs flex items-center gap-1.5 transition disabled:opacity-50 cursor-pointer"
            >
              <Sparkles size={14} className={validating ? 'animate-spin' : ''} />
              {validating ? 'Analyzing...' : 'Run Analysis'}
            </button>
          </div>
        </div>

        {/* Row 2: Multi-User Batch Quota Allocation (Assign 20, 50, 100, etc.) */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-100">
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
              <Users size={15} className="text-indigo-600" />
              <span>Assign Flaps to Me:</span>
            </div>

            {/* Quick Batch Size Buttons */}
            <div className="flex items-center gap-1">
              {[20, 50, 100, 200].map((num) => (
                <button
                  key={num}
                  type="button"
                  onClick={() => setBatchCount(num)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold border transition cursor-pointer ${
                    batchCount === num
                      ? 'bg-indigo-600 text-white border-indigo-600 shadow-xs'
                      : 'bg-slate-50 hover:bg-slate-100 text-slate-700 border-slate-200'
                  }`}
                >
                  {num}
                </button>
              ))}
            </div>

            {/* Custom Batch Count Input */}
            <div className="flex items-center gap-1">
              <input
                type="number"
                min="1"
                max="1000"
                value={batchCount}
                onChange={(e) => setBatchCount(parseInt(e.target.value) || 0)}
                placeholder="100"
                className="w-16 bg-slate-50 border border-slate-300 rounded-lg px-2 py-1 text-xs font-mono font-bold text-center text-slate-800 focus:bg-white focus:border-indigo-500 focus:outline-none"
              />
              <span className="text-xs text-slate-500 font-medium">flaps</span>
            </div>

            {/* Assign Batch Action */}
            <button
              onClick={() => handleAssignBatch(batchCount)}
              disabled={assigningBatch}
              className="px-3.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-lg shadow-xs flex items-center gap-1.5 transition disabled:opacity-50 cursor-pointer"
            >
              <UserCheck size={13} className={assigningBatch ? 'animate-spin' : ''} />
              {assigningBatch ? 'Assigning...' : `Assign ${batchCount || 100} Flaps`}
            </button>
          </div>

          {/* Active Batch Summary Status */}
          {batchStatus.hasActiveBatch ? (
            <div className="flex items-center gap-2 text-xs">
              <span className="px-2.5 py-1 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg font-medium flex items-center gap-1.5 shadow-xs">
                <Lock size={12} className="text-emerald-600" />
                <span>
                  Active Batch: <strong>{batchStatus.remaining}</strong> unworked of <strong>{batchStatus.total}</strong>
                  {batchStatus.firstId && ` (Record #${batchStatus.firstId} - #${batchStatus.lastId})`}
                </span>
              </span>
              <button
                onClick={handleReleaseBatch}
                disabled={releasingBatch}
                className="px-2.5 py-1 bg-white hover:bg-rose-50 text-rose-600 hover:text-rose-700 border border-rose-200 rounded-lg text-xs font-medium transition cursor-pointer"
                title="Release remaining unworked flaps back to the team"
              >
                {releasingBatch ? 'Releasing...' : 'Release Remaining'}
              </button>
            </div>
          ) : (
            <span className="text-xs text-slate-500 italic">
              No batch claimed yet. Click "Assign {batchCount || 100} Flaps" to claim your sequential quota.
            </span>
          )}
        </div>

        {/* Feedback Alerts */}
        {folderScanResult && (
          <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-lg text-emerald-800 text-xs flex items-center justify-between">
            <span>{folderScanResult.message} ({folderScanResult.scannedFilesCount} images scanned, {folderScanResult.mappedCount} newly linked)</span>
            <button onClick={() => setFolderScanResult(null)} className="text-emerald-700 hover:text-emerald-900 font-bold ml-2">×</button>
          </div>
        )}

        {validationSummary && (
          <div className="p-2.5 bg-indigo-50 border border-indigo-200 rounded-lg text-indigo-800 text-xs flex items-center justify-between">
            <span>Discrepancy Analysis completed: {validationSummary.regMatched} valid matches, {validationSummary.regErrors} reg errors, {validationSummary.duplicates} duplicates detected.</span>
            <button onClick={() => setValidationSummary(null)} className="text-indigo-700 hover:text-indigo-900 font-bold ml-2">×</button>
          </div>
        )}
      </div>

      {/* KPI Stats Bar */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          <div className="bg-white border border-slate-200 p-3 rounded-xl shadow-xs">
            <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block">Total Records</span>
            <p className="text-lg font-bold text-slate-900 mt-0.5">{stats.Total?.toLocaleString() || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 p-3 rounded-xl shadow-xs">
            <span className="text-[11px] font-semibold text-emerald-600 uppercase tracking-wider block">Valid Matched</span>
            <p className="text-lg font-bold text-emerald-700 mt-0.5">{stats.Valid?.toLocaleString() || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 p-3 rounded-xl shadow-xs">
            <span className="text-[11px] font-semibold text-amber-600 uppercase tracking-wider block">Reg Mismatch (ER1)</span>
            <p className="text-lg font-bold text-amber-700 mt-0.5">{stats.RegErrors?.toLocaleString() || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 p-3 rounded-xl shadow-xs">
            <span className="text-[11px] font-semibold text-orange-600 uppercase tracking-wider block">No Master (ER2)</span>
            <p className="text-lg font-bold text-orange-700 mt-0.5">{stats.CopyCodingErrors?.toLocaleString() || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 p-3 rounded-xl shadow-xs">
            <span className="text-[11px] font-semibold text-rose-600 uppercase tracking-wider block">Duplicates (D)</span>
            <p className="text-lg font-bold text-rose-700 mt-0.5">{stats.Duplicates?.toLocaleString() || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 p-3 rounded-xl shadow-xs">
            <span className="text-[11px] font-semibold text-indigo-600 uppercase tracking-wider block">Images Mapped</span>
            <p className="text-lg font-bold text-indigo-700 mt-0.5">{stats.HasImages?.toLocaleString() || 0}</p>
          </div>
          <div className="bg-white border border-slate-200 p-3 rounded-xl shadow-xs">
            <span className="text-[11px] font-semibold text-teal-600 uppercase tracking-wider block">Verified</span>
            <p className="text-lg font-bold text-teal-700 mt-0.5">{stats.Checked?.toLocaleString() || 0}</p>
          </div>
        </div>
      )}

      {/* Main Workspace */}
      {activeRecord ? (
        <div className="grid grid-cols-12 gap-4 items-start">
          {/* Left Column: Flap Image Viewer (6 cols) */}
          <div
            className={`col-span-12 lg:col-span-6 bg-white border border-slate-200 rounded-xl shadow-xs flex flex-col overflow-hidden ${
              isFullscreen ? 'fixed inset-0 z-50 rounded-none h-screen' : 'h-[620px]'
            }`}
          >
            {/* Viewer Header */}
            <div className="flex items-center justify-between px-3.5 py-2.5 bg-slate-50 border-b border-slate-200 shrink-0">
              <div className="flex items-center gap-2 text-xs">
                <span className="text-slate-500 font-medium">Barcode:</span>
                <span className="font-mono font-bold text-indigo-700 bg-indigo-50 border border-indigo-200 px-2 py-0.5 rounded">
                  {activeRecord.BARCODE}
                </span>
                <span className="text-slate-300">|</span>
                <span className="text-slate-500 text-[11px] font-mono truncate max-w-[200px]" title={activeRecord.IMG_PATH || 'Not mapped'}>
                  {activeRecord.IMG_PATH ? activeRecord.IMG_PATH.split('\\').pop() : 'No image path'}
                </span>
              </div>

              {/* Viewer Controls */}
              <div className="flex items-center gap-1">
                <button
                  onClick={() => setZoom((z) => Math.min(z + 0.25, 4.0))}
                  className="p-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 rounded shadow-xs cursor-pointer"
                  title="Zoom In (+)"
                >
                  <ZoomIn size={14} />
                </button>
                <button
                  onClick={() => setZoom((z) => Math.max(z - 0.25, 0.4))}
                  className="p-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 rounded shadow-xs cursor-pointer"
                  title="Zoom Out (-)"
                >
                  <ZoomOut size={14} />
                </button>
                <button
                  onClick={() => setRotation((r) => (r + 90) % 360)}
                  className="p-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 rounded shadow-xs cursor-pointer"
                  title="Rotate 90°"
                >
                  <RotateCw size={14} />
                </button>
                <button
                  onClick={() => setInvertContrast((c) => !c)}
                  className={`p-1.5 rounded border transition shadow-xs cursor-pointer ${
                    invertContrast ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white hover:bg-slate-100 text-slate-700 border-slate-300'
                  }`}
                  title="Invert Contrast (Pencil/Ink Enhancement)"
                >
                  <Sliders size={14} />
                </button>
                <button
                  onClick={() => {
                    setZoom(1);
                    setRotation(0);
                    setInvertContrast(false);
                  }}
                  className="px-2 py-1 bg-white hover:bg-slate-100 text-[11px] font-medium text-slate-700 border border-slate-300 rounded shadow-xs cursor-pointer"
                >
                  Reset
                </button>
                <button
                  onClick={() => setIsFullscreen((f) => !f)}
                  className="p-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 rounded shadow-xs cursor-pointer"
                  title="Toggle Fullscreen"
                >
                  {isFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
                </button>
              </div>
            </div>

            {/* Image Canvas Container */}
            <div className="flex-1 overflow-auto flex items-center justify-center p-4 bg-slate-100 select-none">
              <img
                src={`${API_BASE_URL}/BarcodeCorrection/image/${activeRecord.ID}?folderPath=${encodeURIComponent(folderPath || '')}&t=${activeRecord.ID}`}
                alt="Flap Scan"
                style={{
                  transform: `scale(${zoom}) rotate(${rotation}deg)`,
                  filter: invertContrast ? 'invert(1) contrast(1.8)' : 'none',
                  transition: 'transform 0.15s ease-out, filter 0.15s ease-out',
                }}
                className="max-h-full max-w-full object-contain rounded-md shadow-md border border-slate-300 bg-white"
              />
            </div>
          </div>

          {/* Right Column: Correction & Multi-User Status (6 cols) */}
          <div className="col-span-12 lg:col-span-6 space-y-4">
            {/* Card 1: Queue Header, Assignee Indicator & Discrepancy Status */}
            <div className="bg-white border border-slate-200 rounded-xl shadow-xs p-4 space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-slate-600">
                    Discrepancy <strong className="text-slate-900 text-sm">#{currentIndex + 1}</strong> of{' '}
                    <strong className="text-slate-900 text-sm">{queue.length}</strong>
                  </span>
                  {batchStatus.hasActiveBatch && (
                    <span className="text-[11px] text-slate-500 font-medium">
                      ({batchStatus.remaining} remaining in your batch)
                    </span>
                  )}
                </div>

                {/* Multi-User Assignee Badge */}
                <div className="flex items-center gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 bg-indigo-50 border border-indigo-200 text-indigo-700 rounded-lg shadow-xs">
                    <Lock size={12} className="text-indigo-600" />
                    <span>Assigned to: <strong>{currentUserName}</strong></span>
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse ml-0.5" title="Active exclusive lease"></span>
                  </div>

                  <button
                    onClick={() => setShowAuditLogs((s) => !s)}
                    className="flex items-center gap-1 text-[11px] font-medium px-2.5 py-1 bg-slate-50 hover:bg-slate-100 text-slate-700 border border-slate-200 rounded-lg shadow-xs cursor-pointer"
                  >
                    <History size={12} /> History ({auditLogs.length})
                  </button>
                </div>
              </div>

              {/* Status Alert Summary */}
              <div className="space-y-1.5">
                {isRollInvalid && (
                  <div className="p-2.5 bg-amber-50 border border-amber-200 rounded-lg text-amber-800 text-xs flex items-center gap-2">
                    <AlertTriangle size={15} className="text-amber-600 shrink-0" />
                    <span>
                      Scanned Roll Number <strong className="font-mono font-bold text-amber-900">{activeRecord.ROLLNO || 'NULL'}</strong> is incorrect or not found in Registration Data.
                    </span>
                  </div>
                )}

                {isBarcodeMismatch && (
                  <div className="p-2.5 bg-rose-50 border border-rose-200 rounded-lg text-rose-800 text-xs flex items-center gap-2">
                    <ShieldAlert size={15} className="text-rose-600 shrink-0" />
                    <span>
                      {activeRecord.ERR === 'D'
                        ? 'Duplicate barcode entry detected in Barcodes table.'
                        : 'Barcode not matched in CopyCoding master list.'}
                    </span>
                  </div>
                )}

                {!isRollInvalid && !isBarcodeMismatch && (
                  <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-lg text-emerald-800 text-xs flex items-center gap-2">
                    <CheckCircle size={15} className="text-emerald-600 shrink-0" />
                    <span>Roll number and barcode are ready for verification confirmation.</span>
                  </div>
                )}
              </div>

              {/* Collapsible History Logs */}
              {showAuditLogs && (
                <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-2 mt-2">
                  <div className="flex items-center justify-between text-xs font-bold text-slate-700">
                    <span>Correction History for Record #{activeRecord.ID}</span>
                    <button onClick={() => setShowAuditLogs(false)} className="text-slate-400 hover:text-slate-600 font-bold cursor-pointer">×</button>
                  </div>
                  {auditLogs.length === 0 ? (
                    <p className="text-xs text-slate-500">No prior correction logs for this record.</p>
                  ) : (
                    <div className="max-h-28 overflow-y-auto space-y-1 text-[11px]">
                      {auditLogs.map((log) => (
                        <div key={log.ID} className="p-1.5 bg-white rounded border border-slate-200 flex justify-between">
                          <span>
                            <strong>{log.FIELD_NAME}:</strong> '{log.OLD_VALUE}' → <strong className="text-indigo-600">'{log.NEW_VALUE}'</strong>
                          </span>
                          <span className="text-slate-400 text-[10px]">
                            {log.CORRECTED_BY} @ {new Date(log.CORRECTED_AT).toLocaleString()}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Card 2: Student Registration Search (RegData Multi-Field) */}
            <div className="bg-white border border-slate-200 rounded-xl shadow-xs p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800 uppercase tracking-wide">
                  <Search size={14} className="text-indigo-600" />
                  <span>Search Registration Data (RegData)</span>
                </div>
                <span className="text-[11px] text-slate-400 font-normal">Search by 1 or more fields</span>
              </div>

              {/* 5-Field Search Bar */}
              <form onSubmit={handleRegSearch} className="space-y-2">
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-0.5">Student Name</label>
                    <input
                      type="text"
                      value={regSearch.name}
                      onChange={(e) => setRegSearch((prev) => ({ ...prev, name: e.target.value }))}
                      placeholder="e.g. Rahul"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1 text-xs text-slate-800 placeholder:text-slate-400 focus:bg-white focus:border-indigo-500 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-0.5">Roll Number</label>
                    <input
                      type="text"
                      value={regSearch.rollNo}
                      onChange={(e) => setRegSearch((prev) => ({ ...prev, rollNo: e.target.value }))}
                      placeholder="e.g. 24201102013"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-mono text-slate-800 placeholder:text-slate-400 focus:bg-white focus:border-indigo-500 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-0.5">Registration / Enroll No</label>
                    <input
                      type="text"
                      value={regSearch.regNo}
                      onChange={(e) => setRegSearch((prev) => ({ ...prev, regNo: e.target.value }))}
                      placeholder="e.g. EN123456"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-mono text-slate-800 placeholder:text-slate-400 focus:bg-white focus:border-indigo-500 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-0.5">Paper Code</label>
                    <input
                      type="text"
                      value={regSearch.paperCode}
                      onChange={(e) => setRegSearch((prev) => ({ ...prev, paperCode: e.target.value }))}
                      placeholder="e.g. 510201"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-mono text-slate-800 placeholder:text-slate-400 focus:bg-white focus:border-indigo-500 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-0.5">Semester</label>
                    <input
                      type="text"
                      value={regSearch.semester}
                      onChange={(e) => setRegSearch((prev) => ({ ...prev, semester: e.target.value }))}
                      placeholder="e.g. V or 5"
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1 text-xs text-slate-800 placeholder:text-slate-400 focus:bg-white focus:border-indigo-500 focus:outline-none"
                    />
                  </div>

                  <div className="flex items-end gap-1.5">
                    <button
                      type="submit"
                      disabled={regSearching}
                      className="flex-1 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-xs rounded-lg shadow-xs flex items-center justify-center gap-1 transition disabled:opacity-50 cursor-pointer"
                    >
                      <Search size={12} className={regSearching ? 'animate-spin' : ''} />
                      {regSearching ? 'Searching...' : 'Search'}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setRegSearch({ name: '', rollNo: '', regNo: '', paperCode: '', semester: '' });
                        setRegSearchResults([]);
                        setRegSearchSearched(false);
                      }}
                      className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-600 border border-slate-300 rounded-lg cursor-pointer"
                      title="Clear Search"
                    >
                      <X size={13} />
                    </button>
                  </div>
                </div>
              </form>

              {/* Search Results Table */}
              {regSearchResults.length > 0 && (
                <div className="border border-slate-200 rounded-lg overflow-hidden max-h-44 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 text-[11px] font-semibold sticky top-0">
                      <tr>
                        <th className="py-1.5 px-2.5">Roll No</th>
                        <th className="py-1.5 px-2.5">Student Name</th>
                        <th className="py-1.5 px-2.5">Reg / Enroll No</th>
                        <th className="py-1.5 px-2.5">Paper Code</th>
                        <th className="py-1.5 px-2.5">Sem</th>
                        <th className="py-1.5 px-2.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {regSearchResults.map((st) => (
                        <tr key={st.ID} className="hover:bg-indigo-50/50 transition">
                          <td className="py-1.5 px-2.5 font-mono font-bold text-slate-900">{st.ROLLNO}</td>
                          <td className="py-1.5 px-2.5 font-medium text-slate-800">{st.NAME || '—'}</td>
                          <td className="py-1.5 px-2.5 font-mono text-slate-600 text-[11px]">{st.ENROLL_NO || '—'}</td>
                          <td className="py-1.5 px-2.5 font-mono text-slate-700">{st.PCODE || st.PAPER_CODE || '—'}</td>
                          <td className="py-1.5 px-2.5 text-slate-600">{st.SEMESTER || '—'}</td>
                          <td className="py-1.5 px-2.5 text-right">
                            <button
                              type="button"
                              onClick={() => handleApplyStudent(st)}
                              className="px-2 py-0.5 bg-indigo-50 hover:bg-indigo-600 text-indigo-700 hover:text-white border border-indigo-200 rounded text-[11px] font-medium flex items-center gap-1 ml-auto cursor-pointer transition"
                            >
                              <UserCheck size={11} /> Use
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {regSearchSearched && regSearchResults.length === 0 && (
                <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-center text-xs text-slate-500">
                  No matching student records found in REGDATA for the entered criteria.
                </div>
              )}
            </div>

            {/* Card 3: Correction Form (ONLY Roll Number & Barcode) */}
            <div className="bg-white border border-slate-200 rounded-xl shadow-xs p-4 space-y-3" onKeyDown={handleFormKeyDown}>
              <div className="flex items-center justify-between pb-1">
                <span className="text-xs font-bold text-slate-800 uppercase tracking-wide">
                  Correct Data
                </span>
                <span className="text-[11px] text-slate-400">Press Enter to Save & Proceed</span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {/* Roll Number Input */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Roll Number <span className="text-rose-500">*</span>
                    </label>
                    {isRollInvalid && (
                      <span className="text-[10px] font-bold text-amber-600 bg-amber-50 px-1.5 py-0.2 rounded border border-amber-200">
                        Needs Correction
                      </span>
                    )}
                  </div>
                  <input
                    ref={rollInputRef}
                    type="text"
                    value={formData.ROLLNO}
                    onChange={(e) => setFormData((prev) => ({ ...prev, ROLLNO: e.target.value }))}
                    placeholder="Enter correct roll number"
                    className={`w-full bg-slate-50 border rounded-lg px-3 py-2 font-mono text-sm font-bold text-slate-900 focus:bg-white focus:outline-none transition ${
                      isRollInvalid
                        ? 'border-amber-400 focus:border-amber-500 focus:ring-1 focus:ring-amber-500'
                        : 'border-slate-300 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500'
                    }`}
                  />
                </div>

                {/* Barcode (11-digit BCode) Input */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="text-xs font-semibold text-slate-700">
                      Barcode (11-digit BCode) <span className="text-rose-500">*</span>
                    </label>
                    <span
                      className={`text-[10px] font-mono font-bold px-1.5 py-0.2 rounded border ${
                        formData.BARCODE?.length === 11
                          ? 'text-emerald-700 bg-emerald-50 border-emerald-200'
                          : 'text-amber-700 bg-amber-50 border-amber-200'
                      }`}
                    >
                      {formData.BARCODE?.length || 0} / 11
                    </span>
                  </div>
                  <input
                    type="text"
                    value={formData.BARCODE}
                    onChange={(e) => {
                      const val = e.target.value;
                      setFormData((prev) => ({
                        ...prev,
                        BARCODE: val,
                        PAPER_CODE: val.length >= 6 ? val.slice(0, 6) : prev.PAPER_CODE,
                      }));
                    }}
                    placeholder="11-digit code (PaperCode + Barcode)"
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-mono text-sm font-bold text-slate-900 tracking-wider focus:bg-white focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 focus:outline-none transition"
                  />
                </div>
              </div>

              {/* Optional Remarks */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Audit Remarks (Optional)
                </label>
                <input
                  type="text"
                  value={formData.REMARKS}
                  onChange={(e) => setFormData((prev) => ({ ...prev, REMARKS: e.target.value }))}
                  placeholder="e.g. Corrected scanned digit from flap image"
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 text-xs text-slate-800 focus:bg-white focus:border-indigo-500 focus:outline-none"
                />
              </div>

              {/* Notifications */}
              {errorMessage && (
                <div className="p-2.5 bg-rose-50 border border-rose-200 rounded-lg text-rose-800 text-xs flex items-center gap-2">
                  <ShieldAlert size={14} className="text-rose-600 shrink-0" />
                  <span>{errorMessage}</span>
                </div>
              )}

              {successMessage && (
                <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-lg text-emerald-800 text-xs flex items-center gap-2">
                  <CheckCircle size={14} className="text-emerald-600 shrink-0" />
                  <span>{successMessage}</span>
                </div>
              )}

              {/* Save & Navigation Action Buttons */}
              <div className="pt-2 border-t border-slate-100 space-y-2">
                <button
                  type="button"
                  onClick={handleSaveAndNext}
                  disabled={saveStatus === 'saving'}
                  className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-lg shadow-sm flex items-center justify-center gap-2 transition active:scale-[0.99] disabled:opacity-50 cursor-pointer"
                >
                  <CheckCircle size={15} />
                  {saveStatus === 'saving' ? 'Verifying & Saving...' : 'Save & Mark Verified (Enter)'}
                </button>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={currentIndex === 0}
                    onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
                    className="flex-1 py-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 font-medium text-xs rounded-lg shadow-xs flex items-center justify-center gap-1 disabled:opacity-30 transition cursor-pointer"
                  >
                    <ArrowLeft size={13} /> Previous
                  </button>
                  <button
                    type="button"
                    disabled={currentIndex >= queue.length - 1}
                    onClick={() => setCurrentIndex((i) => Math.min(queue.length - 1, i + 1))}
                    className="flex-1 py-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 font-medium text-xs rounded-lg shadow-xs flex items-center justify-center gap-1 disabled:opacity-30 transition cursor-pointer"
                  >
                    Skip <ArrowRight size={13} />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      ) : (
        /* Empty Queue State */
        <div className="bg-white border border-slate-200 rounded-xl shadow-xs p-12 text-center space-y-4">
          {loading ? (
            <div className="space-y-2">
              <RefreshCw size={36} className="animate-spin text-indigo-600 mx-auto" />
              <p className="text-sm font-medium text-slate-600">Loading error queue from server...</p>
            </div>
          ) : (
            <div className="space-y-3 max-w-md mx-auto">
              <div className="w-12 h-12 bg-indigo-50 text-indigo-600 rounded-full flex items-center justify-center mx-auto">
                <Users size={24} />
              </div>
              <h2 className="text-base font-bold text-slate-900">Ready to Assign Next Flaps</h2>
              <p className="text-xs text-slate-500 leading-relaxed">
                Assign a batch of flaps to yourself to begin correcting. Default is 100 flaps, or choose 20, 50, etc.
              </p>

              <div className="flex items-center justify-center gap-2 pt-2">
                <button
                  onClick={() => handleAssignBatch(20)}
                  disabled={assigningBatch}
                  className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold text-xs rounded-lg border border-slate-300 transition cursor-pointer"
                >
                  Assign 20 Flaps
                </button>
                <button
                  onClick={() => handleAssignBatch(100)}
                  disabled={assigningBatch}
                  className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs rounded-lg shadow-xs transition cursor-pointer"
                >
                  Assign 100 Flaps (Default)
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
