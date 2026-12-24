import React, { useEffect, useState } from 'react';
import { Download, FileSpreadsheet } from 'lucide-react';
import { adminResultsApi, collegesApi, drivesApi, examsApi } from '../services/endpoints';
import { Button, Card, PageHeader } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function ExcelReportsPage() {
  const [colleges, setColleges] = useState([]);
  const [drives, setDrives] = useState([]);
  const [exams, setExams] = useState([]);
  const [history, setHistory] = useState([]);
  const [downloading, setDownloading] = useState(false);

  const [filters, setFilters] = useState({
    college_id: '',
    drive_id: '',
    exam_id: '',
    branch: '',
    pass_fail_status: '',
    start_date: '',
    end_date: '',
  });

  const loadHistory = () => {
    adminResultsApi.exportHistory().then((res) => setHistory(res.data || [])).catch(() => {});
  };

  useEffect(() => {
    Promise.all([collegesApi.list(), drivesApi.list(), examsApi.list()])
      .then(([c, d, e]) => {
        setColleges(c.data || []);
        setDrives(d.data || []);
        setExams(e.data || []);
      })
      .catch(() => {});
    loadHistory();
  }, []);

  const handleDownload = async () => {
    setDownloading(true);
    try {
      const cleanParams = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => v !== '')
      );
      const res = await adminResultsApi.exportExcel(cleanParams);
      const blob = new Blob([res.data], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `Diaspark_Hiring_Report_${new Date().toISOString().slice(0, 10)}.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      loadHistory();
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Excel Result Management"
        subtitle="Export comprehensive 6-sheet recruitment workbooks (.xlsx) filtered by drive, college, exam, branch, date, or pass/fail status."
      />

      <Card title="Configure 6-Sheet Excel Export">
        <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-4">
          <select
            value={filters.drive_id}
            onChange={(e) => setFilters({ ...filters, drive_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Campus Drives</option>
            {drives.map((d) => (
              <option key={d.id} value={d.id}>{d.title}</option>
            ))}
          </select>

          <select
            value={filters.college_id}
            onChange={(e) => setFilters({ ...filters, college_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Colleges</option>
            {colleges.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>

          <select
            value={filters.exam_id}
            onChange={(e) => setFilters({ ...filters, exam_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Examinations</option>
            {exams.map((ex) => (
              <option key={ex.id} value={ex.id}>{ex.title}</option>
            ))}
          </select>

          <select
            value={filters.pass_fail_status}
            onChange={(e) => setFilters({ ...filters, pass_fail_status: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Pass & Fail (All)</option>
            <option value="PASS">Passed Only</option>
            <option value="FAIL">Failed Only</option>
          </select>

          <input
            type="text"
            placeholder="Branch (e.g., Computer Science)"
            value={filters.branch}
            onChange={(e) => setFilters({ ...filters, branch: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />

          <input
            type="date"
            value={filters.start_date}
            onChange={(e) => setFilters({ ...filters, start_date: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />

          <input
            type="date"
            value={filters.end_date}
            onChange={(e) => setFilters({ ...filters, end_date: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />

          <Button onClick={handleDownload} loading={downloading}>
            <Download className="h-4 w-4" />
            Download 6-Sheet Excel
          </Button>
        </div>

        <div className="mt-5 grid gap-2 sm:grid-cols-3 text-xs text-diaspark-900 bg-diaspark-50/70 p-4 rounded-xl border border-diaspark-100">
          <div>• Sheet 1: All Student Results (25 columns)</div>
          <div>• Sheet 2: Passed Students</div>
          <div>• Sheet 3: Failed Students</div>
          <div>• Sheet 4: Question-wise Answer Evaluation</div>
          <div>• Sheet 5: Security Violation Reports</div>
          <div>• Sheet 6: Interview Evaluation</div>
        </div>
      </Card>

      <Card title="Recent Excel Exports">
        {history.length === 0 ? (
          <p className="text-sm text-slate-500">No Excel reports exported yet.</p>
        ) : (
          <div className="space-y-2">
            {history.map((h) => (
              <div key={h.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2.5 text-xs">
                <div className="flex items-center gap-2">
                  <FileSpreadsheet className="h-4 w-4 text-diaspark-700" />
                  <span className="font-semibold text-slate-900">{h.file_name}</span>
                  <span className="text-slate-500">({h.row_count} rows)</span>
                </div>
                <span className="text-slate-400">{formatDateTime(h.created_at)}</span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
