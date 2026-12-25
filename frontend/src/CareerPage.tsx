import { useCallback, useEffect, useState, type FormEvent } from "react";
import { createGoal, deleteGoal, getGoal, listGoals, replanGoal, setDone, type Goal } from "./api";

export default function CareerPage() {
  const [goals, setGoals] = useState<Goal[]>([]);
  const [open, setOpen] = useState<Goal | null>(null);
  const [role, setRole] = useState("");
  const [hours, setHours] = useState("8");
  const [deadline, setDeadline] = useState("");
  const [skills, setSkills] = useState("");
  const [error, setError] = useState("");

  const run = useCallback(async (action: () => Promise<Goal | void>) => {
    setError("");
    try {
      const result = await action();
      if (result) setOpen(result);
      setGoals(await listGoals());
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, []);

  useEffect(() => {
    void run(async () => {});
  }, [run]);

  const busy = open?.planning?.status === "queued" || open?.planning?.status === "running";
  const waitingId = open && busy ? open.id : null;
  useEffect(() => {
    if (!waitingId) return;
    const timer = setInterval(() => void run(() => getGoal(waitingId)), 3000);
    return () => clearInterval(timer);
  }, [waitingId, run]);

  const input = () => ({
    target_role: role, hours_per_week: Number(hours), deadline,
    extra_skills: skills.split(",").map((s) => s.trim()).filter(Boolean),
  });

  function show(goal: Goal) {
    setOpen(goal);
    setRole(goal.target_role);
    setHours(String(goal.hours_per_week));
    setDeadline(goal.deadline);
    setSkills(goal.extra_skills.join(", "));
  }

  function create(event: FormEvent) {
    event.preventDefault();
    void run(() => createGoal(input()));
  }

  return (
    <section>
      <h1>Career roadmap</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={create}>
        <label>Target role<input required maxLength={100} value={role} onChange={(e) => setRole(e.target.value)} /></label>
        <label>Hours per week<input type="number" required min={1} max={60} value={hours}
          onChange={(e) => setHours(e.target.value)} /></label>
        <label>Deadline<input type="date" required value={deadline} onChange={(e) => setDeadline(e.target.value)} /></label>
        <label>Extra skills to learn (optional, separated by commas)
          <input value={skills} onChange={(e) => setSkills(e.target.value)} /></label>
        <button>Create roadmap</button>
      </form>

      <div className="actions">
        {goals.map((g) => (
          <button key={g.id} onClick={() => show(g)}>{g.target_role} ({g.progress}%)</button>
        ))}
      </div>

      {open && (
        <>
          <h2>{open.target_role}: {open.progress}% done</h2>
          <p>{open.hours_left} hours left at {open.hours_per_week} hours a week, deadline {open.deadline}.
            Hours are rough estimates.</p>
          {open.over_deadline > 0 && (
            <p role="alert">{open.over_deadline} items do not fit before the deadline. Add hours or move the date.</p>
          )}
          {busy && <p role="status">The AI is writing practice tasks…</p>}
          {open.planning?.status === "failed" && <p>Using standard tasks. {open.planning.error}</p>}
          <div className="actions">
            <button onClick={() => void run(() => replanGoal(open.id, input()))}>Re-plan with these values</button>
            <button className="danger" onClick={() => void run(async () => {
              await deleteGoal(open.id);
              setOpen(null);
            })}>Delete goal</button>
          </div>
          <ul>
            {open.items.map((item) => (
              <li key={item.id} className={item.done ? "good" : ""}>
                <label className="check">
                  <input type="checkbox" checked={item.done}
                    onChange={(e) => void run(() => setDone(open.id, item.id, e.target.checked))} />
                  <strong>{item.skill}, about {item.hours} h
                    {!item.done && (item.week ? `, finish by week ${item.week}` : ", after the deadline")}</strong>
                </label>
                <span>{item.reason}</span>
                <ul className="tasks">{item.tasks.map((t) => <li key={t}>{t}</li>)}</ul>
                {item.url && <a href={item.url} target="_blank" rel="noreferrer">Learning page for {item.skill}</a>}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
