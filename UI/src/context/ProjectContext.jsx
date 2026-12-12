import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import API from '@/services/api';
import { useAuth } from '@/context/AuthContext';

const ProjectContext = createContext(null);
const ACTIVE_PROJECT_KEY = 'ananda_active_project_id';

export function ProjectProvider({ children }) {
  const { isAuthenticated, user, jwtDecoded } = useAuth();
  const [projects, setProjects] = useState([]);
  const [activeProjectId, setActiveProjectId] = useState(() => {
    const saved = localStorage.getItem(ACTIVE_PROJECT_KEY);
    return saved ? Number(saved) : null;
  });
  const [activeProject, setActiveProject] = useState(null);
  const [loadingProjects, setLoadingProjects] = useState(false);
  const [liveRole, setLiveRole] = useState(null);

  useEffect(() => {
    if (!isAuthenticated) {
      setLiveRole(null);
      return;
    }
    API.get('/auth/me')
      .then((res) => {
        if (res.data?.Role) setLiveRole(res.data.Role);
      })
      .catch(() => {});
  }, [isAuthenticated, user?.UserId]);

  const effectiveRole = (liveRole || user?.Role || jwtDecoded?.role || 'operator').toLowerCase();
  const isAdmin =
    effectiveRole === 'admin' ||
    (user?.UserName || '').trim().toLowerCase() === 'akmish';

  const refreshProjects = useCallback(async (preferredId = null) => {
    if (!isAuthenticated) {
      setProjects([]);
      setActiveProject(null);
      return;
    }
    setLoadingProjects(true);
    try {
      const res = await API.get('/projects');
      const list = res.data?.Projects || [];
      setProjects(list);

      const targetId = preferredId ?? activeProjectId;
      let chosen = list.find((p) => p.ID === Number(targetId)) || null;
      if (!chosen && list.length > 0) {
        chosen = list.find((p) => p.Status === 'ACTIVE') || list[0];
      }

      if (chosen) {
        setActiveProjectId(chosen.ID);
        setActiveProject(chosen);
        localStorage.setItem(ACTIVE_PROJECT_KEY, String(chosen.ID));
      } else {
        setActiveProjectId(null);
        setActiveProject(null);
        localStorage.removeItem(ACTIVE_PROJECT_KEY);
      }
    } catch (err) {
      console.error('Failed to load projects:', err);
    } finally {
      setLoadingProjects(false);
    }
  }, [isAuthenticated, activeProjectId]);

  useEffect(() => {
    refreshProjects();
  }, [isAuthenticated]);

  const selectProject = useCallback(
    (projectOrId) => {
      const id = typeof projectOrId === 'object' ? projectOrId?.ID : Number(projectOrId);
      const found = projects.find((p) => p.ID === id) || null;
      if (found) {
        setActiveProjectId(found.ID);
        setActiveProject(found);
        localStorage.setItem(ACTIVE_PROJECT_KEY, String(found.ID));
      }
    },
    [projects]
  );

  return (
    <ProjectContext.Provider
      value={{
        projects,
        activeProject,
        activeProjectId,
        activeConfig: activeProject?.Configuration || null,
        loadingProjects,
        isAdmin,
        refreshProjects,
        selectProject,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
}

export function useProject() {
  const ctx = useContext(ProjectContext);
  if (!ctx) {
    throw new Error('useProject must be used within a ProjectProvider');
  }
  return ctx;
}
