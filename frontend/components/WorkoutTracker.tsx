import { API_BASE_URL, apiUrl } from "@/lib/api";
import { useState } from 'react'

type Exercise = {
  name: string
  sets?: number
  reps?: string
}

type Day = {
  day: string
  type: string
  exercises: Exercise[]
}

export default function WorkoutTracker({ profileId, day, location }: { profileId?: string | null, day: Day, location: string }) {
  const [sessionId, setSessionId] = useState<number | null>(null)
  const [logs, setLogs] = useState<any[]>([])
  const [loading, setLoading] = useState(false)

  async function startWorkout() {
    if (!profileId) return alert('No profile id')
    setLoading(true)
    try {
      const body = {
        profile_id: Number(profileId),
        workout_day: day.day,
        workout_type: day.type,
        location,
        exercises: (day.exercises || []).map((e: any) => ({ name: e.name, sets: e.sets, reps: e.reps }))
      }
      const res = await fetch(apiUrl("/workout-sessions"), {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
      })
      const data = await res.json()
      if (res.ok) {
        setSessionId(data.id)
        setLogs(data.exercises || [])
      } else {
        alert(data.error || 'Could not start session')
      }
    } catch (err) {
      console.error(err)
      alert('Failed to start workout')
    } finally { setLoading(false) }
  }

  async function toggleComplete(log: any, completed: boolean) {
    try {
      const res = await fetch(`${API_BASE_URL}/exercise-logs/${log.id}`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ completed })
      })
      const data = await res.json()
      if (res.ok) {
        setLogs(prev => prev.map(l => l.id === data.id ? data : l))
      } else {
        alert(data.error || 'Failed to update log')
      }
    } catch (err) {
      console.error(err)
      alert('Failed to update exercise')
    }
  }

  async function finishWorkout() {
    if (!sessionId) return
    try {
      const res = await fetch(`${API_BASE_URL}/workout-sessions/${sessionId}/complete`, { method: 'PUT' })
      const data = await res.json()
      if (res.ok) {
        alert('Workout completed')
        setSessionId(null)
        setLogs([])
      } else {
        alert(data.error || 'Could not complete session')
      }
    } catch (err) {
      console.error(err)
      alert('Failed to complete workout')
    }
  }

  return (
    <div className="mt-4">
      {!sessionId ? (
        <button onClick={startWorkout} className="rounded-xl bg-emerald-400/20 px-4 py-2 text-emerald-300">
          {loading ? 'Starting...' : 'Start Workout'}
        </button>
      ) : (
        <div className="space-y-2">
          <div className="text-sm text-slate-300">Session #{sessionId} — {day.day}</div>
          <div className="space-y-2">
            {logs.map((l: any) => (
              <div key={l.id} className="flex items-center justify-between gap-4 rounded-xl bg-white/5 p-3">
                <div>
                  <div className="font-semibold">{l.exercise_name}</div>
                  <div className="text-xs text-slate-300">{l.sets} sets × {l.reps}</div>
                </div>
                <div className="flex items-center gap-3">
                  <label className="flex items-center gap-2 text-sm">
                    <input type="checkbox" checked={!!l.completed} onChange={(e) => toggleComplete(l, e.target.checked)} />
                    Done
                  </label>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-3 flex gap-3">
            <button onClick={finishWorkout} className="rounded-xl bg-emerald-400/30 px-4 py-2 text-white">Finish Workout</button>
          </div>
        </div>
      )}
    </div>
  )
}

