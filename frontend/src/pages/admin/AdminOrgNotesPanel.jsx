import { useEffect, useState } from 'react';
import { api, formatApiError } from '@/lib/api';
import { cloudinaryThumb } from '@/lib/cloudinary';

const MAX_ORG_PHOTOS = 10;

export default function AdminOrgNotesPanel({ org, onClose }) {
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

  const orgTags = org.tags || [];

  const load = async () => {
    setLoading(true);
    setErr('');
    try {
      const [notesRes, tagsRes] = await Promise.all([
        api.get(`/admin/organisations/${org.id}/notes`),
        api.get('/admin/org-tags'),
      ]);
      setNotes(notesRes.data);
      setTags(tagsRes.data);
    } catch (e) {
      setErr(formatApiError(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [org.id]);

  const addNote = async () => {
    if (!newNote.trim()) return;
    setSavingNote(true);
    setErr('');
    try {
      await api.post(`/admin/organisations/${org.id}/notes`, { text: newNote.trim() });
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
      await api.patch(`/admin/organisations/${org.id}/notes/${noteId}`, { text: editText.trim() });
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
      await api.delete(`/admin/organisations/${org.id}/notes/${noteId}`);
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const setOrgTags = async (nextTags) => {
    setErr('');
    try {
      await api.patch(`/admin/organisations/${org.id}`, { tags: nextTags });
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const toggleTag = (tagId) => {
    const next = orgTags.includes(tagId)
      ? orgTags.filter((t) => t !== tagId)
      : [...orgTags, tagId];
    setOrgTags(next);
  };

  const createTag = async () => {
    if (!newTagName.trim()) return;
    setErr('');
    try {
      const { data: tag } = await api.post('/admin/org-tags', { name: newTagName.trim() });
      setNewTagName('');
      await api.patch(`/admin/organisations/${org.id}`, { tags: [...orgTags, tag.id] });
      await load();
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
    if (!window.confirm('Tag overal verwijderen (ook van andere organisaties)?')) return;
    setErr('');
    try {
      await api.delete(`/admin/org-tags/${tagId}`);
      await load();
    } catch (e) {
      setErr(formatApiError(e));
    }
  };

  const tagName = (id) => tags.find((t) => t.id === id)?.name || '?';

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" data-testid="admin-org-notes-panel">
      <div className="bg-background border border-border p-8 w-full max-w-2xl space-y-5 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between gap-4">
          <p className="overline mb-0">Notities & tags — {org.name}</p>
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
                  id="admin-org-note-input"
                  className="input-flat w-full"
                  rows={2}
                  placeholder="Interne notitie (zichtbaar voor admins)…"
                  value={newNote}
                  onChange={(e) => setNewNote(e.target.value)}
                  data-testid="admin-org-note-input"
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
                  <div key={n.id} className="border border-border rounded p-3" data-testid="admin-org-note">
                    {editingId === n.id ? (
                      <div className="flex gap-2 items-start">
                        <textarea className="input-flat w-full" rows={3} value={editText}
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
              <div className="flex flex-wrap gap-2" data-testid="admin-org-tags">
                {tags.length === 0 && (
                  <p className="text-sm text-muted-foreground">Nog geen tags — maak hieronder de eerste aan.</p>
                )}
                {tags.map((tag) => (
                  <label key={tag.id} className="flex items-center gap-1.5 text-sm border border-border rounded-full px-3 py-1 cursor-pointer">
                    <input type="checkbox" checked={orgTags.includes(tag.id)} onChange={() => toggleTag(tag.id)} />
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
                  id="admin-org-new-tag"
                  className="input-flat w-full"
                  placeholder="Nieuwe tag (NL)"
                  value={newTagName}
                  onChange={(e) => setNewTagName(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && createTag()}
                  data-testid="admin-org-new-tag"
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

            <section>
              <p className="label-overline mb-2">Foto's ({(org.photos || []).length}/{MAX_ORG_PHOTOS})</p>
              <div className="flex flex-wrap gap-2">
                {(org.photos || []).length === 0 && (
                  <p className="text-sm text-muted-foreground">Nog geen foto's.</p>
                )}
                {(org.photos || []).map((url, i) => (
                  <img key={i} src={cloudinaryThumb(url, 80, 80)} alt="" className="w-20 h-20 object-cover rounded" />
                ))}
              </div>
            </section>
          </>
        )}
      </div>
    </div>
  );
}
