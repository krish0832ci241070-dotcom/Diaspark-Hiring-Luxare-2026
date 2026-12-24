import React, { useEffect, useState } from 'react';
import { studentExamApi } from '../services/endpoints';
import { Card, PageHeader, Spinner } from '../components/UI';

export default function StudentProfilePage() {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    studentExamApi
      .myProfile()
      .then((res) => setProfile(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading profile..." />;

  return (
    <div>
      <PageHeader title="Candidate Profile" subtitle="Verified registration information on record with Diaspark Hiring." />
      {profile && (
        <Card>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 text-sm">
            {[
              ['Full Name', profile.full_name],
              ['Student ID', profile.student_code],
              ['Registration Number', profile.registration_number],
              ['Email', profile.email],
              ['Mobile Number', profile.mobile_number],
              ['College', profile.college_name],
              ['Branch', profile.branch],
              ['Academic Year', profile.academic_year],
              ['Graduation Year', profile.graduation_year],
              ['CGPA', profile.cgpa ?? '—'],
            ].map(([label, val]) => (
              <div key={label} className="rounded-xl border border-slate-100 bg-slate-50/70 p-3.5">
                <p className="text-xs font-medium text-slate-500">{label}</p>
                <p className="mt-1 font-semibold text-slate-900">{val}</p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
