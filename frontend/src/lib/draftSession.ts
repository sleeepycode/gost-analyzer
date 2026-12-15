import type { DocumentDraft, ProjectDraftResponse } from '@/api/client';

export type SaveState = {
  draft: DocumentDraft;
  dirty: boolean;
  busy: boolean;
  conflict: boolean;
  error: string;
  backupFailed: boolean;
};

type Send = (draft: DocumentDraft) => Promise<ProjectDraftResponse>;

export function readBackup(key: string, remote: DocumentDraft) {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return;
    const draft: DocumentDraft = JSON.parse(raw);
    if (draft.project_id === remote.project_id && draft.schema_version === remote.schema_version &&
        draft.title_page && draft.settings && Array.isArray(draft.images) &&
        Array.isArray(draft.sections) && draft.sections.every(s => Array.isArray(s.blocks))) return draft;
  } catch {
    // The server copy remains usable if browser storage is unavailable.
  }
}

// One queue per open project. Only a response for the latest edit may clear its backup.
export class DraftSession {
  state: SaveState;
  private timer?: ReturnType<typeof setTimeout>;
  private queued = false;
  private backup?: string;

  constructor(private key: string, remote: DocumentDraft, private send: Send,
    private render: (state: SaveState) => void) {
    const local = readBackup(key, remote);
    this.state = {
      draft: local ?? remote, dirty: !!local, busy: false, error: '', backupFailed: false,
      conflict: !!local && local.version !== remote.version,
    };
    if (local) this.backup = JSON.stringify(local);
  }

  private publish(change: Partial<SaveState>) {
    this.state = { ...this.state, ...change };
    this.render(this.state);
  }

  private cache(draft: DocumentDraft) {
    try {
      const raw = JSON.stringify(draft);
      localStorage.setItem(this.key, raw);
      this.backup = raw;
      return true;
    } catch { return false; }
  }

  clearBackup() {
    try {
      if (localStorage.getItem(this.key) === this.backup) localStorage.removeItem(this.key);
    } catch { /* Storage may be disabled. */ }
  }

  schedule() {
    clearTimeout(this.timer);
    if (this.state.dirty && !this.state.conflict) this.timer = setTimeout(this.save, 2000);
  }

  change = (next: DocumentDraft) => {
    const draft = { ...next, version: this.state.draft.version };
    this.publish({ draft, dirty: true, error: '', backupFailed: !this.cache(draft) });
    this.schedule();
  };

  save = async () => {
    clearTimeout(this.timer);
    if (this.state.conflict || !this.state.dirty) return;
    if (this.state.busy) {
      this.queued = true;
      return;
    }
    const sent = this.state.draft;
    this.publish({ busy: true, error: '' });
    try {
      const saved = await this.send(sent);
      if (this.state.draft === sent) {
        this.clearBackup();
        this.publish({ draft: saved.draft, dirty: false, busy: false, backupFailed: false });
      } else {
        const draft = { ...this.state.draft, version: saved.version };
        this.publish({ draft, busy: false, backupFailed: !this.cache(draft) });
      }
    } catch (error) {
      clearTimeout(this.timer);
      this.queued = false;
      this.publish({ busy: false, conflict: error instanceof Error && error.name === 'DraftConflict',
        error: error instanceof Error ? error.message : 'Не удалось сохранить черновик.' });
    }
    if (this.queued) {
      this.queued = false;
      void this.save();
    }
  };

  prepareExport = async () => {
    if (this.state.busy) throw new Error('Дождитесь завершения сохранения.');
    await this.save();
    if (this.state.conflict) throw new Error('На сервере другая версия. Обновите черновик перед экспортом.');
    if (this.state.error || this.state.dirty) {
      throw new Error(this.state.error || 'Черновик изменился. Повторите экспорт.');
    }
    return this.state.draft;
  };

  stop() {
    clearTimeout(this.timer);
  }
}
