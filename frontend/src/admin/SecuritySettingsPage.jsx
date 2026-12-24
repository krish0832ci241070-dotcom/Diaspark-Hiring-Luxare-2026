import React, { useEffect, useState } from 'react';
import { Shield } from 'lucide-react';
import { examsApi, securityApi } from '../services/endpoints';
import { useAuth } from '../context/AuthContext';
import { Badge, Button, Card, PageHeader, Spinner } from '../components/UI';

export default function SecuritySettingsPage() {
  const { user } = useAuth();
  const isViewOnly = user?.role === 'EXAMINER';
  const [exams, setExams] = useState([]);
  const [selectedExamId, setSelectedExamId] = useState('');
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    examsApi
      .list()
      .then((res) => {
        const list = res.data || [];
        setExams(list);
        if (list.length > 0) setSelectedExamId(list[0].id);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedExamId) return;
    securityApi.getSettings(selectedExamId).then((res) => setSettings(res.data));
  }, [selectedExamId]);

  const handleSave = async (e) => {
    e.preventDefault();
    if (!selectedExamId || !settings) return;
    setSaving(true);
    setSavedMsg('');
    try {
      await securityApi.updateSettings(selectedExamId, settings);
      setSavedMsg('Security configuration updated and audited.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading security configuration..." />;

  const toggles = [
    ['enable_proctoring', 'Enable Proctoring for this Examination'],
    ['require_fullscreen', 'Require Fullscreen Mode during Examination'],
    ['enable_tab_switch_warning', 'Display Tab-Switch & Focus-Loss Warning Banner'],
    ['auto_submit_on_violation', 'End Examination at the Violation Limit'],
    ['restrict_copy_paste', 'Restrict Copy, Cut & Paste inside Examination'],
    ['restrict_right_click', 'Disable Right-Click Context Menu'],
    ['enable_webcam_monitoring', 'Enable Optional Camera Face-Presence Checks (candidate consent required)'],
    ['require_microphone', 'Require Microphone Permission (audio is not recorded)'],
    ['enable_multiple_face_detection', 'Flag Multiple Faces for Administrator Review'],
    ['allow_mobile_exam', 'Allow Mobile Device Examinations'],
    ['single_session_only', 'Enforce Single Active Login Session per Student'],
  ];

  return (
    <div>
      <PageHeader
        title="Proctoring & Security Settings"
        subtitle={
          isViewOnly
            ? 'View-only mode (Examiner): proctoring policies for your assigned examinations.'
            : 'Configure anti-cheating, browser proctoring, mobile restrictions, and session policies before publishing.'
        }
        actions={isViewOnly ? <Badge tone="amber">View Only</Badge> : null}
      />

      <Card>
        <div className="mb-5">
          <label className="mb-1.5 block text-xs font-semibold text-slate-700">
            Select Examination
          </label>
          <select
            value={selectedExamId}
            onChange={(e) => setSelectedExamId(e.target.value)}
            className="w-full max-w-md rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {exams.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.exam_code} — {ex.title}
              </option>
            ))}
          </select>
        </div>

        {savedMsg && (
          <div className="mb-4 rounded-lg border border-diaspark-200 bg-diaspark-50 px-4 py-2.5 text-xs font-semibold text-diaspark-900">
            {savedMsg}
          </div>
        )}

        {settings && (
          <form onSubmit={handleSave} className="space-y-4">
            <div className="max-w-xs">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Maximum Recorded Violations Before Ending the Attempt
              </label>
              <input
                type="number"
                min="0"
                max="50"
                value={settings.max_tab_switch_violations}
                onChange={(e) =>
                  setSettings((current) => {
                    const limit = Number(e.target.value);
                    return {
                      ...current,
                      max_tab_switch_violations: limit,
                      warning_threshold: Math.min(current.warning_threshold, Math.max(0, limit - 1)),
                    };
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="max-w-xs">
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Final-Warning Threshold
                </label>
                <input
                  type="number"
                  min="0"
                  max={Math.max(0, settings.max_tab_switch_violations - 1)}
                  value={settings.warning_threshold}
                  onChange={(e) =>
                    setSettings({
                      ...settings,
                      warning_threshold: Number(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Action at Violation Limit
                </label>
                <select
                  value={settings.violation_action}
                  onChange={(e) => setSettings({ ...settings, violation_action: e.target.value })}
                  className="w-full max-w-xs rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="UNDER_REVIEW">End attempt and require Admin review</option>
                  <option value="DISQUALIFY">Automatically disqualify candidate</option>
                </select>
              </div>
              <div className="max-w-xs">
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Inactivity Timeout (seconds)
                </label>
                <input
                  type="number"
                  min="60"
                  max="1800"
                  value={settings.session_idle_timeout_seconds}
                  onChange={(e) =>
                    setSettings({
                      ...settings,
                      session_idle_timeout_seconds: Number(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {toggles.map(([key, label]) => (
                <label
                  key={key}
                  className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3.5 hover:bg-diaspark-50/40 cursor-pointer"
                >
                  <span className="flex items-center gap-2 text-xs font-medium text-slate-800">
                    <Shield className="h-4 w-4 text-diaspark-700 shrink-0" />
                    {label}
                  </span>
                  <input
                    type="checkbox"
                    disabled={isViewOnly}
                    checked={Boolean(settings[key])}
                    onChange={(e) => setSettings({ ...settings, [key]: e.target.checked })}
                    className="h-4 w-4 rounded text-diaspark-700 focus:ring-diaspark-600"
                  />
                </label>
              ))}
            </div>

            <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-relaxed text-amber-900">
              Camera checks process sampled frames on the backend and do not save images. Face detection is
              best effort and does not reliably detect gaze. A normal browser cannot block every external
              website, AI application, operating-system screenshot, or external camera; use a managed
              lockdown browser for stronger controls.
            </p>

            {!isViewOnly && (
              <div className="flex justify-end pt-2">
                <Button type="submit" loading={saving}>
                  Save Security Configuration
                </Button>
              </div>
            )}
          </form>
        )}
      </Card>
    </div>
  );
}
