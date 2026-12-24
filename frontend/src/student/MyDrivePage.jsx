import React, { useEffect, useState } from 'react';
import { Briefcase, Calendar, MapPin, CheckCircle2 } from 'lucide-react';
import { studentExamApi } from '../services/endpoints';
import { Badge, Card, EmptyState, PageHeader, Spinner } from '../components/UI';
import { formatDate } from '../utils/formatters';

export default function MyDrivePage() {
  const [drive, setDrive] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    studentExamApi
      .myDrive()
      .then((res) => setDrive(res.data))
      .catch(() => setDrive(null))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading campus drive details..." />;

  return (
    <div>
      <PageHeader
        title="My Recruitment Drive"
        subtitle="Details of the Diaspark Pvt. Ltd. campus or walk-in drive you are registered for."
      />

      {!drive ? (
        <EmptyState
          icon={Briefcase}
          title="No Recruitment Drive Assigned"
          description="Once Diaspark HR assigns you to a campus drive, the details and round structure will appear here."
        />
      ) : (
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-5">
            <div>
              <Badge tone={drive.is_active ? 'green' : 'slate'}>
                {drive.drive_code} • {drive.is_active ? 'Active Drive' : 'Closed'}
              </Badge>
              <h2 className="mt-2 text-xl font-bold text-slate-900">{drive.title}</h2>
              <p className="mt-1 text-sm text-slate-600">{drive.description}</p>
            </div>
            <div className="space-y-1.5 text-xs text-slate-600">
              <div className="flex items-center gap-2">
                <Calendar className="h-4 w-4 text-diaspark-700" />
                <span>Drive Date: {formatDate(drive.drive_date)}</span>
              </div>
              <div className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-diaspark-700" />
                <span>Location: {drive.location}</span>
              </div>
            </div>
          </div>

          <div className="mt-5 grid gap-6 md:grid-cols-2">
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                Eligible Branches & Years
              </h4>
              <div className="flex flex-wrap gap-2">
                {(drive.eligible_branches || []).map((b) => (
                  <Badge key={b} tone="green">{b}</Badge>
                ))}
                {(drive.eligible_years || []).map((y) => (
                  <Badge key={y} tone="slate">{y}</Badge>
                ))}
              </div>
            </div>

            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                Recruitment Rounds
              </h4>
              <ul className="space-y-2">
                {(drive.rounds_config || []).map((round, idx) => (
                  <li key={idx} className="flex items-center gap-2 text-sm text-slate-700">
                    <CheckCircle2 className="h-4 w-4 text-diaspark-600" />
                    <span>{round}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
