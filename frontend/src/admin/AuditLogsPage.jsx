import React, { useEffect, useState } from 'react';
import { adminSystemApi } from '../services/endpoints';
import { Badge, Card, PageHeader, Spinner } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function AuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    adminSystemApi
      .auditLogs()
      .then((res) => setLogs(res.data || []))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading audit logs..." />;

  return (
    <div>
      <PageHeader
        title="Application Audit Logs"
        subtitle="Immutable record of authentication events, manual mark overrides, security configuration updates, and exports."
      />

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-diaspark-50/70 font-semibold uppercase text-diaspark-900">
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Entity</th>
                <th className="px-4 py-3">IP Address</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-diaspark-50/30">
                  <td className="px-4 py-3 text-slate-500">{formatDateTime(log.created_at)}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {log.actor_email || 'System'}
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone="green">{log.action}</Badge>
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {log.entity_type} {log.entity_id ? `(${log.entity_id})` : ''}
                  </td>
                  <td className="px-4 py-3 text-slate-500">{log.ip_address || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
