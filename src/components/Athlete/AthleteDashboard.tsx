import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { FaHome, FaClock, FaUtensils, FaDumbbell, FaChartLine, FaHeartbeat, FaHandshake, FaCog, FaRobot, FaBell, FaUsers, FaChartBar } from 'react-icons/fa';
import Sidebar from './Sidebar';
import Overview from './Overview';
import WearableSync from './WearableSync';
import TrainingPlans from './TrainingPlans';
import Nutrition from './Nutrition';
import Performance from './Performance';
import InjuryPrevention from './InjuryPrevention';
import Recruitment from './Recruitment';
import Settings from './Settings';
import AIInsights from './AIInsights';
import Notifications from './Notifications';
import Social from './Social';
import LiveComparison from './LiveComparison';
import { athleteService } from '../../services/athleteService';

export type AthleteData = {
  name: string;
  sport: string;
  position: string;
  fitnessLevel: string;
  [key: string]: any;
};

const menuItems = [
  { icon: FaHome, label: 'Overview', id: 'overview' },
  { icon: FaClock, label: 'Wearable Sync', id: 'wearable' },
  { icon: FaUtensils, label: 'Nutrition', id: 'nutrition' },
  { icon: FaDumbbell, label: 'Training Plans', id: 'training' },
  { icon: FaChartLine, label: 'Performance', id: 'performance' },
  { icon: FaHeartbeat, label: 'Injury Prevention', id: 'injury' },
  { icon: FaHandshake, label: 'Recruitment', id: 'recruitment' },
  { icon: FaRobot, label: 'AI Insights', id: 'ai-insights' },
  { icon: FaBell, label: 'Notifications', id: 'notifications' },
  { icon: FaUsers, label: 'Community', id: 'social' },
  { icon: FaChartBar, label: 'Live Comparison', id: 'comparison' },
  { icon: FaCog, label: 'Settings', id: 'settings' }
];

const AthleteDashboard = () => {
  const [activeSection, setActiveSection] = useState('overview');
  const [athleteData, setAthleteData] = useState<AthleteData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAthleteData = async () => {
      try {
        const profile = await athleteService.getMyProfile();
        if (profile) {
          setAthleteData(profile as AthleteData);
        }
      } catch (error) {
        console.error('Error fetching athlete data:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchAthleteData();
  }, []);

  const currentMenuItem = menuItems.find((item) => item.id === activeSection) || menuItems[0];

  const renderContent = () => {
    if (loading) {
      return (
        <div className="flex flex-col items-center justify-center h-[60vh] gap-4">
          <div className="animate-spin rounded-full h-14 w-14 border-2 border-white/10 border-t-primary"></div>
          <p className="text-sm text-gray-400 tracking-wide">Loading athlete workspace...</p>
        </div>
      );
    }

    if (!athleteData) {
      return (
        <div className="pro-card p-10 text-center max-w-md mx-auto mt-16">
          <p className="text-lg font-semibold text-gray-200 mb-1">No athlete data found</p>
          <p className="text-sm text-gray-400">Complete your onboarding profile to populate telemetry and insights.</p>
        </div>
      );
    }

    switch (activeSection) {
      case 'overview':
        return <Overview athleteData={athleteData} />;
      case 'wearable':
        return <WearableSync />;
      case 'nutrition':
        return <Nutrition athleteData={athleteData} />;
      case 'training':
        return <TrainingPlans athleteData={athleteData} />;
      case 'performance':
        return <Performance athleteData={athleteData} />;
      case 'injury':
        return <InjuryPrevention athleteData={athleteData} />;
      case 'recruitment':
        return <Recruitment athleteData={athleteData} />;
      case 'ai-insights':
        return <AIInsights athleteData={athleteData} />;
      case 'notifications':
        return <Notifications athleteData={athleteData} />;
      case 'social':
        return <Social athleteData={athleteData} />;
      case 'comparison':
        return <LiveComparison athleteData={athleteData} />;
      case 'settings':
        return <Settings athleteData={athleteData} />;
      default:
        return <Overview athleteData={athleteData} />;
    }
  };

  return (
    <div className="flex h-screen bg-dark text-gray-100 overflow-hidden">
      <Sidebar
        menuItems={menuItems}
        activeSection={activeSection}
        onSectionChange={setActiveSection}
      />

      <main className="flex-1 overflow-y-auto bg-[radial-gradient(ellipse_at_top_right,_rgba(100,108,255,0.10),_transparent_50%)]">
        {/* Sticky Top Workspace Header */}
        <header className="sticky top-0 z-20 px-8 py-4 bg-dark/80 backdrop-blur-xl border-b border-white/[0.06] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-xs font-medium uppercase tracking-wider text-gray-500">Athlete Hub</span>
            <span className="text-gray-600">/</span>
            <span className="text-sm font-semibold text-white">{currentMenuItem.label}</span>
          </div>
          {athleteData && (
            <div className="flex items-center gap-3">
              <span className="hidden sm:inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                Live Telemetry Ready
              </span>
              <div className="flex items-center gap-2.5 pl-3 border-l border-white/[0.08]">
                <div className="w-8 h-8 rounded-full bg-gradient-to-br from-primary to-accent flex items-center justify-center text-xs font-bold text-white">
                  {(athleteData.name || 'A').charAt(0).toUpperCase()}
                </div>
                <div className="hidden md:block text-left">
                  <p className="text-xs font-semibold text-white leading-none">{athleteData.name}</p>
                  <p className="text-[11px] text-gray-400 mt-0.5">{athleteData.sport} • {athleteData.position}</p>
                </div>
              </div>
            </div>
          )}
        </header>

        <motion.div
          key={activeSection}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.2 }}
          className="p-6 md:p-8 max-w-7xl mx-auto"
        >
          {renderContent()}
        </motion.div>
      </main>
    </div>
  );
};

export default AthleteDashboard;