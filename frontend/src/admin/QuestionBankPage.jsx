import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Upload } from 'lucide-react';
import { questionsApi } from '../services/endpoints';
import { Badge, Button, Card, Modal, PageHeader, Spinner } from '../components/UI';

const emptyQuestion = {
  category_id: '',
  question_text: '',
  difficulty: 'MEDIUM',
  marks: 2,
  negative_marks: 0.5,
  explanation: '',
  options: [
    { option_label: 'A', option_text: '', is_correct: true },
    { option_label: 'B', option_text: '', is_correct: false },
    { option_label: 'C', option_text: '', is_correct: false },
    { option_label: 'D', option_text: '', is_correct: false },
  ],
};

export default function QuestionBankPage() {
  const [questions, setQuestions] = useState([]);
  const [categories, setCategories] = useState([]);
  const [catFilter, setCatFilter] = useState('');
  const [diffFilter, setDiffFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState(emptyQuestion);
  const [importMsg, setImportMsg] = useState('');
  const [importError, setImportError] = useState(false);

  const load = () => {
    setLoading(true);
    Promise.all([
      questionsApi.list({
        category_id: catFilter || undefined,
        difficulty: diffFilter || undefined,
      }),
      questionsApi.categories(),
    ])
      .then(([qRes, cRes]) => {
        setQuestions(qRes.data || []);
        setCategories(cRes.data || []);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [catFilter, diffFilter]);

  const handleCreate = async (e) => {
    e.preventDefault();
    await questionsApi.create({
      ...form,
      marks: Number(form.marks),
      negative_marks: Number(form.negative_marks),
    });
    setModalOpen(false);
    setForm(emptyQuestion);
    load();
  };

  const handleExcelImport = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportMsg('Importing question bank Excel...');
    setImportError(false);
    try {
      const res = await questionsApi.importExcel(file);
      setImportMsg(`Imported ${res.data.created_count} questions successfully.`);
      load();
    } catch (err) {
      setImportMsg(err.response?.data?.detail || 'Excel import failed.');
      setImportError(true);
    }
    e.target.value = '';
  };

  const setCorrectOption = (label) => {
    setForm((prev) => ({
      ...prev,
      options: prev.options.map((o) => ({ ...o, is_correct: o.option_label === label })),
    }));
  };

  return (
    <div>
      <PageHeader
        title="Aptitude & Technical Question Bank"
        subtitle="Manage centralized questions across all 11 recruitment categories. Correct keys remain HR-only."
        actions={
          <>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-diaspark-200 bg-diaspark-50 px-4 py-2 text-sm font-medium text-diaspark-800 hover:bg-diaspark-100">
              <Upload className="h-4 w-4" />
              Import Questions (.xlsx)
              <input type="file" accept=".xlsx,.xls" onChange={handleExcelImport} className="hidden" />
            </label>
            <Button onClick={() => setModalOpen(true)}>
              <Plus className="h-4 w-4" />
              Add Question
            </Button>
          </>
        }
      />

      <p className="mb-4 text-xs text-slate-600">
        Required Excel columns: category, question_text, option_a, option_b, option_c, option_d, correct_option (A-D).
        Category names must match the categories below. Optional columns: difficulty, marks, negative_marks, explanation.
      </p>

      {importMsg && (
        <div
          role={importError ? 'alert' : 'status'}
          className={`mb-4 rounded-xl border px-4 py-3 text-xs font-semibold ${
            importError
              ? 'border-red-200 bg-red-50 text-red-800'
              : 'border-diaspark-200 bg-diaspark-50 text-diaspark-900'
          }`}
        >
          {importMsg}
        </div>
      )}

      <Card>
        <div className="mb-4 flex flex-wrap gap-3">
          <select
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All 11 Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            value={diffFilter}
            onChange={(e) => setDiffFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Difficulties</option>
            <option value="EASY">Easy</option>
            <option value="MEDIUM">Medium</option>
            <option value="HARD">Hard</option>
          </select>
        </div>

        {loading ? (
          <Spinner label="Loading question bank..." />
        ) : (
          <div className="space-y-3">
            {questions.map((q) => (
              <div key={q.id} className="rounded-xl border border-slate-200 p-4 hover:border-diaspark-200">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="green">{q.category_name}</Badge>
                    <Badge tone={q.difficulty === 'HARD' ? 'red' : q.difficulty === 'MEDIUM' ? 'amber' : 'slate'}>
                      {q.difficulty}
                    </Badge>
                    <span className="text-xs text-slate-500">
                      +{q.marks} / -{q.negative_marks}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={async () => {
                      await questionsApi.remove(q.id);
                      load();
                    }}
                    className="text-red-500 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <p className="mt-2 text-sm font-medium text-slate-900">{q.question_text}</p>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {q.options.map((o) => (
                    <div
                      key={o.id}
                      className={`rounded-lg border px-3 py-1.5 text-xs ${
                        o.is_correct
                          ? 'border-diaspark-500 bg-diaspark-50 font-semibold text-diaspark-900'
                          : 'border-slate-200 bg-white text-slate-600'
                      }`}
                    >
                      {o.option_label}. {o.option_text} {o.is_correct ? '✓' : ''}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Add Question">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Category *</label>
              <select
                required
                value={form.category_id}
                onChange={(e) => setForm({ ...form, category_id: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">-- Select Category --</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Difficulty</label>
              <select
                value={form.difficulty}
                onChange={(e) => setForm({ ...form, difficulty: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="EASY">Easy</option>
                <option value="MEDIUM">Medium</option>
                <option value="HARD">Hard</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold">Question Text *</label>
            <textarea
              rows={3}
              required
              value={form.question_text}
              onChange={(e) => setForm({ ...form, question_text: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="space-y-2">
            <label className="block text-xs font-semibold">Options (select radio for correct answer)</label>
            {form.options.map((opt, idx) => (
              <div key={opt.option_label} className="flex items-center gap-2">
                <input
                  type="radio"
                  name="correctOpt"
                  checked={opt.is_correct}
                  onChange={() => setCorrectOption(opt.option_label)}
                />
                <span className="w-6 text-xs font-bold">{opt.option_label}.</span>
                <input
                  required
                  value={opt.option_text}
                  onChange={(e) => {
                    const next = [...form.options];
                    next[idx] = { ...next[idx], option_text: e.target.value };
                    setForm({ ...form, options: next });
                  }}
                  className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
            ))}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Marks</label>
              <input
                type="number"
                step="0.25"
                value={form.marks}
                onChange={(e) => setForm({ ...form, marks: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Negative Marks</label>
              <input
                type="number"
                step="0.25"
                value={form.negative_marks}
                onChange={(e) => setForm({ ...form, negative_marks: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Save Question</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
