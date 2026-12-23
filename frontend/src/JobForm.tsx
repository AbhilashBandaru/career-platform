import { useState, type FormEvent } from "react";
import type { JobData } from "./api";

const split = (text: string, by: string) => text.split(by).map((s) => s.trim()).filter(Boolean);

export default function JobForm({ data, onSave }: { data: JobData; onSave: (d: JobData) => void }) {
  const [form, setForm] = useState({
    title: data.title, company: data.company, years: String(data.min_years),
    required: data.required_skills.join(", "), preferred: data.preferred_skills.join(", "),
    responsibilities: data.responsibilities.join("\n"),
  });
  const bind = (key: keyof typeof form) => ({
    value: form[key],
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value }),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    onSave({
      title: form.title, company: form.company, min_years: Number(form.years) || 0,
      required_skills: split(form.required, ","), preferred_skills: split(form.preferred, ","),
      responsibilities: split(form.responsibilities, "\n"),
    });
  }

  return (
    <form onSubmit={submit}>
      <label>Job title<input {...bind("title")} /></label>
      <label>Company<input {...bind("company")} /></label>
      <label>Required skills (separated by commas)<textarea rows={3} {...bind("required")} /></label>
      <label>Preferred skills (separated by commas)<textarea rows={2} {...bind("preferred")} /></label>
      <label>Minimum years of experience<input type="number" min={0} max={60} step="0.5" {...bind("years")} /></label>
      <label>Responsibilities (one per line)<textarea rows={4} {...bind("responsibilities")} /></label>
      <button>Save reviewed job</button>
    </form>
  );
}
