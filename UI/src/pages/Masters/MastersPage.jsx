import { useState, useEffect, useCallback, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Building2,
  Tags,
  BookOpen,
  ClipboardCheck,
  MapPin,
  FileText,
  Award,
  CalendarRange,
  Database,
  Search,
  Upload,
  Download,
  Plus,
  Edit3,
  Trash2,
  SlidersHorizontal,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  RefreshCw,
  X,
  AlertTriangle,
} from 'lucide-react';
import API from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import ImportMasterModal from '@/pages/Masters/components/ImportMasterModal';
import MasterRecordModal from '@/pages/Masters/components/MasterRecordModal';

const MASTER_ICONS = {
  allcolleges: Building2,
  category: Tags,
  college_subjects: BookOpen,
  copyreceiving: ClipboardCheck,
  exam_centre: MapPin,
  exam_form: FileText,
  exam_marks: Award,
  scheme: CalendarRange,
};

const HighlightText = ({ text, highlight }) => {
  if (text === null || text === undefined || text === '') {
    return <span className="text-slate-300 italic">—</span>;
  }
  const textStr = String(text);
  const searchStr = (highlight || '').trim();
  if (!searchStr) return textStr;

  const escaped = searchStr.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const parts = textStr.split(new RegExp(`(${escaped})`, 'gi'));
  return (
    <>
      {parts.map((part, idx) =>
        part.toLowerCase() === searchStr.toLowerCase() ? (
          <mark key={idx} className="bg-amber-200/80 text-slate-900 rounded px-0.5">
            {part}
          </mark>
        ) : (
          part
        )
      )}
    </>
  );
};

export default function MastersPage() {
  const { masterKey } = useParams();
  const navigate = useNavigate();
  const { logout } = useAuth();

  const [mastersMeta, setMastersMeta] = useState([]);
  const [metaLoading, setMetaLoading] = useState(true);
  const [selectedKey, setSelectedKey] = useState('allcolleges');

  // Table state
  const [records, setRecords] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [sortBy, setSortBy] = useState('');
  const [sortOrder, setSortOrder] = useState('desc');
  const [filters, setFilters] = useState({});
  const [filterOptions, setFilterOptions] = useState({});
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [reloadTick, setReloadTick] = useState(0);

  // Column visibility overrides per master key
  const [columnOverrides, setColumnOverrides] = useState({});
  const [showColumnMenu, setShowColumnMenu] = useState(false);

  // Modals
  const [showImportModal, setShowImportModal] = useState(false);
  const [editingRecord, setEditingRecord] = useState(null);
  const [showRecordModal, setShowRecordModal] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [exporting, setExporting] = useState(false);

  const activeKey = masterKey || selectedKey;

  const refreshMastersMeta = useCallback(async () => {
    try {
      const res = await API.get('/masters/meta');
      const list = res.data?.Masters || [];
      setMastersMeta(list);
      if (list.length > 0 && !list.some((m) => m.key === activeKey)) {
        setSelectedKey(list[0].key);
      }
    } catch (err) {
      if (err.response?.status === 401) {
        logout();
        return;
      }
      setErrorMsg('Failed to load masters metadata.');
    } finally {
      setMetaLoading(false);
    }
  }, [activeKey, logout]);

  useEffect(() => {
    let active = true;
    API.get('/masters/meta')
      .then((res) => {
        if (!active) return;
        const list = res.data?.Masters || [];
        setMastersMeta(list);
      })
      .catch((err) => {
        if (!active) return;
        if (err.response?.status === 401) {
          logout();
          return;
        }
        setErrorMsg('Failed to load masters metadata.');
      })
      .finally(() => {
        if (active) setMetaLoading(false);
      });
    return () => {
      active = false;
    };
  }, [logout]);

  const activeMaster = useMemo(() => {
    if (mastersMeta.length === 0) return null;
    return mastersMeta.find((m) => m.key === activeKey) || mastersMeta[0];
  }, [mastersMeta, activeKey]);

  const activeMasterKey = activeMaster?.key || '';
  const activeMasterPk = activeMaster?.pkField || '';

  const visibleColumns = useMemo(() => {
    if (!activeMaster) return {};
    if (columnOverrides[activeMaster.key]) {
      return columnOverrides[activeMaster.key];
    }
    const defaults = {};
    activeMaster.fields.forEach((f) => {
      defaults[f.name] = Boolean(f.summary);
    });
    return defaults;
  }, [activeMaster, columnOverrides]);

  // Debounce search
  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput);
      setPage(1);
    }, 350);
    return () => clearTimeout(t);
  }, [searchInput]);

  // Load filter dropdown options for active master
  const refreshFilterOptions = useCallback(async () => {
    if (!activeMasterKey) return;
    try {
      const res = await API.get(`/masters/${activeMasterKey}/filters`);
      setFilterOptions(res.data?.Filters || {});
    } catch {
      setFilterOptions({});
    }
  }, [activeMasterKey]);

  useEffect(() => {
    if (!activeMasterKey) return;
    let active = true;
    API.get(`/masters/${activeMasterKey}/filters`)
      .then((res) => {
        if (active) setFilterOptions(res.data?.Filters || {});
      })
      .catch(() => {
        if (active) setFilterOptions({});
      });
    return () => {
      active = false;
    };
  }, [activeMasterKey]);

  // Fetch paginated rows
  useEffect(() => {
    if (!activeMasterKey) return;
    let active = true;
    const params = new URLSearchParams({
      page: String(page),
      pageSize: String(pageSize),
      search: debouncedSearch,
      sortBy: sortBy || activeMasterPk,
      sortOrder,
    });
    Object.entries(filters).forEach(([k, v]) => {
      if (v && v !== 'ALL') params.append(k, v);
    });

    Promise.resolve().then(() => {
      if (!active) return;
      setLoading(true);
      setErrorMsg('');
    });

    API.get(`/masters/${activeMasterKey}?${params.toString()}`)
      .then((res) => {
        if (!active) return;
        setRecords(res.data?.Items || []);
        setTotalCount(res.data?.TotalCount || 0);
        setTotalPages(res.data?.TotalPages || 1);
      })
      .catch((err) => {
        if (!active) return;
        if (err.response?.status === 401) {
          logout();
          return;
        }
        setErrorMsg(err.response?.data?.Message || 'Failed to load master records.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [
    activeMasterKey,
    activeMasterPk,
    page,
    pageSize,
    debouncedSearch,
    sortBy,
    sortOrder,
    filters,
    reloadTick,
    logout,
  ]);

  const handleSelectMaster = (key) => {
    setSelectedKey(key);
    setPage(1);
    setSearchInput('');
    setDebouncedSearch('');
    setFilters({});
    setSortBy('');
    setSortOrder('desc');
    setShowColumnMenu(false);
    navigate(`/masters/${key}`);
  };

  const handleSort = (colName) => {
    const effectiveSort = sortBy || activeMasterPk;
    if (effectiveSort === colName) {
      setSortOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(colName);
      setSortOrder('asc');
    }
    setPage(1);
  };

  const handleExport = async (fmt) => {
    if (!activeMaster) return;
    setExporting(true);
    try {
      const params = new URLSearchParams({
        format: fmt,
        search: debouncedSearch,
        sortBy: sortBy || activeMaster.pkField,
        sortOrder,
      });
      Object.entries(filters).forEach(([k, v]) => {
        if (v && v !== 'ALL') params.append(k, v);
      });
      const res = await API.get(`/masters/${activeMaster.key}/export?${params.toString()}`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${activeMaster.key}.${fmt}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err.response?.data?.Message || 'Export failed.');
    } finally {
      setExporting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!activeMaster || !deleteTarget) return;
    setDeleting(true);
    try {
      const pkVal = deleteTarget[activeMaster.pkField];
      await API.delete(`/masters/${activeMaster.key}/${encodeURIComponent(pkVal)}`);
      setDeleteTarget(null);
      setReloadTick((t) => t + 1);
      refreshMastersMeta();
    } catch (err) {
      setErrorMsg(err.response?.data?.Message || 'Delete failed.');
    } finally {
      setDeleting(false);
    }
  };

  const displayedFields = useMemo(() => {
    if (!activeMaster) return [];
    return activeMaster.fields.filter((f) => visibleColumns[f.name]);
  }, [activeMaster, visibleColumns]);

  const inlineFilterFields = useMemo(() => {
    if (!activeMaster) return [];
    return activeMaster.fields
      .filter((f) => f.filterable && (filterOptions[f.name]?.length || 0) > 0)
      .slice(0, 4);
  }, [activeMaster, filterOptions]);

  const hasActiveFilters =
    Boolean(debouncedSearch) || Object.values(filters).some((v) => v && v !== 'ALL');

  if (metaLoading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-slate-500 gap-3">
        <RefreshCw size={24} className="animate-spin text-indigo-600" />
        <span className="text-sm font-medium">Loading Masters Workspace...</span>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Master Selector Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-2.5">
        {mastersMeta.map((m) => {
          const Icon = MASTER_ICONS[m.key] || Database;
          const isActive = m.key === activeMasterKey;
          return (
            <button
              key={m.key}
              type="button"
              onClick={() => handleSelectMaster(m.key)}
              className={`text-left p-3 rounded-xl border transition-all cursor-pointer flex flex-col justify-between gap-2 ${
                isActive
                  ? 'bg-indigo-600 border-indigo-600 text-white shadow-md shadow-indigo-600/20'
                  : 'bg-white border-slate-200 text-slate-800 hover:border-indigo-300 hover:bg-indigo-50/30'
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  className={`p-1.5 rounded-lg ${
                    isActive
                      ? 'bg-white/15 text-white'
                      : 'bg-slate-100 text-indigo-600'
                  }`}
                >
                  <Icon size={16} />
                </span>
                <span
                  className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                    isActive
                      ? 'bg-white/20 text-white'
                      : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {m.totalCount.toLocaleString()}
                </span>
              </div>
              <div>
                <div className="text-xs font-bold truncate">{m.title.replace(' Master', '')}</div>
                <div
                  className={`text-[10px] font-mono truncate ${
                    isActive ? 'text-indigo-100' : 'text-slate-400'
                  }`}
                >
                  {m.tableName}
                </div>
              </div>
            </button>
          );
        })}
      </div>

      {/* Active Master Workspace Card */}
      {activeMaster && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {/* Master Header & Primary Actions */}
          <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2.5">
                <h2 className="text-base font-bold text-slate-900">{activeMaster.title}</h2>
                <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200">
                  {activeMaster.tableName}
                </span>
                <span className="text-[11px] font-medium text-slate-500">
                  {totalCount.toLocaleString()} records
                </span>
              </div>
              <p className="text-xs text-slate-500 mt-0.5">{activeMaster.description}</p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setEditingRecord(null);
                  setShowRecordModal(true);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-800 text-xs font-semibold transition-colors cursor-pointer"
              >
                <Plus size={15} /> Add Record
              </button>

              <button
                type="button"
                onClick={() => setShowImportModal(true)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold shadow-sm transition-colors cursor-pointer"
              >
                <Upload size={15} /> Import Data
              </button>

              <button
                type="button"
                disabled={exporting}
                onClick={() => handleExport('xlsx')}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-emerald-200 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50"
              >
                <Download size={14} /> Excel
              </button>

              <button
                type="button"
                disabled={exporting}
                onClick={() => handleExport('csv')}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50"
              >
                <Download size={14} /> CSV
              </button>
            </div>
          </div>

          {/* Search, Filters & Column Toggle Toolbar */}
          <div className="px-5 py-3 bg-slate-50/60 border-b border-slate-200 flex flex-wrap items-center gap-3">
            {/* Search Input */}
            <div className="relative flex-1 min-w-[220px]">
              <Search
                size={15}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
              />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder={`Search ${activeMaster.title}...`}
                className="w-full pl-9 pr-8 py-2 rounded-lg border border-slate-300 bg-white text-xs text-slate-800 focus:outline-none focus:border-indigo-500"
              />
              {searchInput && (
                <button
                  type="button"
                  onClick={() => setSearchInput('')}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 cursor-pointer"
                >
                  <X size={14} />
                </button>
              )}
            </div>

            {/* Dynamic Filter Dropdowns */}
            {inlineFilterFields.map((f) => (
              <select
                key={f.name}
                value={filters[f.name] || 'ALL'}
                onChange={(e) => {
                  setFilters((prev) => ({ ...prev, [f.name]: e.target.value }));
                  setPage(1);
                }}
                className="px-2.5 py-2 rounded-lg border border-slate-300 bg-white text-xs text-slate-700 font-medium focus:outline-none focus:border-indigo-500"
              >
                <option value="ALL">All {f.label}</option>
                {(filterOptions[f.name] || []).map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            ))}

            {hasActiveFilters && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('');
                  setDebouncedSearch('');
                  setFilters({});
                  setPage(1);
                }}
                className="px-2.5 py-2 rounded-lg text-xs font-semibold text-rose-600 hover:bg-rose-50 cursor-pointer"
              >
                Reset
              </button>
            )}

            {/* Column Toggle Menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setShowColumnMenu((p) => !p)}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 cursor-pointer"
              >
                <SlidersHorizontal size={14} />
                Columns ({displayedFields.length}/{activeMaster.fields.length})
              </button>

              {showColumnMenu && (
                <div className="absolute right-0 mt-1.5 w-64 bg-white rounded-xl border border-slate-200 shadow-xl z-30 p-3">
                  <div className="flex items-center justify-between pb-2 mb-2 border-b border-slate-100">
                    <span className="text-[11px] font-bold text-slate-700 uppercase">
                      Visible Columns
                    </span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          const all = {};
                          activeMaster.fields.forEach((f) => (all[f.name] = true));
                          setColumnOverrides((prev) => ({ ...prev, [activeMaster.key]: all }));
                        }}
                        className="text-[11px] font-semibold text-indigo-600 hover:underline cursor-pointer"
                      >
                        All
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          const keyCols = {};
                          activeMaster.fields.forEach((f) => (keyCols[f.name] = Boolean(f.summary)));
                          setColumnOverrides((prev) => ({ ...prev, [activeMaster.key]: keyCols }));
                        }}
                        className="text-[11px] font-semibold text-slate-500 hover:underline cursor-pointer"
                      >
                        Key
                      </button>
                    </div>
                  </div>
                  <div className="max-h-64 overflow-y-auto space-y-1">
                    {activeMaster.fields.map((f) => (
                      <label
                        key={f.name}
                        className="flex items-center gap-2 px-1.5 py-1 rounded hover:bg-slate-50 text-xs text-slate-700 cursor-pointer"
                      >
                        <input
                          type="checkbox"
                          checked={Boolean(visibleColumns[f.name])}
                          onChange={() =>
                            setColumnOverrides((prev) => ({
                              ...prev,
                              [activeMaster.key]: {
                                ...visibleColumns,
                                [f.name]: !visibleColumns[f.name],
                              },
                            }))
                          }
                          className="rounded border-slate-300 text-indigo-600"
                        />
                        <span className="truncate flex-1">{f.label}</span>
                        <span className="text-[10px] font-mono text-slate-400">{f.name}</span>
                      </label>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Error Alert */}
          {errorMsg && (
            <div className="mx-5 mt-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
              <AlertTriangle size={15} className="shrink-0 text-rose-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Data Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200">
                  {displayedFields.map((f) => {
                    const isSorted = (sortBy || activeMasterPk) === f.name;
                    return (
                      <th
                        key={f.name}
                        onClick={() => handleSort(f.name)}
                        className="px-4 py-3 font-semibold text-slate-600 uppercase tracking-wider text-[11px] whitespace-nowrap cursor-pointer hover:bg-slate-100 select-none"
                      >
                        <div className="inline-flex items-center gap-1">
                          <span>{f.name}</span>
                          {isSorted ? (
                            sortOrder === 'asc' ? (
                              <ArrowUp size={12} className="text-indigo-600" />
                            ) : (
                              <ArrowDown size={12} className="text-indigo-600" />
                            )
                          ) : (
                            <ArrowUpDown size={12} className="text-slate-300" />
                          )}
                        </div>
                      </th>
                    );
                  })}
                  <th className="px-4 py-3 font-semibold text-slate-600 uppercase tracking-wider text-[11px] text-right whitespace-nowrap sticky right-0 bg-slate-50 border-l border-slate-200">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  <tr>
                    <td colSpan={displayedFields.length + 1} className="py-14 text-center text-slate-500">
                      <div className="inline-flex items-center gap-2">
                        <RefreshCw size={16} className="animate-spin text-indigo-600" />
                        <span>Loading {activeMaster.title} records...</span>
                      </div>
                    </td>
                  </tr>
                ) : records.length === 0 ? (
                  <tr>
                    <td colSpan={displayedFields.length + 1} className="py-14 text-center text-slate-500">
                      <div className="space-y-2">
                        <p className="font-medium text-slate-600">
                          No records found in {activeMaster.title}.
                        </p>
                        <p className="text-xs text-slate-400">
                          Click <strong>Import Data</strong> to upload Excel/CSV/TSV data or{' '}
                          <strong>Add Record</strong> to create one manually.
                        </p>
                      </div>
                    </td>
                  </tr>
                ) : (
                  records.map((row, idx) => {
                    const rowKey = row[activeMaster.pkField] ?? idx;
                    return (
                      <tr key={rowKey} className="hover:bg-slate-50/80 transition-colors">
                        {displayedFields.map((f) => (
                          <td
                            key={f.name}
                            className="px-4 py-2.5 text-slate-800 whitespace-nowrap max-w-[260px] truncate"
                            title={row[f.name] === null || row[f.name] === undefined ? '' : String(row[f.name])}
                          >
                            <HighlightText text={row[f.name]} highlight={debouncedSearch} />
                          </td>
                        ))}
                        <td className="px-4 py-2.5 text-right whitespace-nowrap sticky right-0 bg-white border-l border-slate-100">
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingRecord(row);
                                setShowRecordModal(true);
                              }}
                              title="Edit record"
                              className="p-1.5 rounded-md text-indigo-600 hover:bg-indigo-50 transition-colors cursor-pointer"
                            >
                              <Edit3 size={14} />
                            </button>
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(row)}
                              title="Delete record"
                              className="p-1.5 rounded-md text-rose-600 hover:bg-rose-50 transition-colors cursor-pointer"
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination Footer */}
          <div className="px-5 py-3 border-t border-slate-200 bg-slate-50/50 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
            <div className="flex items-center gap-2">
              <span>Rows per page:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setPage(1);
                }}
                className="px-2 py-1 rounded border border-slate-300 bg-white text-slate-700 font-medium"
              >
                {[10, 25, 50, 100].map((sz) => (
                  <option key={sz} value={sz}>
                    {sz}
                  </option>
                ))}
              </select>
              <span className="ml-2">
                Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({totalCount.toLocaleString()} total)
              </span>
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage(1)}
                className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
              >
                <ChevronsLeft size={14} />
              </button>
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
              >
                <ChevronLeft size={14} />
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
              >
                <ChevronRight size={14} />
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage(totalPages)}
                className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
              >
                <ChevronsRight size={14} />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Import Wizard Modal */}
      {showImportModal && activeMaster && (
        <ImportMasterModal
          master={activeMaster}
          onClose={() => setShowImportModal(false)}
          onImported={() => {
            setReloadTick((t) => t + 1);
            refreshMastersMeta();
            refreshFilterOptions();
          }}
        />
      )}

      {/* Add / Edit Record Modal */}
      {showRecordModal && activeMaster && (
        <MasterRecordModal
          master={activeMaster}
          record={editingRecord}
          onClose={() => {
            setShowRecordModal(false);
            setEditingRecord(null);
          }}
          onSaved={() => {
            setReloadTick((t) => t + 1);
            refreshMastersMeta();
            refreshFilterOptions();
          }}
        />
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && activeMaster && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl w-full max-w-md p-6 space-y-4">
            <div className="flex items-start gap-3">
              <div className="p-2.5 rounded-full bg-rose-100 text-rose-600 shrink-0">
                <AlertTriangle size={20} />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900">Delete Record</h3>
                <p className="text-xs text-slate-600 mt-1">
                  Are you sure you want to delete this record from{' '}
                  <strong>{activeMaster.title}</strong> ({activeMaster.pkField}:{' '}
                  <code className="font-mono">{deleteTarget[activeMaster.pkField]}</code>)?
                </p>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deleting}
                onClick={handleConfirmDelete}
                className="px-3.5 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold disabled:opacity-50 cursor-pointer"
              >
                {deleting ? 'Deleting...' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
