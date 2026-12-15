import React, { useMemo, useState } from 'react';
import {
  FolderKanban,
  Plus,
  Sliders,
  ClipboardCheck,
  Barcode,
  FileCode,
  Image as ImageIcon,
  BarChart3,
  X,
  AlertCircle,
} from 'lucide-react';
import API from '@/services/api';
import { useProject } from '@/context/ProjectContext';
import ProjectConfigPanel from '@/pages/Projects/components/ProjectConfigPanel';
import CopyReceivingPanel from '@/pages/Projects/components/CopyReceivingPanel';
import CopyCodingPanel from '@/pages/Projects/components/CopyCodingPanel';
import CopyCodingWorkflowPanel from '@/pages/Projects/components/CopyCodingWorkflowPanel';
import BarcodeImportPanel from '@/pages/Projects/components/BarcodeImportPanel';
import BarcodeImagesPanel from '@/pages/Projects/components/BarcodeImagesPanel';
import ProjectReportsPanel from '@/pages/Projects/components/ProjectReportsPanel';

export default function ProjectsPage() {
  const {
    projects,
    activeProject,
    activeConfig,
    isAdmin,
    refreshProjects,
    selectProject,
  } = useProject();

  const [activeTab, setActiveTab] = useState('config');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createForm, setCreateForm] = useState({
    ProjectName: '',
    ExamName: '',
    ExamSession: '',
    Description: '',
    Status: 'ACTIVE',
    WorkflowType: 'STANDARD_COPY_CODING',
  });
  const [createError, setCreateError] = useState('');
  const [creating, setCreating] = useState(false);

  const visibleTabs = useMemo(() => {
    const tabs = [{ key: 'config', label: 'Project Setup & Config', icon: Sliders }];
    if (!activeProject || !activeConfig) return tabs;

    const hasCodedWorkflow = Boolean(
      activeConfig.EnableCopyCoding || activeConfig.EnableThreeFlap
    );

    if (hasCodedWorkflow) {
      tabs.push({
        key: 'copy-coding-workflow',
        label: 'Copy Coding & OMR',
        icon: Barcode,
      });
    } else if (activeConfig.EnableCopyReceiving) {
      tabs.push({ key: 'receiving', label: 'Copy Receiving', icon: ClipboardCheck });
    }

    if (activeConfig.EnableRollNoCopyCoding) {
      tabs.push({
        key: 'copy-coding',
        label: 'Roll-No Copy Coding & OMR',
        icon: Barcode,
      });
    }
    if (activeConfig.EnableBarcodeImport) {
      tabs.push({ key: 'barcode-import', label: 'Barcode Import', icon: FileCode });
    }
    if (activeConfig.EnableImageCorrection) {
      tabs.push({ key: 'image-correction', label: 'Image Correction', icon: ImageIcon });
    }
    tabs.push({ key: 'reports', label: 'Reports, Exceptions & Audit', icon: BarChart3 });
    return tabs;
  }, [activeProject, activeConfig]);

  const effectiveTab = visibleTabs.some((t) => t.key === activeTab) ? activeTab : 'config';

  const handleCreateProject = async (e) => {
    e.preventDefault();
    setCreateError('');
    setCreating(true);
    try {
      const res = await API.post('/projects', createForm);
      const createdId = res.data?.Project?.ID;
      setShowCreateModal(false);
      setCreateForm({
        ProjectName: '',
        ExamName: '',
        ExamSession: '',
        Description: '',
        Status: 'ACTIVE',
        WorkflowType: 'STANDARD_COPY_CODING',
      });
      await refreshProjects(createdId);
      setActiveTab('config');
    } catch (err) {
      setCreateError(err.response?.data?.Message || 'Failed to create project.');
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Project Header & Switcher */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center border border-indigo-100">
            <FolderKanban size={20} />
          </div>
          <div>
            <div className="text-xs font-bold text-indigo-600 uppercase tracking-wider">
              Examination Project Workspace
            </div>
            <h2 className="text-lg font-bold text-slate-900">
              {activeProject
                ? `${activeProject.ProjectName} — ${activeProject.ExamName} (${activeProject.ExamSession})`
                : 'No Examination Project Selected'}
            </h2>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={activeProject?.ID || ''}
            onChange={(e) => selectProject(Number(e.target.value))}
            className="px-3 py-2 text-sm rounded-lg border border-slate-300 bg-white min-w-[240px]"
          >
            {projects.length === 0 ? (
              <option value="">No Projects Available</option>
            ) : (
              projects.map((p) => (
                <option key={p.ID} value={p.ID}>
                  {p.ProjectName} ({p.ExamSession}) [{p.Status}]
                </option>
              ))
            )}
          </select>

          {isAdmin && (
            <button
              onClick={() => setShowCreateModal(true)}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg flex items-center gap-2 cursor-pointer"
            >
              <Plus size={16} /> New Project
            </button>
          )}
        </div>
      </div>

      {/* Dynamic Workflow Tabs */}
      {activeProject ? (
        <>
          <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
            {visibleTabs.map((tab) => {
              const Icon = tab.icon;
              const active = effectiveTab === tab.key;
              return (
                <button
                  key={tab.key}
                  onClick={() => setActiveTab(tab.key)}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-all cursor-pointer ${
                    active
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <Icon size={16} />
                  {tab.label}
                </button>
              );
            })}
          </div>

          {effectiveTab === 'config' && (
            <ProjectConfigPanel
              key={activeProject.ID}
              project={activeProject}
              isAdmin={isAdmin}
              onProjectUpdated={refreshProjects}
            />
          )}
          {effectiveTab === 'copy-coding-workflow' && (
            <CopyCodingWorkflowPanel project={activeProject} />
          )}
          {effectiveTab === 'receiving' && <CopyReceivingPanel projectId={activeProject.ID} />}
          {effectiveTab === 'copy-coding' && <CopyCodingPanel project={activeProject} />}
          {effectiveTab === 'barcode-import' && <BarcodeImportPanel project={activeProject} />}
          {effectiveTab === 'image-correction' && <BarcodeImagesPanel project={activeProject} />}
          {effectiveTab === 'reports' && <ProjectReportsPanel projectId={activeProject.ID} />}
        </>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 p-10 text-center space-y-3">
          <FolderKanban size={36} className="mx-auto text-slate-300" />
          <div className="text-base font-bold text-slate-800">Create your first Examination Project</div>
          <p className="text-sm text-slate-500 max-w-md mx-auto">
            Each project keeps its own workflow configuration (Standard Copy Coding, Roll Number-Based, or Three-Flap), Copy Receiving, OMR allocation, Barcodes, and Reports.
          </p>
          {isAdmin ? (
            <button
              onClick={() => setShowCreateModal(true)}
              className="px-4 py-2 bg-indigo-600 text-white text-sm font-semibold rounded-lg inline-flex items-center gap-2 cursor-pointer hover:bg-indigo-700"
            >
              <Plus size={16} /> Create Project
            </button>
          ) : (
            <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 inline-block">
              Logged in as Operator. Ask an Administrator to create a project.
            </p>
          )}
        </div>
      )}

      {/* Create Project Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-lg p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">Create New Examination Project</h3>
              <button onClick={() => setShowCreateModal(false)} className="text-slate-400 hover:text-slate-700">
                <X size={18} />
              </button>
            </div>

            {createError && (
              <div className="px-3 py-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
                <AlertCircle size={14} /> {createError}
              </div>
            )}

            <form onSubmit={handleCreateProject} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Project Name</label>
                <input
                  type="text"
                  placeholder="e.g. VKSU-BBA-2026"
                  value={createForm.ProjectName}
                  onChange={(e) => setCreateForm({ ...createForm, ProjectName: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Examination Name</label>
                  <input
                    type="text"
                    placeholder="e.g. B.B.A. Sem I"
                    value={createForm.ExamName}
                    onChange={(e) => setCreateForm({ ...createForm, ExamName: e.target.value })}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Year / Session</label>
                  <input
                    type="text"
                    placeholder="e.g. 2025-2028"
                    value={createForm.ExamSession}
                    onChange={(e) => setCreateForm({ ...createForm, ExamSession: e.target.value })}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                    required
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Initial Copy Identification Workflow</label>
                <select
                  value={createForm.WorkflowType}
                  onChange={(e) => setCreateForm({ ...createForm, WorkflowType: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                >
                  <option value="STANDARD_COPY_CODING">Workflow 1: Standard Copy Coding (6+5 = 11 Digits)</option>
                  <option value="ROLL_NUMBER_BASED">Workflow 3: Roll Number-Based (Copy Coding Disabled)</option>
                  <option value="THREE_FLAP">Workflow 4: Three-Flap Copy Coding (7+4 = 11 Digits)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Description (Optional)</label>
                <textarea
                  rows={2}
                  value={createForm.Description}
                  onChange={(e) => setCreateForm({ ...createForm, Description: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 text-sm rounded-lg border border-slate-300 text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="px-4 py-2 text-sm rounded-lg bg-indigo-600 text-white font-semibold cursor-pointer disabled:opacity-50"
                >
                  {creating ? 'Creating...' : 'Create Project'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
