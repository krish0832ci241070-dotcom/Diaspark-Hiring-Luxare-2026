import React, { useEffect, useState } from 'react';
import { Plus } from 'lucide-react';
import { adminSystemApi, examsApi } from '../services/endpoints';
import { Badge, Button, Card, Modal, PageHeader, Spinner } from '../components/UI';

const initialForm = {
  full_name: '',
  email: '',
  mobile: '',
  employee_code: '',
  department: 'Talent Acquisition',
  role: 'HR_ADMIN',
  designation: 'Technical Panelist',
  expertise_areas: 'Python, SQL',
  account_status: 'ACTIVE',
  assigned_exam_ids: [],
  password: '',
};

export default function EmployeesPage() {
  const [employees, setEmployees] = useState([]);
  const [exams, setExams] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState(initialForm);
  const [errorMsg, setErrorMsg] = useState('');

  const load = () => {
    setLoading(true);
    Promise.all([adminSystemApi.employees(), examsApi.list()])
      .then(([empRes, examRes]) => {
        setEmployees(empRes.data || []);
        setExams(examRes.data || []);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    try {
      await adminSystemApi.createEmployee(form);
      setModalOpen(false);
      setForm(initialForm);
      load();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Could not create admin account.');
    }
  };

  const toggleActive = async (emp) => {
    await adminSystemApi.toggleEmployee(emp.id, !emp.is_active);
    load();
  };

  if (loading) return <Spinner label="Loading Admin & Staff accounts..." />;

  return (
    <div>
      <PageHeader
        title="Admin Management"
        subtitle="Super Admin only: Create and manage Admin, Examiner, Interviewer, and Super Admin accounts."
        actions={
          <Button
            onClick={() => {
              setErrorMsg('');
              setModalOpen(true);
            }}
          >
            <Plus className="h-4 w-4" />
            Create Admin / Staff
          </Button>
        }
      />

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-diaspark-50/70 text-xs font-semibold uppercase text-diaspark-900">
                <th className="px-4 py-3">Emp Code</th>
                <th className="px-4 py-3">Name & Email</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Account Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {employees.map((emp) => (
                <tr key={emp.id}>
                  <td className="px-4 py-3 font-semibold text-diaspark-800">{emp.employee_code || '—'}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{emp.full_name}</div>
                    <div className="text-xs text-slate-500">{emp.email}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{emp.department || '—'}</td>
                  <td className="px-4 py-3">
                    <Badge tone={emp.role === 'SUPER_ADMIN' ? 'amber' : 'green'}>
                      {emp.role === 'HR_ADMIN' ? 'ADMIN' : emp.role}
                    </Badge>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={emp.is_active ? 'green' : 'red'}>
                      {emp.account_status || (emp.is_active ? 'ACTIVE' : 'INACTIVE')}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button variant="outline" size="sm" onClick={() => toggleActive(emp)}>
                      {emp.is_active ? 'Deactivate' : 'Activate'}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Admin / Staff Account">
        {errorMsg && (
          <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
            {errorMsg}
          </div>
        )}
        <form onSubmit={handleCreate} className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold">Full Name *</label>
            <input
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Email *</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Employee Code</label>
            <input
              value={form.employee_code}
              onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Role *</label>
            <select
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="HR_ADMIN">Admin (Candidates, Exams & Results)</option>
              <option value="EXAMINER">Examiner (Assigned Exams & Questions)</option>
              <option value="INTERVIEWER">Interviewer / Evaluator</option>
              <option value="SUPER_ADMIN">Super Admin (Full System Control)</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Department</label>
            <input
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Account Status *</label>
            <select
              value={form.account_status}
              onChange={(e) => setForm({ ...form, account_status: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="ACTIVE">Active</option>
              <option value="INACTIVE">Inactive</option>
            </select>
          </div>
          {form.role === 'EXAMINER' && (
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold">Assign Examinations (Examiner Scope)</label>
              <div className="max-h-32 overflow-y-auto rounded-lg border border-slate-200 p-2.5 space-y-1.5">
                {exams.map((ex) => (
                  <label key={ex.id} className="flex items-center gap-2 text-xs">
                    <input
                      type="checkbox"
                      checked={form.assigned_exam_ids.includes(ex.id)}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          assigned_exam_ids: e.target.checked
                            ? [...prev.assigned_exam_ids, ex.id]
                            : prev.assigned_exam_ids.filter((id) => id !== ex.id),
                        }))
                      }
                    />
                    {ex.exam_code} — {ex.title}
                  </label>
                ))}
              </div>
            </div>
          )}
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-semibold">Initial Password *</label>
            <input
              type="password"
              required
              minLength={6}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <p className="mt-1 text-xs text-slate-500">
              Sign in with this email and password on the Admin Login tab. The account must be Active.
            </p>
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit">Create Account</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
