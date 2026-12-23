import { useState, type FormEvent } from "react";
import type { ResumeData } from "./api";

const lines = (text: string) => text.split("\n").map((l) => l.trim()).filter(Boolean);
const commas = (text: string) => text.split(",").map((l) => l.trim()).filter(Boolean);

type Entry = Record<string, string | string[]>;
type Section = "education" | "experience" | "projects";

const SECTIONS: { key: Section; title: string; blank: Entry }[] = [
  { key: "education", title: "Education", blank: { institution: "", degree: "", years: "" } },
  { key: "experience", title: "Experience", blank: { title: "", organisation: "", dates: "", bullets: [] } },
  { key: "projects", title: "Projects", blank: { name: "", technologies: [], bullets: [] } },
];

// Lists are edited as text and split only when saving, so typing is not disturbed.
const toText = (entry: Entry): Record<string, string> =>
  Object.fromEntries(Object.entries(entry).map(([key, value]) =>
    [key, Array.isArray(value) ? value.join(key === "bullets" ? "\n" : ", ") : value]));
const fromText = (entry: Record<string, string>): Entry =>
  Object.fromEntries(Object.entries(entry).map(([key, value]) =>
    [key, key === "bullets" ? lines(value) : key === "technologies" ? commas(value) : value]));

export default function ResumeForm({ data, onSave }: { data: ResumeData; onSave: (d: ResumeData) => void }) {
  const [basics, setBasics] = useState({
    name: data.name, email: data.email, phone: data.phone, summary: data.summary,
    links: data.links.join("\n"), skills: data.skills.join(", "),
    certifications: data.certifications.join("\n"),
  });
  const [sections, setSections] = useState(() => ({
    education: (data.education as Entry[]).map(toText),
    experience: (data.experience as unknown as Entry[]).map(toText),
    projects: (data.projects as unknown as Entry[]).map(toText),
  }));

  const field = (key: keyof typeof basics, label: string, rows = 1) => (
    <label>
      {label}
      {rows > 1 ? (
        <textarea rows={rows} value={basics[key]} onChange={(e) => setBasics({ ...basics, [key]: e.target.value })} />
      ) : (
        <input value={basics[key]} onChange={(e) => setBasics({ ...basics, [key]: e.target.value })} />
      )}
    </label>
  );

  function submit(event: FormEvent) {
    event.preventDefault();
    onSave({
      name: basics.name, email: basics.email, phone: basics.phone, summary: basics.summary,
      links: lines(basics.links), skills: commas(basics.skills), certifications: lines(basics.certifications),
      education: sections.education.map(fromText),
      experience: sections.experience.map(fromText),
      projects: sections.projects.map(fromText),
    } as unknown as ResumeData);
  }

  return (
    <form onSubmit={submit}>
      {field("name", "Name")}
      {field("email", "Email")}
      {field("phone", "Phone")}
      {field("links", "Links (one per line)", 2)}
      {field("summary", "Summary", 3)}
      {field("skills", "Skills (separated by commas)", 3)}
      {SECTIONS.map(({ key, title, blank }) => (
        <fieldset key={key}>
          <legend>{title}</legend>
          {sections[key].map((entry, index) => (
            <div key={index} className="entry">
              {Object.keys(entry).map((name) => {
                const change = (value: string) => setSections({
                  ...sections,
                  [key]: sections[key].map((item, i) => (i === index ? { ...item, [name]: value } : item)),
                });
                return (
                  <label key={name}>
                    {name === "bullets" ? "Points (one per line)" : name[0].toUpperCase() + name.slice(1)}
                    {name === "bullets"
                      ? <textarea rows={4} value={entry[name]} onChange={(e) => change(e.target.value)} />
                      : <input value={entry[name]} onChange={(e) => change(e.target.value)} />}
                  </label>
                );
              })}
              <button type="button" className="plain" onClick={() =>
                setSections({ ...sections, [key]: sections[key].filter((_, i) => i !== index) })}>
                Remove this entry
              </button>
            </div>
          ))}
          <button type="button" onClick={() =>
            setSections({ ...sections, [key]: [...sections[key], toText(blank)] })}>
            Add {title.toLowerCase()}
          </button>
        </fieldset>
      ))}
      {field("certifications", "Certifications (one per line)", 2)}
      <button>Save reviewed details</button>
    </form>
  );
}
