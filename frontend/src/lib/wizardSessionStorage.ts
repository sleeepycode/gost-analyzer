import type { ExtractResponse, ProcessPayload } from '@/api/client';

const STORAGE_KEY = 'oform_wizard_session_v1';

export type WizardSession = {
  userId: string;
  projectId: string;
  sourceFilename: string;
  step: number;
  maxReachedStep: number;
  payload: ProcessPayload;
  extracted: ExtractResponse | null;
  selectedIds: string[];
  report: Record<string, unknown> | null;
  processingStarted: boolean;
  approval?: import('@/components/ContentReview').Approval;
};

function key(userId: string, projectId: string) {
  return STORAGE_KEY + ':' + userId + ':' + projectId;
}

export function loadWizardSession(userId: string, projectId?: string): WizardSession | null {
  try {
    const id = projectId || sessionStorage.getItem(key(userId, 'current'));
    const raw = (id && sessionStorage.getItem(key(userId, id))) || sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as WizardSession;
    if (parsed.userId !== userId || !parsed.projectId || (id && parsed.projectId !== id)) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveWizardSession(session: WizardSession) {
  try {
    sessionStorage.setItem(key(session.userId, session.projectId), JSON.stringify(session));
    sessionStorage.setItem(key(session.userId, 'current'), session.projectId);
    return true;
  } catch {
    return false;
  }
}

export function clearWizardSession(userId: string, projectId?: string) {
  const pointer = key(userId, 'current');
  if (projectId) sessionStorage.removeItem(key(userId, projectId));
  if (!projectId || sessionStorage.getItem(pointer) === projectId) sessionStorage.removeItem(pointer);
  const old = sessionStorage.getItem(STORAGE_KEY);
  if (old) {
    try {
      const session = JSON.parse(old) as WizardSession;
      if (session.userId === userId && (!projectId || projectId === session.projectId)) {
        if (!projectId && !sessionStorage.getItem(key(userId, session.projectId))) {
          sessionStorage.setItem(key(userId, session.projectId), old);
        }
        sessionStorage.removeItem(STORAGE_KEY);
      }
    } catch { /* An unreadable legacy entry cannot be restored. */ }
  }
}
