import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { FaHeartbeat, FaWalking, FaFire, FaBed, FaTint } from 'react-icons/fa';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, BarChart, Bar } from 'recharts';
import type { AthleteData } from './AthleteDashboard';

interface OverviewProps {
  athleteData: AthleteData;
}

const Overview = ({ athleteData }: OverviewProps) => {
  // Check if user is new
  const isNewUser = !athleteData.hasPreviousData;

  // Default stats for a new user
  const defaultStats = {
    heartRate: 0,
    steps: 0,
    calories: 0,
    sleep: 0,
    hydration: 0
  };

  // Load real-time stats from database/local storage
  const [liveStats, setLiveStats] = useState(isNewUser ? defaultStats : athleteData.stats);

  // Weekly progress data (only available if user has history)
  const weeklyProgress = !isNewUser
    ? [
        { day: 'Mon', steps: 5000, calories: 1200, hydration: 60, sleep: 6.5 },
        { day: 'Tue', steps: 7000, calories: 1300, hydration: 65, sleep: 7.0 },
        { day: 'Wed', steps: 8500, calories: 1400, hydration: 70, sleep: 6.8 },
        { day: 'Thu', steps: 9000, calories: 1500, hydration: 75, sleep: 7.2 },
        { day: 'Fri', steps: 10000, calories: 1600, hydration: 80, sleep: 7.5 },
        { day: 'Sat', steps: 11000, calories: 1750, hydration: 85, sleep: 8.0 },
        { day: 'Sun', steps: 12000, calories: 1800, hydration: 90, sleep: 8.5 }
      ]
    : null;

  // Generate AI insights only if data exists
  const generateInsights = () => {
    if (isNewUser) {
      return [
        "Welcome to your fitness journey! Start tracking your progress to unlock personalized insights.",
        "Set a daily step goal to stay active and motivated.",
        "Track your hydration to ensure you're drinking enough water throughout the day.",
        "Log your meals to monitor calorie intake and maintain a balanced diet.",
        "Prioritize sleep for better recovery and performance."
      ];
    }

    const insights = [];
    if (liveStats.hydration < 70) insights.push("Your hydration is below target. Aim for at least 3 liters of water daily.");
    if (liveStats.sleep < 7) insights.push("Increase sleep duration to 7-9 hours for optimal recovery.");
    if (liveStats.calories < 1300) insights.push("Increase calorie intake to fuel your workouts and recovery.");
    if (liveStats.steps < 5000) insights.push("Aim for at least 5,000 steps daily to stay active.");
    if (liveStats.heartRate > 100) insights.push("Your heart rate is elevated. Consider taking a break or practicing deep breathing.");
    return insights.length ? insights : ["Keep up the great work! You're on track."];
  };

  // Simulate real-time updates (only for returning users)
  useEffect(() => {
    if (!isNewUser) {
      const interval = setInterval(() => {
        setLiveStats((prevStats: { steps: number; calories: number; }) => ({
          ...prevStats,
          heartRate: 75 + Math.floor(Math.random() * 10),
          steps: prevStats.steps + Math.floor(Math.random() * 200),
          calories: prevStats.calories + Math.floor(Math.random() * 50)
        }));
      }, 5000);
      return () => clearInterval(interval);
    }
  }, [isNewUser]);

  const aiInsights = generateInsights();

  return (
    <div className="space-y-8">
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl md:text-3xl font-bold tracking-tight text-white mb-1.5">
            Welcome back, {athleteData.name}
          </h1>
          <p className="text-sm text-gray-400">
            {isNewUser ? "Start tracking your fitness journey to unlock performance intelligence." : "Here is your daily biometric telemetry and recovery overview."}
          </p>
        </div>
        <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/[0.04] border border-white/[0.08] text-xs text-gray-300">
          <span className="font-medium text-primary">{athleteData.sport}</span>
          <span className="text-gray-600">•</span>
          <span>{athleteData.position}</span>
        </div>
      </motion.div>

      {/* Live Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          { label: "Heart Rate", value: `${liveStats.heartRate} BPM`, icon: <FaHeartbeat className="text-rose-400" />, bg: "bg-rose-500/10 border-rose-500/20" },
          { label: "Steps", value: liveStats.steps.toLocaleString(), icon: <FaWalking className="text-sky-400" />, bg: "bg-sky-500/10 border-sky-500/20" },
          { label: "Calories", value: `${liveStats.calories} kcal`, icon: <FaFire className="text-amber-400" />, bg: "bg-amber-500/10 border-amber-500/20" },
          { label: "Sleep", value: `${liveStats.sleep} hrs`, icon: <FaBed className="text-violet-400" />, bg: "bg-violet-500/10 border-violet-500/20" },
          { label: "Hydration", value: `${liveStats.hydration}%`, icon: <FaTint className="text-cyan-400" />, bg: "bg-cyan-500/10 border-cyan-500/20" }
        ].map((stat, index) => (
          <motion.div
            key={index}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.06 * index }}
            className="pro-card-interactive p-5"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-medium uppercase tracking-wider text-gray-400">{stat.label}</span>
              <div className={`w-8 h-8 rounded-lg border flex items-center justify-center ${stat.bg}`}>
                {stat.icon}
              </div>
            </div>
            <p className="text-2xl font-bold text-white tabular-nums">{stat.value}</p>
          </motion.div>
        ))}
      </div>

      {/* AI Insights */}
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.25 }} className="pro-card p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-white">AI Performance Insights</h2>
          <span className="text-xs px-2.5 py-1 rounded-full bg-primary/15 text-indigo-300 border border-primary/25 font-medium">
            Daily Analysis
          </span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {aiInsights.map((insight, index) => (
            <motion.div
              key={index}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.3 + index * 0.05 }}
              className="flex items-start gap-3 p-3.5 rounded-xl bg-[#0b101b]/90 border border-white/[0.06] text-sm text-gray-300"
            >
              <div className="w-2 h-2 rounded-full bg-primary mt-1.5 shrink-0 shadow-[0_0_8px_#646cff]" />
              <p className="leading-relaxed">{insight}</p>
            </motion.div>
          ))}
        </div>
      </motion.div>

      {/* Weekly Progress Chart (Only for returning users) */}
      {!isNewUser && weeklyProgress && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.35 }} className="pro-card p-6">
            <h2 className="text-lg font-semibold text-white mb-4">Weekly Steps & Calories</h2>
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={weeklyProgress}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="day" stroke="#9ca3af" fontSize={12} tickLine={false} />
                <YAxis stroke="#9ca3af" fontSize={12} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: 'rgba(255,255,255,0.12)',
                    borderRadius: '0.75rem',
                    color: '#f3f4f6',
                    fontSize: '0.875rem'
                  }}
                />
                <Line type="monotone" dataKey="steps" stroke="#646cff" strokeWidth={2.5} dot={{ r: 3 }} activeDot={{ r: 5 }} />
                <Line type="monotone" dataKey="calories" stroke="#f59e0b" strokeWidth={2.5} dot={{ r: 3 }} activeDot={{ r: 5 }} />
              </LineChart>
            </ResponsiveContainer>
          </motion.div>

          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.4 }} className="pro-card p-6">
            <h2 className="text-lg font-semibold text-white mb-4">Hydration & Sleep Quality</h2>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={weeklyProgress}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="day" stroke="#9ca3af" fontSize={12} tickLine={false} />
                <YAxis stroke="#9ca3af" fontSize={12} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: 'rgba(255,255,255,0.12)',
                    borderRadius: '0.75rem',
                    color: '#f3f4f6',
                    fontSize: '0.875rem'
                  }}
                />
                <Bar dataKey="hydration" fill="#06b6d4" radius={[6, 6, 0, 0]} />
                <Bar dataKey="sleep" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </motion.div>
        </div>
      )}
    </div>
  );
};

export default Overview;