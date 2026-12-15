import { useEffect, useState } from 'react';
import { api, formatApiError } from '@/lib/api';

const MAX_NOTE_LENGTH = 2000;

/**
 * Generiek admin-CRM-paneel: notitietijdlijn + tags.
 * kind 'org'  → notities via /admin/organisations/{id}/notes, tags via PATCH /admin/organisations/{id}
 * kind 'user' → notities via /admin/users/{id}/notes (enkel donateurs), tags via /admin/users/{id}/crm-tags
 */
export default function AdminCrmNotesPanel({ kind, subjectId, displayName, initialTags, onClose, onChanged }) {
  const [notes, setNotes] = useState([]);
  const [tags, setTags] = useState([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState('');
  const [newNote, setNewNote] = useState('');
  const [savingNote, setSavingNote] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editText, setEditText] = useState('');
  const [newTagName, setNewTagName] = useState('');
  const [managingTags, setManagingTags] = useState(false);
  const [renameId, setRenameId] = useState(null);
  const [renameText, setRenameText] = useState('');

  const notesUrl = kind === 'org'
    ? `/admin/organisations/${subjectId}/notes`
    : `/admin/users/${subjectId}/notes`;

  const loadTags = async () => {
    if (kind === 'org') {
      const { data: allTags } = await api.get('/admin/org-tags');
      setTags(allTags);
    } else {
      const [{ data: allTags }, { data: mine }] = await Promise.all([
        api.get('/admin/org-tags'),
        api.get(`/admin/users/${subjectId}/crm-tags`),
      ]);
      setTags(allTags);
      currentTagIdsRef.current = mine.tags || [];
    }
  };

  // Huidige selectie: voor een org zit die op het org-document (prop, up-to-date
  // na elke PATCH-response), voor een user in de losse crm_user_tags-koppeltabel.
  const currentTagIdsRef = { current: initialTags || [] };

  const load = async () => {
    setLoading(true);
    setErr('');
    try {
      const [notesRes] = await Promise.all([api.get(notesUrl), loadTags()]);
      setNotes(notesRes.data);
    } catch (e) {
      setErr(formatApiError(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [subjectId, kind]); // eslint-disable-line react-hooks/exhaustive-deps

  const addNote = async () => {
    if (!newNote.trim()) return;
    setSavingNote(true);
    setErr('');
    try {
      await api.post(notesUrl, { text: newNote.trim() });
      setNewNote('');
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    } finally {
      setSavingNote(false);
    }
  };

  const saveEdit = async (noteId) => {
    if (!editText.trim()) return;
    setErr('');
    try {
      await api.patch(`${notesUrl}/${noteId}`, { text: editText.trim() });
      setEditingId(null);
      setEditText('');
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const deleteNote = async (noteId) => {
    if (!window.confirm('Notitie verwijderen?')) return;
    setErr('');
    try {
      await api.delete(`${notesUrl}/${noteId}`);
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const setSubjectTags = async (nextTags) => {
    setErr('');
    try {
      if (kind === 'org') {
        const { data: updated } = await api.patch(`/admin/organisations/${subjectId}`, { tags: nextTags });
        currentTagIdsRef.current = updated.tags || [];
      } else {
        const { data } = await api.put(`/admin/users/${subjectId}/crm-tags`, { tags: nextTags });
        currentTagIdsRef.current = data.tags || [];
      }
      await load();
      if (onChanged) onChanged();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const toggleTag = (tagId) => {
    const cur = currentTagIdsRef.current;
    const next = cur.includes(tagId) ? cur.filter((t) => t !== tagId) : [...cur, tagId];
    currentTagIdsRef.current = next;
    setSubjectTags(next);
  };

  const createTag = async () => {
    if (!newTagName.trim()) return;
    setErr('');
    try {
      const { data: tag } = await api.post('/admin/org-tags', { name: newTagName.trim() });
      setNewTagName('');
      await setSubjectTags([...currentTagIdsRef.current, tag.id]);
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const renameTag = async (tagId) => {
    if (!renameText.trim()) return;
    setErr('');
    try {
      await api.patch(`/admin/org-tags/${tagId}`, { name: renameText.trim() });
      setRenameId(null);
      setRenameText('');
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const deleteTag = async (tagId) => {
    if (!window.confirm('Tag overal verwijderen (ook van andere organisaties en donateurs)?')) return;
    setErr('');
    try {
      await api.delete(`/admin/org-tags/${tagId}`);
      currentTagIdsRef.current = currentTagIdsRef.current.filter((t) => t !== tagId);
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const isTagged = (tagId) => currentTagIdsRef.current.includes(tagId);

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" data-testid="admin-crm-notes-panel">
      <div className="bg-background border border-border p-8 w-full max-w-2xl space-y-5 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between gap-4">
          <p className="overline mb-0">Notities & tags — {displayName}</p>
          <button onClick={onClose} className="btn-secondary !py-1 px-3 text-xs">Sluiten</button>
        </div>

        {err && <p className="text-sm text-destructive">{err}</p>}
        {loading && <p className="text-sm text-muted-foreground">Laden…</p>}

        {!loading && (
          <>
            <section>
              <p className="label-overline mb-2">Notities ({notes.length})</p>
              <div className="flex gap-2 items-start">
                <textarea
                  id="admin-crm-note-input"
                  className="input-flat w-full"
                  rows={2}
                  maxLength={MAX_NOTE_LENGTH}
                  placeholder="Interne notitie (zichtbaar voor admins)…"
                  value={newNote}
                  onChange={(e) => setNewNote(e.target.value)}
                  data-testid="admin-crm-note-input"
                />
                <button onClick={addNote} disabled={savingNote || !newNote.trim()} className="btn-primary !py-2">
                  {savingNote ? '…' : 'Toevoegen'}
                </button>
              </div>
              <div className="mt-3 space-y-3">
                {notes.length === 0 && (
                  <p className="text-sm text-muted-foreground">Nog geen notities.</p>
                )}
                {notes.map((n) => (
                  <div key={n.id} className="border border-border rounded p-3" data-testid="admin-crm-note">
                    {editingId === n.id ? (
                      <div className="flex gap-2 items-start">
                        <textarea className="input-flat w-full" rows={3} value={editText} maxLength={MAX_NOTE_LENGTH}
                                  onChange={(e) => setEditText(e.target.value)} autoFocus />
                        <div className="flex flex-col gap-1">
                          <button onClick={() => saveEdit(n.id)} className="btn-primary !py-1 px-2 text-xs">Opslaan</button>
                          <button onClick={() => setEditingId(null)} className="btn-secondary !py-1 px-2 text-xs">Annuleren</button>
                        </div>
                      </div>
                    ) : (
                      <>
                        <p className="text-sm whitespace-pre-wrap">{n.text}</p>
                        <div className="flex items-center justify-between mt-2">
                          <p className="text-xs text-muted-foreground">
                            {n.authorName || 'Onbekend'} · {new Date(n.createdAt).toLocaleString('nl-BE')}
                            {n.updatedAt && ' · bewerkt'}
                          </p>
                          <div className="flex gap-2">
                            <button onClick={() => { setEditingId(n.id); setEditText(n.text); }}
                                    className="text-xs underline text-muted-foreground">Bewerken</button>
                            <button onClick={() => deleteNote(n.id)}
                                    className="text-xs underline text-destructive">Verwijderen</button>
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                ))}
              </div>
            </section>

            <section>
              <div className="flex items-center justify-between mb-2">
                <p className="label-overline mb-0">Tags</p>
                <button onClick={() => setManagingTags((v) => !v)} className="text-xs underline text-muted-foreground">
                  {managingTags ? 'Klaar met beheren' : 'Tags beheren'}
                </button>
              </div>
              <div className="flex flex-wrap gap-2" data-testid="admin-crm-tags">
                {tags.length === 0 && (
                  <p className="text-sm text-muted-foreground">Nog geen tags — maak hieronder de eerste aan.</p>
                )}
                {tags.map((tag) => (
                  <label key={tag.id} className="flex items-center gap-1.5 text-sm border border-border rounded-full px-3 py-1 cursor-pointer">
                    <input type="checkbox" checked={isTagged(tag.id)} onChange={() => toggleTag(tag.id)} />
                    <span>{tag.name}</span>
                    {managingTags && (
                      <>
                        <button type="button" title="Hernoemen"
                                onClick={() => { setRenameId(tag.id); setRenameText(tag.name); }}
                                className="text-muted-foreground underline">✎</button>
                        <button type="button" title="Verwijderen" onClick={() => deleteTag(tag.id)}
                                className="text-destructive">×</button>
                      </>
                    )}
                  </label>
                ))}
              </div>
              <div className="flex gap-2 mt-2">
                <input
                  id="admin-crm-new-tag"
                  className="input-flat w-full"
                  placeholder="Nieuwe tag (NL)"
                  value={newTagName}
                  onChange={(e) => setNewTagName(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && createTag()}
                  data-testid="admin-crm-new-tag"
                />
                <button onClick={createTag} disabled={!newTagName.trim()} className="btn-secondary !py-2">+ Tag</button>
              </div>
              {managingTags && renameId && (
                <div className="flex gap-2 mt-2">
                  <input className="input-flat w-full" value={renameText}
                         onChange={(e) => setRenameText(e.target.value)} autoFocus />
                  <button onClick={() => renameTag(renameId)} className="btn-primary !py-2">Hernoemen</button>
                  <button onClick={() => setRenameId(null)} className="btn-secondary !py-2">Annuleren</button>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </div>
  );
}
