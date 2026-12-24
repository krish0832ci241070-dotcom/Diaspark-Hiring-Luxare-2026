import React, { useEffect, useState } from 'react';
import { Calendar, MapPin, Plus, UserPlus } from 'lucide-react';
import { collegesApi, drivesApi, studentsApi } from '../services/endpoints';
import { Badge, Button, Card, Modal, PageHeader, Spinner } from '../components/UI';
import { formatDate } from '../utils/formatters';

export default function CampusDrivesPage() {
  const [drives, setDrives] = useState([]);
  const [colleges, setColleges] = useState([]);
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [assignModalDrive, setAssignModalDrive] = useState(null);
  const [selectedStudents, setSelectedStudents] = useState([]);

  const [form, setForm] = useState({
    title: '',
    drive_code: '',
    description: '',
    drive_date: '2026-12-30',
    location: 'Diaspark Indore Campus',
    eligible_branches: 'Computer Science, Information Technology',
    eligible_years: 'Final Year',
    registration_limit: 500,
    rounds_config: 'Online Aptitude Assessment, Technical Interview, HR Round',
    college_ids: [],
  });

  const load = () => {
    setLoading(true);
    Promise.all([drivesApi.list(), collegesApi.list(), studentsApi.list()])
      .then(([dRes, cRes, sRes]) => {
        setDrives(dRes.data || []);
        setColleges(cRes.data || []);
        setStudents(sRes.data || []);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    await drivesApi.create({
      title: form.title,
      drive_code: form.drive_code,
      description: form.description,
      drive_date: form.drive_date,
      location: form.location,
      eligible_branches: form.eligible_branches.split(',').map((s) => s.trim()).filter(Boolean),
      eligible_years: form.eligible_years.split(',').map((s) => s.trim()).filter(Boolean),
      registration_limit: Number(form.registration_limit) || null,
      rounds_config: form.rounds_config.split(',').map((s) => s.trim()).filter(Boolean),
      college_ids: form.college_ids,
    });
    setModalOpen(false);
    load();
  };

  const toggleActive = async (drive) => {
    await drivesApi.update(drive.id, { is_active: !drive.is_active });
    load();
  };

  const handleAssignStudents = async () => {
    if (!assignModalDrive || selectedStudents.length === 0) return;
    await drivesApi.assignStudents(assignModalDrive.id, selectedStudents);
    setAssignModalDrive(null);
    setSelectedStudents([]);
    load();
  };

  if (loading) return <Spinner label="Loading campus drives..." />;

  return (
    <div>
      <PageHeader
        title="Campus Drives"
        subtitle="Organize walk-in and campus recruitment drives across partner colleges."
        actions={
          <Button onClick={() => setModalOpen(true)}>
            <Plus className="h-4 w-4" />
            Create Campus Drive
          </Button>
        }
      />

      <div className="grid gap-4 md:grid-cols-2">
        {drives.map((d) => (
          <Card key={d.id}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="text-xs font-bold text-diaspark-700">{d.drive_code}</span>
                <h3 className="mt-0.5 text-lg font-bold text-slate-900">{d.title}</h3>
              </div>
              <Badge tone={d.is_active ? 'green' : 'slate'}>
                {d.is_active ? 'Active' : 'Inactive'}
              </Badge>
            </div>
            <p className="mt-2 text-xs text-slate-600">{d.description}</p>

            <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-600">
              <span className="flex items-center gap-1">
                <Calendar className="h-3.5 w-3.5 text-diaspark-700" />
                {formatDate(d.drive_date)}
              </span>
              <span className="flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-diaspark-700" />
                {d.location}
              </span>
            </div>

            <div className="mt-4 flex flex-wrap gap-1.5">
              {(d.eligible_branches || []).map((b) => (
                <Badge key={b} tone="green">{b}</Badge>
              ))}
            </div>

            <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4">
              <Button variant="outline" size="sm" onClick={() => toggleActive(d)}>
                {d.is_active ? 'Deactivate' : 'Activate'}
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setAssignModalDrive(d);
                  setSelectedStudents([]);
                }}
              >
                <UserPlus className="h-3.5 w-3.5" />
                Assign Students
              </Button>
            </div>
          </Card>
        ))}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Campus Drive">
        <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold">Drive Title *</label>
            <input
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Drive Code *</label>
            <input
              required
              value={form.drive_code}
              onChange={(e) => setForm({ ...form, drive_code: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Drive Date *</label>
            <input
              type="date"
              required
              value={form.drive_date}
              onChange={(e) => setForm({ ...form, drive_date: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Location *</label>
            <input
              required
              value={form.location}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-semibold">Participating Colleges</label>
            <div className="grid grid-cols-2 gap-2 rounded-lg border border-slate-200 p-3 max-h-36 overflow-y-auto">
              {colleges.map((c) => (
                <label key={c.id} className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={form.college_ids.includes(c.id)}
                    onChange={(e) => {
                      const next = e.target.checked
                        ? [...form.college_ids, c.id]
                        : form.college_ids.filter((id) => id !== c.id);
                      setForm({ ...form, college_ids: next });
                    }}
                  />
                  {c.name}
                </label>
              ))}
            </div>
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-semibold">Eligible Branches (comma separated)</label>
            <input
              value={form.eligible_branches}
              onChange={(e) => setForm({ ...form, eligible_branches: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-semibold">Recruitment Rounds (comma separated)</label>
            <input
              value={form.rounds_config}
              onChange={(e) => setForm({ ...form, rounds_config: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Create Drive</Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(assignModalDrive)}
        onClose={() => setAssignModalDrive(null)}
        title={`Assign Students to ${assignModalDrive?.title || ''}`}
      >
        <div className="space-y-3 max-h-72 overflow-y-auto">
          {students.map((s) => (
            <label key={s.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 text-xs">
              <span>
                <strong>{s.full_name}</strong> ({s.student_code}) — {s.college_name}
              </span>
              <input
                type="checkbox"
                checked={selectedStudents.includes(s.id)}
                onChange={(e) =>
                  setSelectedStudents((prev) =>
                    e.target.checked ? [...prev, s.id] : prev.filter((id) => id !== s.id)
                  )
                }
              />
            </label>
          ))}
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="outline" onClick={() => setAssignModalDrive(null)}>
            Cancel
          </Button>
          <Button onClick={handleAssignStudents}>Assign Selected ({selectedStudents.length})</Button>
        </div>
      </Modal>
    </div>
  );
}
