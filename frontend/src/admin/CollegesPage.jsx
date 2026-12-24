import React, { useEffect, useState } from 'react';
import { Building2, Edit2, Plus, Trash2 } from 'lucide-react';
import { collegesApi } from '../services/endpoints';
import { Badge, Button, Card, Modal, PageHeader, Spinner } from '../components/UI';

const emptyForm = {
  name: '',
  code: '',
  city: '',
  state: '',
  address: '',
  tpo_name: '',
  tpo_email: '',
  tpo_phone: '',
};

export default function CollegesPage() {
  const [colleges, setColleges] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const load = () => {
    setLoading(true);
    collegesApi
      .list()
      .then((res) => setColleges(res.data || []))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditingId(null);
    setForm(emptyForm);
    setError('');
    setModalOpen(true);
  };

  const openEdit = (col) => {
    setEditingId(col.id);
    setForm({
      name: col.name || '',
      code: col.code || '',
      city: col.city || '',
      state: col.state || '',
      address: col.address || '',
      tpo_name: col.tpo_name || '',
      tpo_email: col.tpo_email || '',
      tpo_phone: col.tpo_phone || '',
    });
    setError('');
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      if (editingId) {
        await collegesApi.update(editingId, form);
      } else {
        await collegesApi.create(form);
      }
      setModalOpen(false);
      load();
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not save college.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Deactivate or remove this college?')) return;
    try {
      await collegesApi.remove(id);
      load();
    } catch (err) {
      alert(err.response?.data?.detail || 'Cannot delete college with linked records.');
    }
  };

  if (loading) return <Spinner label="Loading participating colleges..." />;

  return (
    <div>
      <PageHeader
        title="Colleges Management"
        subtitle="Manage partner colleges and Training & Placement Officer (TPO) contacts."
        actions={
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" />
            Add College
          </Button>
        }
      />

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-diaspark-50/70 text-xs font-semibold uppercase text-diaspark-900">
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">College Name</th>
                <th className="px-4 py-3">City / State</th>
                <th className="px-4 py-3">TPO Contact</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {colleges.map((c) => (
                <tr key={c.id} className="hover:bg-diaspark-50/30">
                  <td className="px-4 py-3 font-semibold text-diaspark-800">{c.code}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{c.name}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {c.city}, {c.state}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    <div>{c.tpo_name || '—'}</div>
                    <div className="text-slate-400">{c.tpo_email || ''}</div>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={c.is_active ? 'green' : 'slate'}>
                      {c.is_active ? 'Active' : 'Inactive'}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <button
                      type="button"
                      onClick={() => openEdit(c)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-diaspark-50"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(c.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-2.5 py-1 text-xs font-medium text-red-600 hover:bg-red-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
              {colleges.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-sm text-slate-500">
                    <Building2 className="mx-auto mb-2 h-6 w-6 text-slate-400" />
                    No colleges registered yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingId ? 'Edit College' : 'Add Partner College'}
      >
        {error && (
          <div className="mb-4 rounded-lg bg-red-50 p-3 text-xs font-medium text-red-700">
            {error}
          </div>
        )}
        <form onSubmit={handleSave} className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-semibold text-slate-700">College Name *</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">College Code *</label>
            <input
              required
              value={form.code}
              onChange={(e) => setForm({ ...form, code: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">City *</label>
            <input
              required
              value={form.city}
              onChange={(e) => setForm({ ...form, city: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">State *</label>
            <input
              required
              value={form.state}
              onChange={(e) => setForm({ ...form, state: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">TPO Name</label>
            <input
              value={form.tpo_name}
              onChange={(e) => setForm({ ...form, tpo_name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">TPO Email</label>
            <input
              type="email"
              value={form.tpo_email}
              onChange={(e) => setForm({ ...form, tpo_email: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">TPO Phone</label>
            <input
              value={form.tpo_phone}
              onChange={(e) => setForm({ ...form, tpo_phone: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Save College
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
